from io import BytesIO
import json
import re
import sqlite3
from flask import Blueprint, current_app, jsonify, request, send_file
from groq import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    RateLimitError,
)
from app.db import db_session
from app.services.pdf_service import build_relationship_report_pdf
from app.services.relationship_service import (
    RelationshipOutputError,
    RelationshipValidationError,
    analyze_character_relationships,
)
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_project_owner,
)

relationships_bp = Blueprint("relationships", __name__)


def _serialize_relationship_row(row) -> dict:
    """Serialize a character_relationship_analyses SQLite row into camelCase JSON."""
    try:
        analysis_data = json.loads(row["analysis_json"])
    except (TypeError, json.JSONDecodeError):
        analysis_data = {}

    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "screenplayId": row["screenplay_id"],
        "model": row["model"],
        "analysis": analysis_data,
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _parse_int_param(raw_val, name: str):
    if raw_val is None or raw_val == "":
        return None, None
    try:
        val = int(raw_val)
        if val <= 0:
            return None, f"Invalid {name}."
        return val, None
    except (TypeError, ValueError):
        return None, f"Invalid {name}."


def _handle_relationship_error(exc: Exception):
    if isinstance(exc, RelationshipValidationError):
        return jsonify({"error": str(exc)}), 400
    if isinstance(exc, RelationshipOutputError):
        return jsonify({"error": str(exc)}), 502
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
            "Groq 429 rate limit headers (relationships): %s", rate_headers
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
        return jsonify({"error": "Groq rejected the relationship analysis request."}), 400
    if isinstance(exc, (APIConnectionError, APIStatusError)):
        return (
            jsonify(
                {
                    "error": "Unable to reach Groq Cloud API right now. Please try again shortly."
                }
            ),
            502,
        )
    return jsonify({"error": "An unexpected error occurred during relationship analysis."}), 500


@relationships_bp.post("/api/relationships/analyze")
@login_required
@csrf_required
def analyze_relationships_route():
    """Analyze screenplay characters and scenes to build a Character Relationship Map."""
    user_id = get_current_user_id()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    project_id, pid_err = _parse_int_param(
        payload.get("project_id") or payload.get("projectId"), "project_id"
    )
    if pid_err or project_id is None:
        return jsonify({"error": pid_err or "project_id is required."}), 400

    screenplay_id, sp_err = _parse_int_param(
        payload.get("screenplay_id") or payload.get("screenplayId"), "screenplay_id"
    )
    if sp_err or screenplay_id is None:
        return jsonify({"error": sp_err or "screenplay_id is required."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            proj_row = verify_project_owner(conn, project_id, user_id)
            if proj_row is None:
                return jsonify({"error": "Project not found."}), 404

            sp_row = conn.execute(
                "SELECT * FROM screenplays WHERE id = ? AND project_id = ?;",
                (screenplay_id, project_id),
            ).fetchone()
            if sp_row is None:
                return jsonify({"error": "Screenplay not found for this project."}), 404

            scenes = json.loads(sp_row["scenes_json"])
            if not isinstance(scenes, list) or not scenes:
                return jsonify({"error": "Selected screenplay has no scenes to analyze."}), 400

            char_rows = conn.execute(
                """
                SELECT id, name, role, backstory, motivation, appearance
                FROM characters
                WHERE project_id = ?
                ORDER BY id ASC;
                """,
                (project_id,),
            ).fetchall()
            characters = [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "role": r["role"],
                    "backstory": r["backstory"],
                    "motivation": r["motivation"],
                    "appearance": r["appearance"],
                }
                for r in char_rows
            ]
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading screenplay and characters."}), 500

    project_context = {
        "title": proj_row["title"],
        "genre": proj_row["genre"],
        "tone": proj_row["tone"],
        "screenplayTitle": sp_row["title"],
    }

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "qwen/qwen3.8-27b")

    try:
        result = analyze_character_relationships(
            scenes,
            characters=characters,
            project_context=project_context,
            api_key=api_key,
            model=model,
        )
    except Exception as exc:
        return _handle_relationship_error(exc)

    try:
        with db_session(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO character_relationship_analyses (
                    project_id, screenplay_id, model, analysis_json
                )
                VALUES (?, ?, ?, ?);
                """,
                (project_id, screenplay_id, model, json.dumps(result)),
            )
            saved_row = conn.execute(
                "SELECT * FROM character_relationship_analyses WHERE id = ?;",
                (cursor.lastrowid,),
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while saving relationship analysis."}), 500

    return (
        jsonify(
            {
                "message": "Character relationship map generated and saved.",
                "analysis": _serialize_relationship_row(saved_row),
            }
        ),
        201,
    )


@relationships_bp.get("/api/relationships")
@login_required
def list_relationship_analyses():
    """List saved Character Relationship Map analyses for an owned project."""
    user_id = get_current_user_id()
    project_id, err = _parse_int_param(request.args.get("project_id"), "project_id")
    if err or project_id is None:
        return jsonify({"error": err or "project_id query parameter is required."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            if verify_project_owner(conn, project_id, user_id) is None:
                return jsonify({"error": "Project not found."}), 404
            rows = conn.execute(
                "SELECT * FROM character_relationship_analyses WHERE project_id = ? ORDER BY id DESC;",
                (project_id,),
            ).fetchall()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading relationship analyses."}), 500

    return jsonify({"analyses": [_serialize_relationship_row(r) for r in rows]}), 200


@relationships_bp.get("/api/relationships/<int:analysis_id>")
@login_required
def get_relationship_analysis(analysis_id: int):
    """Retrieve one saved Character Relationship Map analysis owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = conn.execute(
                """
                SELECT ra.*
                FROM character_relationship_analyses ra
                JOIN projects p ON ra.project_id = p.id
                WHERE ra.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if row is None:
                return jsonify({"error": "Relationship analysis not found."}), 404
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading relationship analysis."}), 500

    return jsonify({"analysis": _serialize_relationship_row(row)}), 200


@relationships_bp.delete("/api/relationships/<int:analysis_id>")
@login_required
@csrf_required
def delete_relationship_analysis(analysis_id: int):
    """Delete one saved Character Relationship Map analysis owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = conn.execute(
                """
                SELECT ra.id
                FROM character_relationship_analyses ra
                JOIN projects p ON ra.project_id = p.id
                WHERE ra.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if row is None:
                return jsonify({"error": "Relationship analysis not found."}), 404
            conn.execute(
                "DELETE FROM character_relationship_analyses WHERE id = ?;",
                (analysis_id,),
            )
    except sqlite3.Error:
        return jsonify({"error": "Database error while deleting relationship analysis."}), 500

    return jsonify({"message": "Relationship analysis deleted."}), 200


@relationships_bp.get("/api/relationships/<int:analysis_id>/pdf")
@login_required
def download_relationship_pdf(analysis_id: int):
    """Generate and return a downloadable PDF report for a relationship map analysis."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            ra_row = conn.execute(
                """
                SELECT ra.*
                FROM character_relationship_analyses ra
                JOIN projects p ON ra.project_id = p.id
                WHERE ra.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if ra_row is None:
                return jsonify({"error": "Relationship analysis not found."}), 404

            proj_row = conn.execute(
                "SELECT id, title, genre, format FROM projects WHERE id = ?;",
                (ra_row["project_id"],),
            ).fetchone()
            sp_row = conn.execute(
                "SELECT id, title FROM screenplays WHERE id = ?;",
                (ra_row["screenplay_id"],),
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while assembling relationship PDF report."}), 500

    report_payload = {
        "project": {
            "id": proj_row["id"],
            "title": proj_row["title"],
            "genre": proj_row["genre"],
            "format": proj_row["format"],
        }
        if proj_row
        else {},
        "screenplay": {"id": sp_row["id"], "title": sp_row["title"]} if sp_row else {},
        "analysis": json.loads(ra_row["analysis_json"]),
    }

    pdf_bytes = build_relationship_report_pdf(report_payload)
    safe_title = re.sub(
        r"[^a-zA-Z0-9_-]+", "_", (proj_row["title"] if proj_row else "Scriptoria")
    ).strip("_")
    filename = f"{safe_title or 'Scriptoria'}_Relationship_Map_Report.pdf"

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
