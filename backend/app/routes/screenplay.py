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
from app.services.groq_service import generate_screenplay
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_project_owner,
    verify_screenplay_owner,
)

screenplay_bp = Blueprint("screenplay", __name__)


def _serialize_screenplay_row(row) -> dict:
    """Convert a SQLite3 screenplay row into a camelCase JSON response dict."""
    try:
        scenes = json.loads(row["scenes_json"])
    except (TypeError, json.JSONDecodeError):
        scenes = []

    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "storyId": row["story_id"],
        "title": row["title"],
        "model": row["model"],
        "scenes": scenes,
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


@screenplay_bp.get("/api/screenplays")
@login_required
def list_screenplays():
    """Retrieve saved screenplays for projects owned by the current user."""
    user_id = get_current_user_id()
    project_id_raw = request.args.get("project_id")
    db_path = current_app.config["SQLITE_DB_PATH"]

    if project_id_raw is not None and project_id_raw != "":
        try:
            project_id = int(project_id_raw)
        except ValueError:
            return jsonify({"error": "Invalid project_id parameter."}), 400

        with db_session(db_path) as conn:
            if verify_project_owner(conn, project_id, user_id) is None:
                return jsonify({"error": "Project not found."}), 404
            rows = conn.execute(
                "SELECT * FROM screenplays WHERE project_id = ? ORDER BY id DESC;",
                (project_id,),
            ).fetchall()
    else:
        with db_session(db_path) as conn:
            rows = conn.execute(
                """
                SELECT s.*
                FROM screenplays s
                JOIN projects p ON s.project_id = p.id
                WHERE p.user_id = ?
                ORDER BY s.id DESC;
                """,
                (user_id,),
            ).fetchall()

    return jsonify({"screenplays": [_serialize_screenplay_row(r) for r in rows]}), 200


@screenplay_bp.get("/api/screenplays/<int:screenplay_id>")
@login_required
def get_screenplay(screenplay_id: int):
    """Retrieve a single saved screenplay by ID if owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        row = verify_screenplay_owner(conn, screenplay_id, user_id)

    if row is None:
        return jsonify({"error": "Screenplay not found."}), 404

    return jsonify({"screenplay": _serialize_screenplay_row(row)}), 200


@screenplay_bp.put("/api/screenplays/<int:screenplay_id>")
@login_required
@csrf_required
def update_screenplay(screenplay_id: int):
    """Save edited screenplay title and scenes back to SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    title = (payload.get("title") or "").strip()
    scenes = payload.get("scenes")

    if not title:
        return jsonify({"error": "Screenplay title is required."}), 400
    if not isinstance(scenes, list) or len(scenes) == 0:
        return jsonify({"error": "At least one screenplay scene is required."}), 400

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        existing = verify_screenplay_owner(conn, screenplay_id, user_id)
        if existing is None:
            return jsonify({"error": "Screenplay not found."}), 404

        conn.execute(
            """
            UPDATE screenplays
            SET title = ?, scenes_json = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (title, json.dumps(scenes), screenplay_id),
        )
        conn.execute(
            """
            UPDATE projects
            SET scenes_count = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (len(scenes), existing["project_id"]),
        )
        updated = conn.execute(
            "SELECT * FROM screenplays WHERE id = ?;", (screenplay_id,)
        ).fetchone()

    return (
        jsonify(
            {
                "message": "Screenplay changes saved to SQLite.",
                "screenplay": _serialize_screenplay_row(updated),
            }
        ),
        200,
    )


@screenplay_bp.post("/api/screenplay/generate")
@login_required
@csrf_required
def generate_screenplay_route():
    """Generate a screenplay from a saved story using Groq Cloud API and save to SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    raw_project_id = payload.get("project_id")
    if raw_project_id is None:
        raw_project_id = payload.get("projectId")

    if raw_project_id is None or raw_project_id == "":
        return jsonify({"error": "project_id is required to generate a screenplay."}), 400

    try:
        project_id = int(raw_project_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid project_id."}), 400

    raw_story_id = payload.get("story_id")
    if raw_story_id is None:
        raw_story_id = payload.get("storyId")

    story_id = None
    if raw_story_id is not None and raw_story_id != "":
        try:
            story_id = int(raw_story_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid story_id."}), 400

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        project_row = verify_project_owner(conn, project_id, user_id)
        if project_row is None:
            return jsonify({"error": "Project not found."}), 404

        story_data = None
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
            story_data = json.loads(story_row["story_json"])
        elif isinstance(payload.get("story"), dict) and payload["story"].get("premise"):
            story_data = payload["story"]
        else:
            latest_story = conn.execute(
                "SELECT * FROM stories WHERE project_id = ? ORDER BY id DESC LIMIT 1;",
                (project_id,),
            ).fetchone()
            if latest_story is not None:
                story_id = latest_story["id"]
                story_data = json.loads(latest_story["story_json"])

    if not story_data:
        return (
            jsonify(
                {
                    "error": "No generated story found for this project. Please generate a story first in the Story Generator."
                }
            ),
            400,
        )

    preferences = payload.get("preferences")
    if not isinstance(preferences, dict):
        preferences = {}
    preferences.setdefault("format", project_row["format"])
    preferences.setdefault("tone", project_row["tone"])

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "llama-3.3-70b-versatile")

    try:
        generated = generate_screenplay(
            api_key=api_key,
            model=model,
            story=story_data,
            preferences=preferences,
        )

        with db_session(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO screenplays (project_id, story_id, title, model, scenes_json)
                VALUES (?, ?, ?, ?, ?);
                """,
                (
                    project_id,
                    story_id,
                    generated["title"],
                    model,
                    json.dumps(generated["scenes"]),
                ),
            )
            screenplay_id = cursor.lastrowid
            conn.execute(
                """
                UPDATE projects
                SET scenes_count = ?, stage = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?;
                """,
                (len(generated["scenes"]), "Screenplay Drafted", project_id),
            )
            saved_row = conn.execute(
                "SELECT * FROM screenplays WHERE id = ?;", (screenplay_id,)
            ).fetchone()

        return (
            jsonify(
                {
                    "message": "Screenplay generated and saved to SQLite.",
                    "screenplay": _serialize_screenplay_row(saved_row),
                }
            ),
            201,
        )

    except ValueError as exc:
        message = str(exc)
        status = 503 if "GROQ_API_KEY" in message else 502
        return jsonify({"error": message}), status
    except AuthenticationError:
        return (
            jsonify(
                {
                    "error": "Groq API authentication failed. Please check GROQ_API_KEY on the server."
                }
            ),
            401,
        )
    except RateLimitError as exc:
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
        current_app.logger.warning("Groq 429 rate limit headers: %s", rate_headers)
        reset_hint = (
            rate_headers.get("retry-after")
            or rate_headers.get("x-ratelimit-reset-tokens")
        )
        wait_note = f" Try again in {reset_hint}." if reset_hint else " Please wait a moment and try again."
        return (
            jsonify(
                {
                    "error": f"Groq API rate limit reached.{wait_note}",
                    "rateLimit": rate_headers,
                }
            ),
            429,
        )
    except NotFoundError:
        return (
            jsonify(
                {
                    "error": "Configured Groq model was not found or is unavailable. Please check GROQ_MODEL on the server."
                }
            ),
            400,
        )
    except BadRequestError:
        return (
            jsonify(
                {
                    "error": "Groq rejected the screenplay request. Please check your model or story input."
                }
            ),
            400,
        )
    except (APIConnectionError, APIStatusError):
        return (
            jsonify(
                {
                    "error": "Unable to reach Groq Cloud API right now. Please try again shortly."
                }
            ),
            502,
        )
    except Exception:
        return (
            jsonify({"error": "An unexpected error occurred while generating the screenplay."}),
            500,
        )
