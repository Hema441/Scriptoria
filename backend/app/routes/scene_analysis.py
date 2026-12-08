import json
import sqlite3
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
from app.services.groq_service import analyze_scene
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_analysis_owner,
    verify_screenplay_owner,
)

scene_analysis_bp = Blueprint("scene_analysis", __name__)


def _serialize_analysis_row(row) -> dict:
    """Convert a SQLite3 scene_analyses row into a camelCase JSON dict."""
    try:
        analysis_data = json.loads(row["analysis_json"])
    except (TypeError, json.JSONDecodeError):
        analysis_data = {}

    return {
        "id": row["id"],
        "analysisId": row["id"],
        "screenplayId": row["screenplay_id"],
        "sceneId": row["scene_id"],
        "sceneNumber": row["scene_number"],
        "sceneHeading": row["scene_heading"],
        "model": row["model"],
        "analysis": analysis_data,
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _handle_groq_error(exc: Exception):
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
            "Groq 429 rate limit headers (scene analysis): %s", rate_headers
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
        return (
            jsonify(
                {
                    "error": "Groq rejected the scene analysis request. Please check your model or scene input."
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
    return (
        jsonify({"error": "An unexpected error occurred while analyzing the scene."}),
        500,
    )


@scene_analysis_bp.get("/api/scene-analysis")
@login_required
def list_scene_analyses():
    """Retrieve all saved scene analyses for a screenplay owned by the current user."""
    user_id = get_current_user_id()
    screenplay_id_raw = request.args.get("screenplay_id")
    if not screenplay_id_raw:
        return jsonify({"error": "screenplay_id query parameter is required."}), 400

    try:
        screenplay_id = int(screenplay_id_raw)
    except ValueError:
        return jsonify({"error": "Invalid screenplay_id parameter."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            if verify_screenplay_owner(conn, screenplay_id, user_id) is None:
                return jsonify({"error": "Screenplay not found."}), 404

            rows = conn.execute(
                "SELECT * FROM scene_analyses WHERE screenplay_id = ? ORDER BY id ASC;",
                (screenplay_id,),
            ).fetchall()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading scene analyses."}), 500

    return jsonify({"analyses": [_serialize_analysis_row(r) for r in rows]}), 200


@scene_analysis_bp.get("/api/scene-analysis/<int:analysis_id>")
@login_required
def get_scene_analysis(analysis_id: int):
    """Retrieve a single saved scene analysis by ID if owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = verify_analysis_owner(conn, analysis_id, user_id)
    except sqlite3.Error:
        return jsonify({"error": "Database error while retrieving scene analysis."}), 500

    if row is None:
        return jsonify({"error": "Scene analysis not found."}), 404

    return jsonify({"analysis": _serialize_analysis_row(row)}), 200


@scene_analysis_bp.delete("/api/scene-analysis/<int:analysis_id>")
@login_required
@csrf_required
def delete_scene_analysis(analysis_id: int):
    """Delete a saved scene analysis from SQLite3 if owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            if verify_analysis_owner(conn, analysis_id, user_id) is None:
                return jsonify({"error": "Scene analysis not found."}), 404
            conn.execute("DELETE FROM scene_analyses WHERE id = ?;", (analysis_id,))
    except sqlite3.Error:
        return jsonify({"error": "Database error while deleting scene analysis."}), 500

    return jsonify({"message": "Scene analysis deleted."}), 200


@scene_analysis_bp.post("/api/scene-analysis/generate")
@login_required
@csrf_required
def generate_scene_analysis_route():
    """Analyze a saved screenplay scene using Groq AI and persist to SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    raw_sp_id = payload.get("screenplay_id")
    if raw_sp_id is None:
        raw_sp_id = payload.get("screenplayId")

    if raw_sp_id is None or raw_sp_id == "":
        return jsonify({"error": "screenplay_id is required."}), 400

    try:
        screenplay_id = int(raw_sp_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid screenplay_id."}), 400

    scene_id = str(payload.get("scene_id") or payload.get("sceneId") or "").strip()
    if not scene_id:
        return jsonify({"error": "scene_id is required."}), 400

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            sp_row = verify_screenplay_owner(conn, screenplay_id, user_id)
            if sp_row is None:
                return jsonify({"error": "Screenplay not found."}), 404
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading screenplay."}), 500

    try:
        scenes = json.loads(sp_row["scenes_json"])
    except (TypeError, json.JSONDecodeError):
        scenes = []

    target_scene = next(
        (s for s in scenes if isinstance(s, dict) and str(s.get("id")) == scene_id),
        None,
    )
    if target_scene is None:
        return jsonify({"error": "Scene not found in the selected screenplay."}), 404

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "llama-3.3-70b-versatile")

    try:
        result = analyze_scene(
            api_key=api_key,
            model=model,
            scene=target_scene,
            screenplay_title=sp_row["title"],
        )
    except Exception as exc:
        return _handle_groq_error(exc)

    try:
        with db_session(db_path) as conn:
            existing = conn.execute(
                "SELECT id FROM scene_analyses WHERE screenplay_id = ? AND scene_id = ?;",
                (screenplay_id, scene_id),
            ).fetchone()

            if existing is not None:
                analysis_id = existing["id"]
                conn.execute(
                    """
                    UPDATE scene_analyses
                    SET scene_number = ?, scene_heading = ?, model = ?,
                        analysis_json = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (
                        result["sceneNumber"],
                        result["sceneHeading"],
                        model,
                        json.dumps(result),
                        analysis_id,
                    ),
                )
                status_code = 200
            else:
                cursor = conn.execute(
                    """
                    INSERT INTO scene_analyses (
                        screenplay_id, scene_id, scene_number, scene_heading, model, analysis_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (
                        screenplay_id,
                        scene_id,
                        result["sceneNumber"],
                        result["sceneHeading"],
                        model,
                        json.dumps(result),
                    ),
                )
                analysis_id = cursor.lastrowid
                status_code = 201

            saved_row = conn.execute(
                "SELECT * FROM scene_analyses WHERE id = ?;", (analysis_id,)
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while saving scene analysis."}), 500

    return (
        jsonify(
            {
                "message": "Scene analysis generated and saved to SQLite.",
                "analysis": _serialize_analysis_row(saved_row),
            }
        ),
        status_code,
    )
