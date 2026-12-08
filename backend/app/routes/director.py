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
from app.services.director_service import (
    analyze_complete_screenplay,
    analyze_individual_scene,
)
from app.services.pdf_service import build_director_report_pdf
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_project_owner,
)

director_bp = Blueprint("director", __name__)

VALID_DIRECTOR_MODES = {"scene", "screenplay"}
MAX_COMPLETE_SCREENPLAY_SCENES = 12
BATCH_SCENE_SIZE = 6


def _serialize_director_row(row) -> dict:
    """Serialize a director_analyses SQLite row into a camelCase JSON dict."""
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
            "Groq 429 rate limit headers (director): %s", rate_headers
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
        return jsonify({"error": "Groq rejected the director analysis request."}), 400
    if isinstance(exc, (APIConnectionError, APIStatusError)):
        return (
            jsonify(
                {
                    "error": "Unable to reach Groq Cloud API right now. Please try again shortly."
                }
            ),
            502,
        )
    return jsonify({"error": "An unexpected error occurred during director analysis."}), 500


def _run_screenplay_analysis_batched(
    scenes: list[dict],
    project_context: dict,
    *,
    api_key: str,
    model: str,
) -> dict:
    """Run complete screenplay analysis safely in ordered batches if > 6 scenes."""
    if len(scenes) <= BATCH_SCENE_SIZE:
        return analyze_complete_screenplay(
            scenes,
            project_context,
            api_key=api_key,
            model=model,
        )

    first_batch = scenes[:BATCH_SCENE_SIZE]
    rest_batch = scenes[BATCH_SCENE_SIZE:]

    first_result = analyze_complete_screenplay(
        first_batch,
        project_context,
        api_key=api_key,
        model=model,
    )

    continuity_ctx = dict(project_context)
    continuity_ctx["visualStyle"] = (
        f"{project_context.get('visualStyle', '')} | "
        f"Consistency Guide: {first_result.get('visual_consistency_guide', '')}"
    ).strip(" |")

    second_result = analyze_complete_screenplay(
        rest_batch,
        continuity_ctx,
        api_key=api_key,
        model=model,
    )

    merged_plan = list(first_result.get("scene_by_scene_plan") or []) + list(
        second_result.get("scene_by_scene_plan") or []
    )
    first_result["scene_by_scene_plan"] = merged_plan
    first_result["total_scenes"] = len(merged_plan)
    return first_result


@director_bp.post("/api/director/analyze")
@login_required
@csrf_required
def analyze_director_route():
    """Run AI Director Assistant analysis for an individual scene or complete screenplay."""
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
    if mode not in VALID_DIRECTOR_MODES:
        return jsonify({"error": "analysis_mode must be 'scene' or 'screenplay'."}), 400

    scene_id = str(payload.get("scene_id") or payload.get("sceneId") or "").strip() or None
    if mode == "scene" and not scene_id:
        return jsonify({"error": "scene_id is required when analysis_mode is 'scene'."}), 400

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
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading screenplay data."}), 500

    target_scene = None
    if mode == "scene":
        for sc in scenes:
            if isinstance(sc, dict) and str(sc.get("id") or "") == scene_id:
                target_scene = sc
                break
        if target_scene is None:
            return jsonify({"error": "Selected scene_id does not belong to this screenplay."}), 404
    else:
        if len(scenes) > MAX_COMPLETE_SCREENPLAY_SCENES:
            return (
                jsonify(
                    {
                        "error": (
                            f"Screenplay has {len(scenes)} scenes, exceeding the {MAX_COMPLETE_SCREENPLAY_SCENES}-scene "
                            "limit for complete screenplay direction. Please analyze individual scenes instead."
                        )
                    }
                ),
                400,
            )

    project_context = {
        "title": proj_row["title"],
        "genre": proj_row["genre"],
        "tone": proj_row["tone"],
        "visualStyle": proj_row["visual_style"],
        "screenplayTitle": sp_row["title"],
    }

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "qwen/qwen3.8-27b")

    try:
        if mode == "scene":
            result = analyze_individual_scene(
                target_scene,
                project_context,
                api_key=api_key,
                model=model,
            )
        else:
            result = _run_screenplay_analysis_batched(
                scenes,
                project_context,
                api_key=api_key,
                model=model,
            )
    except Exception as exc:
        return _handle_groq_error(exc)

    try:
        with db_session(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO director_analyses (
                    project_id, screenplay_id, analysis_mode, scene_id, model, analysis_json
                )
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id,
                    screenplay_id,
                    mode,
                    scene_id if mode == "scene" else None,
                    model,
                    json.dumps(result),
                ),
            )
            saved_row = conn.execute(
                "SELECT * FROM director_analyses WHERE id = ?;", (cursor.lastrowid,)
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while saving director analysis."}), 500

    return (
        jsonify(
            {
                "message": "AI Director analysis completed and saved.",
                "analysis": _serialize_director_row(saved_row),
            }
        ),
        201,
    )


@director_bp.get("/api/director")
@login_required
def list_director_analyses():
    """List saved AI Director analyses for an owned project, newest first."""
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
                "SELECT * FROM director_analyses WHERE project_id = ? ORDER BY id DESC;",
                (project_id,),
            ).fetchall()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading director analyses."}), 500

    return jsonify({"analyses": [_serialize_director_row(r) for r in rows]}), 200


@director_bp.get("/api/director/<int:analysis_id>")
@login_required
def get_director_analysis(analysis_id: int):
    """Retrieve one saved AI Director analysis owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = conn.execute(
                """
                SELECT da.*
                FROM director_analyses da
                JOIN projects p ON da.project_id = p.id
                WHERE da.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if row is None:
                return jsonify({"error": "Director analysis not found."}), 404
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading director analysis."}), 500

    return jsonify({"analysis": _serialize_director_row(row)}), 200


@director_bp.delete("/api/director/<int:analysis_id>")
@login_required
@csrf_required
def delete_director_analysis(analysis_id: int):
    """Delete one saved AI Director analysis owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = conn.execute(
                """
                SELECT da.id
                FROM director_analyses da
                JOIN projects p ON da.project_id = p.id
                WHERE da.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if row is None:
                return jsonify({"error": "Director analysis not found."}), 404
            conn.execute("DELETE FROM director_analyses WHERE id = ?;", (analysis_id,))
    except sqlite3.Error:
        return jsonify({"error": "Database error while deleting director analysis."}), 500

    return jsonify({"message": "Director analysis deleted."}), 200


@director_bp.get("/api/director/<int:analysis_id>/pdf")
@login_required
def download_director_pdf(analysis_id: int):
    """Generate and return a downloadable PDF report for a saved AI Director analysis."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            da_row = conn.execute(
                """
                SELECT da.*
                FROM director_analyses da
                JOIN projects p ON da.project_id = p.id
                WHERE da.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if da_row is None:
                return jsonify({"error": "Director analysis not found."}), 404

            proj_row = conn.execute(
                "SELECT id, title, genre, format FROM projects WHERE id = ?;",
                (da_row["project_id"],),
            ).fetchone()
            sp_row = conn.execute(
                "SELECT id, title FROM screenplays WHERE id = ?;",
                (da_row["screenplay_id"],),
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while assembling director PDF report."}), 500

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
        "analysisMode": da_row["analysis_mode"],
        "analysis": json.loads(da_row["analysis_json"]),
    }

    pdf_bytes = build_director_report_pdf(report_payload)
    safe_title = re.sub(
        r"[^a-zA-Z0-9_-]+", "_", (proj_row["title"] if proj_row else "Scriptoria")
    ).strip("_")
    filename = f"{safe_title or 'Scriptoria'}_Director_Report.pdf"

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
