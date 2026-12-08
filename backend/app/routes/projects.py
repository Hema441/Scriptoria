from flask import Blueprint, current_app, jsonify, request
from app.db import db_session
from app.utils.auth import csrf_required, get_current_user_id, login_required

projects_bp = Blueprint("projects", __name__)


SUPPORTED_LANGUAGES = {
    "English",
    "Telugu",
    "Hindi",
    "Tamil",
    "Kannada",
    "Malayalam",
    "Bengali",
    "Marathi",
    "Spanish",
    "French",
    "Arabic",
    "Japanese",
}


def _serialize_project(row) -> dict:
    """Convert a SQLite3 project row into a camelCase JSON response dict."""
    keys = row.keys()
    return {
        "id": row["id"],
        "title": row["title"],
        "logline": row["logline"],
        "genre": row["genre"],
        "format": row["format"],
        "tone": row["tone"],
        "language": (row["language"] if "language" in keys and row["language"] else "English"),
        "visualStyle": row["visual_style"],
        "stage": row["stage"],
        "progress": row["progress"],
        "scenesCount": row["scenes_count"],
        "charactersCount": row["characters_count"],
        "shootDays": row["shoot_days"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


@projects_bp.get("/api/projects")
@login_required
def list_projects():
    """Retrieve all saved projects owned by the authenticated user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM projects WHERE user_id = ? ORDER BY id DESC;",
            (user_id,),
        ).fetchall()

    return jsonify({"projects": [_serialize_project(row) for row in rows]}), 200


@projects_bp.post("/api/projects")
@login_required
@csrf_required
def create_project():
    """Validate and save a new film project owned by the authenticated user."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    if "user_id" in payload or "userId" in payload:
        return jsonify({"error": "user_id cannot be set by the client."}), 400

    user_id = get_current_user_id()

    title = (payload.get("title") or "").strip()
    genre = (payload.get("genre") or "").strip()
    project_format = (payload.get("format") or "").strip()
    tone = (payload.get("tone") or "").strip()
    language = (payload.get("language") or "English").strip() or "English"
    logline = (payload.get("logline") or "").strip()
    visual_style = (payload.get("visualStyle") or "").strip()

    errors = {}
    if not title:
        errors["title"] = "Project title is required."
    elif len(title) > 150:
        errors["title"] = "Project title must be 150 characters or fewer."

    if not genre:
        errors["genre"] = "Primary genre is required."

    if not project_format:
        errors["format"] = "Project format is required."

    if not logline:
        errors["logline"] = "Logline is required."

    if language not in SUPPORTED_LANGUAGES:
        errors["language"] = "Please select one of the 12 supported languages."

    if errors:
        return (
            jsonify(
                {
                    "error": "Please fix the highlighted validation errors.",
                    "errors": errors,
                }
            ),
            400,
        )

    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO projects (
                user_id, title, logline, genre, format, tone, language, visual_style,
                stage, progress, scenes_count, characters_count, shoot_days
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                user_id,
                title,
                logline,
                genre,
                project_format,
                tone,
                language,
                visual_style,
                "Concept & Setup",
                12,
                0,
                0,
                14,
            ),
        )
        new_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?;", (new_id,)
        ).fetchone()

    return (
        jsonify(
            {
                "message": "Project created successfully.",
                "project": _serialize_project(row),
            }
        ),
        201,
    )
