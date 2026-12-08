from io import BytesIO
import json
from pathlib import Path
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
from app.services.pdf_service import build_vfx_report_pdf
from app.services.vfx_service import VALID_VFX_MODES, analyze_vfx
from app.services.video_service import (
    VideoValidationError,
    extract_representative_frames,
    extract_video_metadata,
    generate_secure_video_path,
)
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_project_owner,
)

vfx_bp = Blueprint("vfx", __name__)


def _serialize_video_row(row) -> dict:
    """Serialize vfx_videos row without ever exposing internal storage paths."""
    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "screenplayId": row["screenplay_id"],
        "originalFilename": row["original_filename"],
        "mimeType": row["mime_type"],
        "fileSizeBytes": row["file_size_bytes"],
        "durationSeconds": row["duration_seconds"],
        "fps": row["fps"],
        "width": row["width"],
        "height": row["height"],
        "frameCount": row["frame_count"],
        "createdAt": row["created_at"],
    }


def _serialize_vfx_analysis_row(row) -> dict:
    """Serialize vfx_analyses row into a camelCase JSON dict."""
    try:
        analysis_data = json.loads(row["analysis_json"])
    except (TypeError, json.JSONDecodeError):
        analysis_data = {}

    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "screenplayId": row["screenplay_id"],
        "videoId": row["video_id"],
        "analysisMode": row["analysis_mode"],
        "currency": row["currency"],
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
        status = 503 if "GROQ_API_KEY" in message else 400 if "must" in message or "At most" in message or "At least" in message else 502
        return jsonify({"error": message}), status
    if isinstance(exc, AuthenticationError):
        return (
            jsonify({"error": "Groq API authentication failed. Please check GROQ_API_KEY on the server."}),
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
        current_app.logger.warning("Groq 429 rate limit headers (vfx): %s", rate_headers)
        reset_hint = (
            rate_headers.get("retry-after")
            or rate_headers.get("x-ratelimit-reset-tokens")
        )
        wait_note = f" Try again in {reset_hint}." if reset_hint else " Please wait a moment and try again."
        return jsonify({"error": f"Groq API rate limit reached.{wait_note}", "rateLimit": rate_headers}), 429
    if isinstance(exc, NotFoundError):
        return (
            jsonify({"error": "Configured Groq model was not found or is unavailable. Please check GROQ_MODEL on the server."}),
            400,
        )
    if isinstance(exc, BadRequestError):
        return jsonify({"error": "Groq rejected the VFX analysis request."}), 400
    if isinstance(exc, (APIConnectionError, APIStatusError)):
        return jsonify({"error": "Unable to reach Groq Cloud API right now. Please try again shortly."}), 502
    return jsonify({"error": "An unexpected error occurred during VFX analysis."}), 500


@vfx_bp.post("/api/vfx/upload-video")
@login_required
@csrf_required
def upload_vfx_video():
    """Upload a video clip for VFX analysis, validate with OpenCV, and store metadata."""
    user_id = get_current_user_id()

    project_id, err = _parse_int_param(
        request.form.get("project_id") or request.form.get("projectId"), "project_id"
    )
    if err:
        return jsonify({"error": err}), 400
    if project_id is None:
        return jsonify({"error": "project_id is required."}), 400

    screenplay_id, sp_err = _parse_int_param(
        request.form.get("screenplay_id") or request.form.get("screenplayId"),
        "screenplay_id",
    )
    if sp_err:
        return jsonify({"error": sp_err}), 400

    file = request.files.get("file")
    if file is None or not file.filename:
        return jsonify({"error": "A video file is required."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            if verify_project_owner(conn, project_id, user_id) is None:
                return jsonify({"error": "Project not found."}), 404
            if screenplay_id is not None:
                sp_row = conn.execute(
                    "SELECT id FROM screenplays WHERE id = ? AND project_id = ?;",
                    (screenplay_id, project_id),
                ).fetchone()
                if sp_row is None:
                    return jsonify({"error": "Screenplay not found for this project."}), 404
    except sqlite3.Error:
        return jsonify({"error": "Database error while validating project."}), 500

    upload_dir = current_app.config["VFX_UPLOAD_DIR"]
    max_bytes = current_app.config["MAX_CONTENT_LENGTH"]
    max_duration = current_app.config["VFX_MAX_DURATION_SECONDS"]
    allowed_exts = current_app.config["VFX_ALLOWED_EXTENSIONS"]

    dest_path = None
    try:
        stored_filename, dest_path = generate_secure_video_path(
            upload_dir, project_id, file.filename, allowed_exts
        )
        file.save(str(dest_path))

        metadata = extract_video_metadata(
            dest_path,
            upload_dir=upload_dir,
            max_bytes=max_bytes,
            max_duration_seconds=max_duration,
            allowed_extensions=allowed_exts,
        )

        display_name = Path(file.filename).name[:255]
        with db_session(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO vfx_videos (
                    project_id, screenplay_id, original_filename, stored_filename,
                    stored_path, mime_type, file_size_bytes, duration_seconds,
                    fps, width, height, frame_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id,
                    screenplay_id,
                    display_name,
                    stored_filename,
                    str(dest_path),
                    (file.mimetype or "")[:100],
                    metadata["file_size_bytes"],
                    metadata["duration_seconds"],
                    metadata["fps"],
                    metadata["width"],
                    metadata["height"],
                    metadata["frame_count"],
                ),
            )
            video_row = conn.execute(
                "SELECT * FROM vfx_videos WHERE id = ?;", (cursor.lastrowid,)
            ).fetchone()
    except VideoValidationError as exc:
        if dest_path is not None:
            dest_path.unlink(missing_ok=True)
        return jsonify({"error": str(exc)}), 400
    except sqlite3.Error:
        if dest_path is not None:
            dest_path.unlink(missing_ok=True)
        return jsonify({"error": "Database error while saving video metadata."}), 500
    except Exception:
        if dest_path is not None:
            dest_path.unlink(missing_ok=True)
        return jsonify({"error": "Failed to process uploaded video."}), 500

    return (
        jsonify(
            {
                "message": "Video uploaded and validated.",
                "video": _serialize_video_row(video_row),
            }
        ),
        201,
    )


@vfx_bp.get("/api/vfx/videos")
@login_required
def list_vfx_videos():
    """List uploaded video metadata belonging to an owned project."""
    user_id = get_current_user_id()
    project_id, err = _parse_int_param(request.args.get("project_id"), "project_id")
    if err:
        return jsonify({"error": err}), 400
    if project_id is None:
        return jsonify({"error": "project_id query parameter is required."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            if verify_project_owner(conn, project_id, user_id) is None:
                return jsonify({"error": "Project not found."}), 404
            rows = conn.execute(
                "SELECT * FROM vfx_videos WHERE project_id = ? ORDER BY id DESC;",
                (project_id,),
            ).fetchall()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading videos."}), 500

    return jsonify({"videos": [_serialize_video_row(r) for r in rows]}), 200


@vfx_bp.post("/api/vfx/analyze")
@login_required
@csrf_required
def analyze_vfx_route():
    """Run screenplay, video, or combined VFX analysis via Groq and save to SQLite3."""
    user_id = get_current_user_id()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    project_id, err = _parse_int_param(
        payload.get("project_id") or payload.get("projectId"), "project_id"
    )
    if err:
        return jsonify({"error": err}), 400
    if project_id is None:
        return jsonify({"error": "project_id is required."}), 400

    mode = str(
        payload.get("analysis_mode") or payload.get("analysisMode") or "screenplay"
    ).strip().lower()
    if mode not in VALID_VFX_MODES:
        return jsonify({"error": "analysis_mode must be 'screenplay', 'video', or 'combined'."}), 400

    screenplay_id, sp_err = _parse_int_param(
        payload.get("screenplay_id") or payload.get("screenplayId"), "screenplay_id"
    )
    if sp_err:
        return jsonify({"error": sp_err}), 400

    video_id, vid_err = _parse_int_param(
        payload.get("video_id") or payload.get("videoId"), "video_id"
    )
    if vid_err:
        return jsonify({"error": vid_err}), 400

    mapping_note = str(payload.get("mapping_note") or payload.get("mappingNote") or "").strip()

    db_path = current_app.config["SQLITE_DB_PATH"]
    scenes = []
    scene_analyses = []
    screenplay_title = ""
    video_row = None

    try:
        with db_session(db_path) as conn:
            if verify_project_owner(conn, project_id, user_id) is None:
                return jsonify({"error": "Project not found."}), 404

            if mode in {"screenplay", "combined"}:
                if screenplay_id is not None:
                    sp_row = conn.execute(
                        "SELECT * FROM screenplays WHERE id = ? AND project_id = ?;",
                        (screenplay_id, project_id),
                    ).fetchone()
                else:
                    sp_row = conn.execute(
                        "SELECT * FROM screenplays WHERE project_id = ? ORDER BY id DESC LIMIT 1;",
                        (project_id,),
                    ).fetchone()

                if sp_row is None:
                    return jsonify({"error": "Screenplay not found for this project."}), 404

                screenplay_id = sp_row["id"]
                screenplay_title = sp_row["title"]
                scenes = json.loads(sp_row["scenes_json"])
                if not scenes:
                    return jsonify({"error": "Selected screenplay has no scenes to analyze."}), 400

                sa_rows = conn.execute(
                    "SELECT scene_id, analysis_json FROM scene_analyses WHERE screenplay_id = ?;",
                    (screenplay_id,),
                ).fetchall()
                scene_analyses = [
                    {"sceneId": r["scene_id"], "analysis": json.loads(r["analysis_json"])}
                    for r in sa_rows
                ]

            if mode in {"video", "combined"}:
                if video_id is not None:
                    video_row = conn.execute(
                        "SELECT * FROM vfx_videos WHERE id = ? AND project_id = ?;",
                        (video_id, project_id),
                    ).fetchone()
                else:
                    video_row = conn.execute(
                        "SELECT * FROM vfx_videos WHERE project_id = ? ORDER BY id DESC LIMIT 1;",
                        (project_id,),
                    ).fetchone()

                if video_row is None:
                    return jsonify({"error": "Uploaded video not found for this project."}), 404
                video_id = video_row["id"]
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading VFX inputs."}), 500

    frames = []
    video_metadata = None
    if video_row is not None:
        try:
            extracted = extract_representative_frames(
                video_row["stored_path"],
                upload_dir=current_app.config["VFX_UPLOAD_DIR"],
                max_bytes=current_app.config["MAX_CONTENT_LENGTH"],
                max_duration_seconds=current_app.config["VFX_MAX_DURATION_SECONDS"],
                allowed_extensions=current_app.config["VFX_ALLOWED_EXTENSIONS"],
                max_frames=3,
            )
            frames = extracted["frames"]
            video_metadata = extracted["metadata"]
        except VideoValidationError as exc:
            return jsonify({"error": str(exc)}), 400

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "qwen/qwen3.8-27b")

    try:
        result = analyze_vfx(
            api_key,
            model,
            mode=mode,
            scenes=scenes,
            frames=frames,
            scene_analyses=scene_analyses,
            video_metadata=video_metadata,
            video_filename=video_row["original_filename"] if video_row else "",
            mapping_note=mapping_note,
            screenplay_title=screenplay_title,
        )
    except Exception as exc:
        return _handle_groq_error(exc)

    try:
        with db_session(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO vfx_analyses (
                    project_id, screenplay_id, video_id, analysis_mode,
                    currency, model, analysis_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id,
                    screenplay_id,
                    video_id,
                    mode,
                    result.get("currency", "INR"),
                    model,
                    json.dumps(result),
                ),
            )
            saved_row = conn.execute(
                "SELECT * FROM vfx_analyses WHERE id = ?;", (cursor.lastrowid,)
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while saving VFX analysis."}), 500

    return (
        jsonify(
            {
                "message": "VFX analysis completed and saved to SQLite.",
                "analysis": _serialize_vfx_analysis_row(saved_row),
            }
        ),
        201,
    )


@vfx_bp.get("/api/vfx")
@login_required
def list_vfx_analyses():
    """List saved VFX analyses for an owned project."""
    user_id = get_current_user_id()
    project_id, err = _parse_int_param(request.args.get("project_id"), "project_id")
    if err:
        return jsonify({"error": err}), 400
    if project_id is None:
        return jsonify({"error": "project_id query parameter is required."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            if verify_project_owner(conn, project_id, user_id) is None:
                return jsonify({"error": "Project not found."}), 404
            rows = conn.execute(
                "SELECT * FROM vfx_analyses WHERE project_id = ? ORDER BY id DESC;",
                (project_id,),
            ).fetchall()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading VFX analyses."}), 500

    return jsonify({"analyses": [_serialize_vfx_analysis_row(r) for r in rows]}), 200


@vfx_bp.get("/api/vfx/<int:analysis_id>")
@login_required
def get_vfx_analysis(analysis_id: int):
    """Retrieve a single saved VFX analysis if its project is owned by current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = conn.execute(
                """
                SELECT va.*
                FROM vfx_analyses va
                JOIN projects p ON va.project_id = p.id
                WHERE va.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while retrieving VFX analysis."}), 500

    if row is None:
        return jsonify({"error": "VFX analysis not found."}), 404

    return jsonify({"analysis": _serialize_vfx_analysis_row(row)}), 200


@vfx_bp.delete("/api/vfx/<int:analysis_id>")
@login_required
@csrf_required
def delete_vfx_analysis(analysis_id: int):
    """Delete a saved VFX analysis if its project is owned by current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = conn.execute(
                """
                SELECT va.id
                FROM vfx_analyses va
                JOIN projects p ON va.project_id = p.id
                WHERE va.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if row is None:
                return jsonify({"error": "VFX analysis not found."}), 404
            conn.execute("DELETE FROM vfx_analyses WHERE id = ?;", (analysis_id,))
    except sqlite3.Error:
        return jsonify({"error": "Database error while deleting VFX analysis."}), 500

    return jsonify({"message": "VFX analysis deleted."}), 200


@vfx_bp.get("/api/vfx/<int:analysis_id>/pdf")
@login_required
def download_vfx_analysis_pdf(analysis_id: int):
    """Generate and download a VFX Analysis PDF Report for an owned analysis."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]

    try:
        with db_session(db_path) as conn:
            va_row = conn.execute(
                """
                SELECT va.*
                FROM vfx_analyses va
                JOIN projects p ON va.project_id = p.id
                WHERE va.id = ? AND p.user_id = ?;
                """,
                (analysis_id, user_id),
            ).fetchone()
            if va_row is None:
                return jsonify({"error": "VFX analysis not found."}), 404

            proj_row = conn.execute(
                "SELECT id, title, genre, format FROM projects WHERE id = ?;",
                (va_row["project_id"],),
            ).fetchone()

            sp_row = None
            if va_row["screenplay_id"] is not None:
                sp_row = conn.execute(
                    "SELECT id, title FROM screenplays WHERE id = ?;",
                    (va_row["screenplay_id"],),
                ).fetchone()

            vid_row = None
            if va_row["video_id"] is not None:
                vid_row = conn.execute(
                    "SELECT original_filename, duration_seconds, width, height FROM vfx_videos WHERE id = ?;",
                    (va_row["video_id"],),
                ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while assembling VFX PDF report."}), 500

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
        "video": {
            "original_filename": vid_row["original_filename"],
            "duration_seconds": vid_row["duration_seconds"],
            "width": vid_row["width"],
            "height": vid_row["height"],
        }
        if vid_row
        else {},
        "analysis": json.loads(va_row["analysis_json"]),
    }

    pdf_bytes = build_vfx_report_pdf(report_payload)
    safe_title = re.sub(
        r"[^a-zA-Z0-9_-]+", "_", (proj_row["title"] if proj_row else "Scriptoria")
    ).strip("_")
    filename = f"{safe_title or 'Scriptoria'}_VFX_Analysis_Report.pdf"

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
