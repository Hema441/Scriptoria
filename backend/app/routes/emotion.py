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
from app.services.emotion_service import (
    EmotionOutputError,
    EmotionValidationError,
    analyze_complete_screenplay,
    analyze_dialogue_emotions,
    analyze_scene_emotions,
)
from app.services.pdf_service import build_emotion_report_pdf
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_project_owner,
)

emotion_bp = Blueprint("emotion", __name__)

VALID_EMOTION_MODES = {"dialogue", "scene", "screenplay"}


def _serialize_emotion_row(row) -> dict:
    """Serialize an emotion_analyses SQLite row into a camelCase JSON dict."""
    try:
        analysis_data = json.loads(row["analysis_json"])
    except (TypeError, json.JSONDecodeError):
        analysis_data = {}

    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "screenplayId": row["screenplay_id"],
        "analysisMode": row["analysis_mode"],
        "sceneId": row["scene_id"],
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


def _handle_emotion_error(exc: Exception):
    if isinstance(exc, EmotionValidationError):
        return jsonify({"error": str(exc)}), 400
    if isinstance(exc, EmotionOutputError):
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
            "Groq 429 rate limit headers (emotion): %s", rate_headers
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
        return jsonify({"error": "Groq rejected the emotion analysis request."}), 400
    if isinstance(exc, (APIConnectionError, APIStatusError)):
        return (
            jsonify(
                {
                    "error": "Unable to reach Groq Cloud API right now. Please try again shortly."
                }
            ),
            502,
        )
    return jsonify({"error": "An unexpected error occurred during emotion analysis."}), 500


@emotion_bp.post("/api/emotion/analyze")
@login_required
@csrf_required
def analyze_emotion_route():
    """Run Emotion Detector analysis for dialogue, scene, or complete screenplay."""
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

    mode = str(payload.get("analysis_mode") or payload.get("analysisMode") or "").strip().lower()
    if mode not in VALID_EMOTION_MODES:
        return jsonify({"error": "analysis_mode must be 'dialogue', 'scene', or 'screenplay'."}), 400

    scene_id = str(payload.get("scene_id") or payload.get("sceneId") or "").strip() or None
    if mode in {"dialogue", "scene"} and not scene_id:
        return jsonify({"error": f"scene_id is required when analysis_mode is '{mode}'."}), 400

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
                "SELECT id, name, role FROM characters WHERE project_id = ? ORDER BY id ASC;",
                (project_id,),
            ).fetchall()
            characters = [
                {"id": r["id"], "name": r["name"], "role": r["role"]}
                for r in char_rows
            ]
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading screenplay data."}), 500

    target_scene = None
    target_scene_idx = 1
    if mode in {"dialogue", "scene"}:
        for idx, sc in enumerate(scenes, start=1):
            if isinstance(sc, dict) and str(sc.get("id") or "") == scene_id:
                target_scene = sc
                target_scene_idx = idx
                break
        if target_scene is None:
            return jsonify({"error": "Selected scene_id does not belong to this screenplay."}), 404

    project_context = {
        "title": proj_row["title"],
        "genre": proj_row["genre"],
        "tone": proj_row["tone"],
        "screenplayTitle": sp_row["title"],
    }

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "qwen/qwen3.8-27b")

    try:
        if mode == "dialogue":
            result = analyze_dialogue_emotions(
                target_scene,
                characters=characters,
                project_context=project_context,
                api_key=api_key,
                model=model,
                scene_index=target_scene_idx,
            )
        elif mode == "scene":
            result = analyze_scene_emotions(
                target_scene,
                characters=characters,
                project_context=project_context,
                api_key=api_key,
                model=model,
                scene_index=target_scene_idx,
            )
        else:
            result = analyze_complete_screenplay(
                scenes,
                characters=characters,
                project_context=project_context,
                api_key=api_key,
                model=model,
            )
    except Exception as exc:
        return _handle_emotion_error(exc)

    try:
        with db_session(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO emotion_analyses (
                    project_id, screenplay_id, analysis_mode, scene_id, model, analysis_json
                )
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id,
                    screenplay_id,
                    mode,
                    scene_id if mode in {"dialogue", "scene"} else None,
                    model,
                    json.dumps(result),
                ),
            )
            saved_row = conn.execute(
                "SELECT * FROM emotion_analyses WHERE id = ?;", (cursor.lastrowid,)
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while saving emotion analysis."}), 500

    return (
        jsonify(
            {
                "message": "Emotion analysis completed and saved.",
                "analysis": _serialize_emotion_row(saved_row),
            }
        ),
        201,
    )


@emotion_bp.get("/api/emotion")
@login_required
def list_emotion_analyses():
    """List saved Emotion Detector analyses for an owned project, newest first."""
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
                "SELECT * FROM emotion_analyses WHERE project_id = ? ORDER BY id DESC;",
                (project_id,),
            ).fetchall()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading emotion analyses."}), 500

    return jsonify({"analyses": [_serialize_emotion_row(r) for r in rows]}), 200


@emotion_bp.get("/api/emotion/<int:analysis_id>")
@login_required
def get_emotion_analysis(analysis_id: int):
    """Retrieve one saved Emotion Detector analysis owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = conn.execute(
                """
                SELECT ea.*
                FROM emotion_analyses ea
                JOIN projects p ON ea.project_id = p.id
                WHERE ea.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if row is None:
                return jsonify({"error": "Emotion analysis not found."}), 404
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading emotion analysis."}), 500

    return jsonify({"analysis": _serialize_emotion_row(row)}), 200


@emotion_bp.delete("/api/emotion/<int:analysis_id>")
@login_required
@csrf_required
def delete_emotion_analysis(analysis_id: int):
    """Delete one saved Emotion Detector analysis owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = conn.execute(
                """
                SELECT ea.id
                FROM emotion_analyses ea
                JOIN projects p ON ea.project_id = p.id
                WHERE ea.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if row is None:
                return jsonify({"error": "Emotion analysis not found."}), 404
            conn.execute("DELETE FROM emotion_analyses WHERE id = ?;", (analysis_id,))
    except sqlite3.Error:
        return jsonify({"error": "Database error while deleting emotion analysis."}), 500

    return jsonify({"message": "Emotion analysis deleted."}), 200


@emotion_bp.get("/api/emotion/<int:analysis_id>/pdf")
@login_required
def download_emotion_pdf(analysis_id: int):
    """Generate and return a downloadable PDF report for a saved emotion analysis."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            ea_row = conn.execute(
                """
                SELECT ea.*
                FROM emotion_analyses ea
                JOIN projects p ON ea.project_id = p.id
                WHERE ea.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if ea_row is None:
                return jsonify({"error": "Emotion analysis not found."}), 404

            proj_row = conn.execute(
                "SELECT id, title, genre, format FROM projects WHERE id = ?;",
                (ea_row["project_id"],),
            ).fetchone()
            sp_row = conn.execute(
                "SELECT id, title FROM screenplays WHERE id = ?;",
                (ea_row["screenplay_id"],),
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while assembling emotion PDF report."}), 500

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
        "analysisMode": ea_row["analysis_mode"],
        "analysis": json.loads(ea_row["analysis_json"]),
    }

    pdf_bytes = build_emotion_report_pdf(report_payload)
    safe_title = re.sub(
        r"[^a-zA-Z0-9_-]+", "_", (proj_row["title"] if proj_row else "Scriptoria")
    ).strip("_")
    filename = f"{safe_title or 'Scriptoria'}_Emotion_Report.pdf"

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
