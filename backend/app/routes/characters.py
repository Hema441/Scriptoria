import json
from flask import Blueprint, current_app, jsonify, request
from groq import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    RateLimitError,
)
from app.db import db_session
from app.services.groq_service import (
    check_character_consistency,
    generate_characters,
)
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_character_owner,
    verify_memory_owner,
    verify_project_owner,
)

characters_bp = Blueprint("characters", __name__)

VALID_MEMORY_CATEGORIES = {
    "Personality",
    "Appearance",
    "Relationships",
    "Goals",
    "Story Events",
    "Character Development",
}


def _serialize_memory(row) -> dict:
    return {
        "id": row["id"],
        "characterId": row["character_id"],
        "projectId": row["project_id"],
        "category": row["category"],
        "fact": row["fact"],
        "createdAt": row["created_at"],
    }


def _serialize_character(row, memories: list[dict] | None = None) -> dict:
    try:
        traits = json.loads(row["traits_json"] or "[]")
        if not isinstance(traits, list):
            traits = []
    except (TypeError, json.JSONDecodeError):
        traits = []

    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "storyId": row["story_id"],
        "name": row["name"],
        "age": row["age"],
        "gender": row["gender"],
        "role": row["role"],
        "appearance": row["appearance"],
        "traits": traits,
        "backstory": row["backstory"],
        "motivation": row["motivation"],
        "goals": row["goals"],
        "strengths": row["strengths"],
        "weaknesses": row["weaknesses"],
        "fears": row["fears"],
        "relationships": row["relationships"],
        "arc": row["arc"],
        "source": row["source"],
        "memories": memories if memories is not None else [],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _sync_project_character_count(conn, project_id: int) -> None:
    count_row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM characters WHERE project_id = ?;",
        (project_id,),
    ).fetchone()
    conn.execute(
        "UPDATE projects SET characters_count = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?;",
        (count_row["cnt"], project_id),
    )


def _seed_initial_memories(conn, character_id: int, project_id: int, data: dict) -> None:
    seeds = []
    if data.get("appearance"):
        seeds.append(("Appearance", data["appearance"]))
    if data.get("traits"):
        seeds.append(("Personality", ", ".join(data["traits"])))
    if data.get("goals"):
        seeds.append(("Goals", data["goals"]))
    if data.get("relationships"):
        seeds.append(("Relationships", data["relationships"]))
    if data.get("arc"):
        seeds.append(("Character Development", data["arc"]))

    for category, fact in seeds:
        conn.execute(
            """
            INSERT INTO character_memories (character_id, project_id, category, fact)
            VALUES (?, ?, ?, ?);
            """,
            (character_id, project_id, category, fact),
        )


def _normalize_traits(raw_traits) -> list[str]:
    if isinstance(raw_traits, list):
        return [str(t).strip() for t in raw_traits if str(t).strip()][:8]
    if isinstance(raw_traits, str):
        return [t.strip() for t in raw_traits.split(",") if t.strip()][:8]
    return []


def _handle_groq_error(exc: Exception, context: str):
    if isinstance(exc, ValueError):
        message = str(exc)
        status = 503 if "GROQ_API_KEY" in message else 502
        return jsonify({"error": message}), status
    if isinstance(exc, AuthenticationError):
        return (
            jsonify(
                {
                    "error": "Groq API authentication failed. Please check GROQ_API_KEY on the server."
                }
            ),
            401,
        )
    if isinstance(exc, RateLimitError):
        rate_headers = {}
        if getattr(exc, "response", None) is not None:
            for h in (
                "retry-after",
                "x-ratelimit-remaining-requests",
                "x-ratelimit-remaining-tokens",
                "x-ratelimit-reset-requests",
                "x-ratelimit-reset-tokens",
            ):
                val = exc.response.headers.get(h)
                if val is not None:
                    rate_headers[h] = val
        current_app.logger.warning(
            "Groq 429 rate limit headers (%s): %s", context, rate_headers
        )
        reset_hint = (
            rate_headers.get("retry-after")
            or rate_headers.get("x-ratelimit-reset-tokens")
        )
        wait_note = (
            f" Try again in {reset_hint}."
            if reset_hint
            else " Please wait a moment and try again."
        )
        return (
            jsonify(
                {
                    "error": f"Groq API rate limit reached.{wait_note}",
                    "rateLimit": rate_headers,
                }
            ),
            429,
        )
    if isinstance(exc, NotFoundError):
        return (
            jsonify(
                {
                    "error": "Configured Groq model was not found or is unavailable. Please check GROQ_MODEL on the server."
                }
            ),
            400,
        )
    if isinstance(exc, BadRequestError):
        current_app.logger.warning(
            "Groq BadRequestError during %s (status=%s)",
            context,
            getattr(exc, "status_code", "unknown"),
        )
        return (
            jsonify(
                {
                    "error": "Groq rejected the request. Please check your model or input."
                }
            ),
            400,
        )
    if isinstance(exc, (APIConnectionError, APIStatusError)):
        return (
            jsonify(
                {
                    "error": "Unable to reach Groq Cloud API right now. Please try again shortly."
                }
            ),
            502,
        )
    current_app.logger.exception("Unexpected error during %s", context)
    return (
        jsonify({"error": f"An unexpected error occurred during {context}."}),
        500,
    )


@characters_bp.get("/api/characters")
@login_required
def list_characters():
    """Retrieve all characters (with memory facts) for a project owned by the current user."""
    user_id = get_current_user_id()
    project_id_raw = request.args.get("project_id")
    if not project_id_raw:
        return jsonify({"error": "project_id query parameter is required."}), 400

    try:
        project_id = int(project_id_raw)
    except ValueError:
        return jsonify({"error": "Invalid project_id parameter."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        if verify_project_owner(conn, project_id, user_id) is None:
            return jsonify({"error": "Project not found."}), 404
        char_rows = conn.execute(
            "SELECT * FROM characters WHERE project_id = ? ORDER BY id DESC;",
            (project_id,),
        ).fetchall()
        mem_rows = conn.execute(
            "SELECT * FROM character_memories WHERE project_id = ? ORDER BY id DESC;",
            (project_id,),
        ).fetchall()

    memories_by_char: dict[int, list[dict]] = {}
    for m in mem_rows:
        memories_by_char.setdefault(m["character_id"], []).append(_serialize_memory(m))

    characters = [
        _serialize_character(row, memories_by_char.get(row["id"], []))
        for row in char_rows
    ]
    return jsonify({"characters": characters}), 200


@characters_bp.post("/api/characters")
@login_required
@csrf_required
def create_character():
    """Create a new character profile in SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    raw_pid = payload.get("project_id") or payload.get("projectId")
    if not raw_pid:
        return jsonify({"error": "project_id is required."}), 400
    try:
        project_id = int(raw_pid)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid project_id."}), 400

    name = (payload.get("name") or "").strip()
    if not name:
        return (
            jsonify(
                {
                    "error": "Character name is required.",
                    "errors": {"name": "Character name is required."},
                }
            ),
            400,
        )

    traits = _normalize_traits(payload.get("traits"))
    fields = {
        "age": (payload.get("age") or "").strip(),
        "gender": (payload.get("gender") or "").strip(),
        "role": (payload.get("role") or "Supporting").strip(),
        "appearance": (payload.get("appearance") or "").strip(),
        "traits": traits,
        "backstory": (payload.get("backstory") or "").strip(),
        "motivation": (payload.get("motivation") or "").strip(),
        "goals": (payload.get("goals") or "").strip(),
        "strengths": (payload.get("strengths") or "").strip(),
        "weaknesses": (payload.get("weaknesses") or "").strip(),
        "fears": (payload.get("fears") or "").strip(),
        "relationships": (payload.get("relationships") or "").strip(),
        "arc": (payload.get("arc") or "").strip(),
    }

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        if verify_project_owner(conn, project_id, user_id) is None:
            return jsonify({"error": "Project not found."}), 404

        cursor = conn.execute(
            """
            INSERT INTO characters (
                project_id, name, age, gender, role, appearance, traits_json,
                backstory, motivation, goals, strengths, weaknesses, fears,
                relationships, arc, source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'manual');
            """,
            (
                project_id,
                name,
                fields["age"],
                fields["gender"],
                fields["role"],
                fields["appearance"],
                json.dumps(traits),
                fields["backstory"],
                fields["motivation"],
                fields["goals"],
                fields["strengths"],
                fields["weaknesses"],
                fields["fears"],
                fields["relationships"],
                fields["arc"],
            ),
        )
        char_id = cursor.lastrowid
        _seed_initial_memories(conn, char_id, project_id, fields)
        _sync_project_character_count(conn, project_id)

        char_row = conn.execute(
            "SELECT * FROM characters WHERE id = ?;", (char_id,)
        ).fetchone()
        mem_rows = conn.execute(
            "SELECT * FROM character_memories WHERE character_id = ? ORDER BY id DESC;",
            (char_id,),
        ).fetchall()

    return (
        jsonify(
            {
                "message": "Character created and saved to SQLite.",
                "character": _serialize_character(
                    char_row, [_serialize_memory(m) for m in mem_rows]
                ),
            }
        ),
        201,
    )


@characters_bp.put("/api/characters/<int:character_id>")
@login_required
@csrf_required
def update_character(character_id: int):
    """Update an existing character profile in SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    name = (payload.get("name") or "").strip()
    if not name:
        return (
            jsonify(
                {
                    "error": "Character name is required.",
                    "errors": {"name": "Character name is required."},
                }
            ),
            400,
        )

    user_id = get_current_user_id()
    traits = _normalize_traits(payload.get("traits"))
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        existing = verify_character_owner(conn, character_id, user_id)
        if existing is None:
            return jsonify({"error": "Character not found."}), 404

        conn.execute(
            """
            UPDATE characters
            SET name = ?, age = ?, gender = ?, role = ?, appearance = ?,
                traits_json = ?, backstory = ?, motivation = ?, goals = ?,
                strengths = ?, weaknesses = ?, fears = ?, relationships = ?,
                arc = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (
                name,
                (payload.get("age") or "").strip(),
                (payload.get("gender") or "").strip(),
                (payload.get("role") or "Supporting").strip(),
                (payload.get("appearance") or "").strip(),
                json.dumps(traits),
                (payload.get("backstory") or "").strip(),
                (payload.get("motivation") or "").strip(),
                (payload.get("goals") or "").strip(),
                (payload.get("strengths") or "").strip(),
                (payload.get("weaknesses") or "").strip(),
                (payload.get("fears") or "").strip(),
                (payload.get("relationships") or "").strip(),
                (payload.get("arc") or "").strip(),
                character_id,
            ),
        )
        char_row = conn.execute(
            "SELECT * FROM characters WHERE id = ?;", (character_id,)
        ).fetchone()
        mem_rows = conn.execute(
            "SELECT * FROM character_memories WHERE character_id = ? ORDER BY id DESC;",
            (character_id,),
        ).fetchall()

    return (
        jsonify(
            {
                "message": "Character profile updated.",
                "character": _serialize_character(
                    char_row, [_serialize_memory(m) for m in mem_rows]
                ),
            }
        ),
        200,
    )


@characters_bp.delete("/api/characters/<int:character_id>")
@login_required
@csrf_required
def delete_character(character_id: int):
    """Delete a character profile and its memory facts from SQLite3."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        existing = verify_character_owner(conn, character_id, user_id)
        if existing is None:
            return jsonify({"error": "Character not found."}), 404

        project_id = existing["project_id"]
        conn.execute("DELETE FROM characters WHERE id = ?;", (character_id,))
        _sync_project_character_count(conn, project_id)

    return jsonify({"message": "Character deleted."}), 200


@characters_bp.post("/api/characters/generate")
@login_required
@csrf_required
def generate_characters_route():
    """Generate character profiles from a saved story using Groq AI and save to SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    raw_pid = payload.get("project_id") or payload.get("projectId")
    if not raw_pid:
        return jsonify({"error": "project_id is required."}), 400
    try:
        project_id = int(raw_pid)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid project_id."}), 400

    raw_sid = payload.get("story_id") or payload.get("storyId")
    story_id = None
    if raw_sid is not None and raw_sid != "":
        try:
            story_id = int(raw_sid)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid story_id."}), 400

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        if verify_project_owner(conn, project_id, user_id) is None:
            return jsonify({"error": "Project not found."}), 404

        if story_id is not None:
            story_row = conn.execute(
                "SELECT * FROM stories WHERE id = ? AND project_id = ?;",
                (story_id, project_id),
            ).fetchone()
            if story_row is None:
                return (
                    jsonify({"error": "Selected story was not found for this project."}),
                    404,
                )
        else:
            story_row = conn.execute(
                "SELECT * FROM stories WHERE project_id = ? ORDER BY id DESC LIMIT 1;",
                (project_id,),
            ).fetchone()

        if story_row is None:
            return (
                jsonify(
                    {
                        "error": "No generated story found for this project. Generate a story first in the Story Generator."
                    }
                ),
                400,
            )

        story_id = story_row["id"]
        story_data = json.loads(story_row["story_json"])

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "llama-3.3-70b-versatile")

    try:
        generated = generate_characters(
            api_key=api_key,
            model=model,
            story=story_data,
            count=3,
        )

        created_characters = []
        with db_session(db_path) as conn:
            for item in generated:
                cursor = conn.execute(
                    """
                    INSERT INTO characters (
                        project_id, story_id, name, age, gender, role,
                        appearance, traits_json, backstory, motivation,
                        goals, strengths, weaknesses, fears, relationships,
                        arc, source
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'groq-ai');
                    """,
                    (
                        project_id,
                        story_id,
                        item["name"],
                        item["age"],
                        item["gender"],
                        item["role"],
                        item["appearance"],
                        json.dumps(item["traits"]),
                        item["backstory"],
                        item["motivation"],
                        item["goals"],
                        item["strengths"],
                        item["weaknesses"],
                        item["fears"],
                        item["relationships"],
                        item["arc"],
                    ),
                )
                char_id = cursor.lastrowid
                _seed_initial_memories(conn, char_id, project_id, item)
                char_row = conn.execute(
                    "SELECT * FROM characters WHERE id = ?;", (char_id,)
                ).fetchone()
                mem_rows = conn.execute(
                    "SELECT * FROM character_memories WHERE character_id = ? ORDER BY id DESC;",
                    (char_id,),
                ).fetchall()
                created_characters.append(
                    _serialize_character(
                        char_row, [_serialize_memory(m) for m in mem_rows]
                    )
                )

            _sync_project_character_count(conn, project_id)

        return (
            jsonify(
                {
                    "message": f"Generated and saved {len(created_characters)} character profiles.",
                    "characters": created_characters,
                    "model": model,
                }
            ),
            201,
        )
    except Exception as exc:
        return _handle_groq_error(exc, "character generation")


@characters_bp.get("/api/characters/<int:character_id>/memories")
@login_required
def list_character_memories(character_id: int):
    """Retrieve stored memory facts for a character owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        if verify_character_owner(conn, character_id, user_id) is None:
            return jsonify({"error": "Character not found."}), 404
        rows = conn.execute(
            "SELECT * FROM character_memories WHERE character_id = ? ORDER BY id DESC;",
            (character_id,),
        ).fetchall()

    return jsonify({"memories": [_serialize_memory(r) for r in rows]}), 200


@characters_bp.post("/api/characters/<int:character_id>/memories")
@login_required
@csrf_required
def add_character_memory(character_id: int):
    """Add a character memory fact to SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    category = (payload.get("category") or "Story Events").strip()
    if category not in VALID_MEMORY_CATEGORIES:
        category = "Story Events"
    fact = (payload.get("fact") or "").strip()
    if not fact:
        return jsonify({"error": "Memory fact is required."}), 400

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        char = verify_character_owner(conn, character_id, user_id)
        if char is None:
            return jsonify({"error": "Character not found."}), 404

        cursor = conn.execute(
            """
            INSERT INTO character_memories (character_id, project_id, category, fact)
            VALUES (?, ?, ?, ?);
            """,
            (character_id, char["project_id"], category, fact),
        )
        mem_row = conn.execute(
            "SELECT * FROM character_memories WHERE id = ?;", (cursor.lastrowid,)
        ).fetchone()

    return (
        jsonify(
            {
                "message": "Memory fact saved.",
                "memory": _serialize_memory(mem_row),
            }
        ),
        201,
    )


@characters_bp.delete("/api/characters/memories/<int:memory_id>")
@login_required
@csrf_required
def delete_character_memory(memory_id: int):
    """Delete a character memory fact from SQLite3 if owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        if verify_memory_owner(conn, memory_id, user_id) is None:
            return jsonify({"error": "Memory fact not found."}), 404
        conn.execute("DELETE FROM character_memories WHERE id = ?;", (memory_id,))

    return jsonify({"message": "Memory fact deleted."}), 200


@characters_bp.post("/api/characters/<int:character_id>/consistency-check")
@login_required
@csrf_required
def consistency_check_route(character_id: int):
    """Check newly written character details against saved profile and memory via Groq AI."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    new_details = (payload.get("newDetails") or payload.get("details") or "").strip()
    if not new_details:
        return jsonify({"error": "Please enter new character details to check."}), 400
    if len(new_details) > 2000:
        return jsonify({"error": "Details must be 2000 characters or fewer."}), 400

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        char_row = verify_character_owner(conn, character_id, user_id)
        if char_row is None:
            return jsonify({"error": "Character not found."}), 404
        mem_rows = conn.execute(
            "SELECT * FROM character_memories WHERE character_id = ? ORDER BY id DESC;",
            (character_id,),
        ).fetchall()

    memories = [_serialize_memory(m) for m in mem_rows]
    character = _serialize_character(char_row, memories)

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "llama-3.3-70b-versatile")

    try:
        result = check_character_consistency(
            api_key=api_key,
            model=model,
            character=character,
            memories=memories,
            new_details=new_details,
        )
        return jsonify({"result": result, "model": model}), 200
    except Exception as exc:
        return _handle_groq_error(exc, "consistency check")
