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
from app.services.groq_service import generate_production_plan
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_production_plan_owner,
    verify_project_owner,
)

production_bp = Blueprint("production", __name__)


def _serialize_plan_row(row) -> dict:
    """Convert a SQLite3 production_plans row into a camelCase JSON dict."""
    try:
        plan_data = json.loads(row["plan_json"])
    except (TypeError, json.JSONDecodeError):
        plan_data = {}

    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "screenplayId": row["screenplay_id"],
        "title": row["title"],
        "currency": row["currency"],
        "targetBudget": row["target_budget"],
        "model": row["model"],
        "plan": plan_data,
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
            "Groq 429 rate limit headers (production plan): %s", rate_headers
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
                    "error": "Groq rejected the production plan request. Please check your model or input."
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
        jsonify({"error": "An unexpected error occurred while generating the production plan."}),
        500,
    )


@production_bp.get("/api/production")
@login_required
def list_production_plans():
    """Retrieve saved production plans for projects owned by the current user."""
    user_id = get_current_user_id()
    project_id_raw = request.args.get("project_id")
    db_path = current_app.config["SQLITE_DB_PATH"]

    try:
        if project_id_raw is not None and project_id_raw != "":
            try:
                project_id = int(project_id_raw)
            except ValueError:
                return jsonify({"error": "Invalid project_id parameter."}), 400

            with db_session(db_path) as conn:
                if verify_project_owner(conn, project_id, user_id) is None:
                    return jsonify({"error": "Project not found."}), 404
                rows = conn.execute(
                    "SELECT * FROM production_plans WHERE project_id = ? ORDER BY id DESC;",
                    (project_id,),
                ).fetchall()
        else:
            with db_session(db_path) as conn:
                rows = conn.execute(
                    """
                    SELECT pp.*
                    FROM production_plans pp
                    JOIN projects p ON pp.project_id = p.id
                    WHERE p.user_id = ?
                    ORDER BY pp.id DESC;
                    """,
                    (user_id,),
                ).fetchall()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading production plans."}), 500

    return jsonify({"plans": [_serialize_plan_row(r) for r in rows]}), 200


@production_bp.get("/api/production/<int:plan_id>")
@login_required
def get_production_plan(plan_id: int):
    """Retrieve a single saved production plan by ID if owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            row = verify_production_plan_owner(conn, plan_id, user_id)
    except sqlite3.Error:
        return jsonify({"error": "Database error while retrieving production plan."}), 500

    if row is None:
        return jsonify({"error": "Production plan not found."}), 404

    return jsonify({"plan": _serialize_plan_row(row)}), 200


@production_bp.put("/api/production/<int:plan_id>")
@login_required
@csrf_required
def update_production_plan(plan_id: int):
    """Update a saved production plan (e.g. schedule statuses or edits) in SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    title = (payload.get("title") or "").strip()
    plan_data = payload.get("plan")
    if not title:
        return jsonify({"error": "Production plan title is required."}), 400
    if not isinstance(plan_data, dict):
        return jsonify({"error": "Valid plan object is required."}), 400

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            existing = verify_production_plan_owner(conn, plan_id, user_id)
            if existing is None:
                return jsonify({"error": "Production plan not found."}), 404

            conn.execute(
                """
                UPDATE production_plans
                SET title = ?, plan_json = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?;
                """,
                (title, json.dumps(plan_data), plan_id),
            )
            updated = conn.execute(
                "SELECT * FROM production_plans WHERE id = ?;", (plan_id,)
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while updating production plan."}), 500

    return (
        jsonify(
            {
                "message": "Production plan updated in SQLite.",
                "plan": _serialize_plan_row(updated),
            }
        ),
        200,
    )


@production_bp.delete("/api/production/<int:plan_id>")
@login_required
@csrf_required
def delete_production_plan(plan_id: int):
    """Delete a saved production plan from SQLite3 if owned by the current user."""
    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            if verify_production_plan_owner(conn, plan_id, user_id) is None:
                return jsonify({"error": "Production plan not found."}), 404
            conn.execute("DELETE FROM production_plans WHERE id = ?;", (plan_id,))
    except sqlite3.Error:
        return jsonify({"error": "Database error while deleting production plan."}), 500

    return jsonify({"message": "Production plan deleted."}), 200


@production_bp.post("/api/production/generate")
@login_required
@csrf_required
def generate_production_plan_route():
    """Generate a complete AI production plan from saved screenplay and scene analyses."""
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

    raw_sp_id = payload.get("screenplay_id") or payload.get("screenplayId")
    screenplay_id = None
    if raw_sp_id is not None and raw_sp_id != "":
        try:
            screenplay_id = int(raw_sp_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid screenplay_id."}), 400

    currency = (payload.get("currency") or "USD").strip().upper()[:10] or "USD"
    target_budget = str(payload.get("targetBudget") or payload.get("target_budget") or "").strip()

    user_id = get_current_user_id()
    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            proj_row = verify_project_owner(conn, project_id, user_id)
            if proj_row is None:
                return jsonify({"error": "Project not found."}), 404

            if screenplay_id is not None:
                sp_row = conn.execute(
                    "SELECT * FROM screenplays WHERE id = ? AND project_id = ?;",
                    (screenplay_id, project_id),
                ).fetchone()
                if sp_row is None:
                    return (
                        jsonify({"error": "Selected screenplay was not found for this project."}),
                        404,
                    )
            else:
                sp_row = conn.execute(
                    "SELECT * FROM screenplays WHERE project_id = ? ORDER BY id DESC LIMIT 1;",
                    (project_id,),
                ).fetchone()

            if sp_row is None:
                return (
                    jsonify(
                        {
                            "error": "No saved screenplay found for this project. Generate a screenplay first."
                        }
                    ),
                    400,
                )

            screenplay_id = sp_row["id"]
            scenes = json.loads(sp_row["scenes_json"])
            if not scenes:
                return jsonify({"error": "Selected screenplay has no scenes to plan."}), 400

            analysis_rows = conn.execute(
                "SELECT * FROM scene_analyses WHERE screenplay_id = ? ORDER BY id ASC;",
                (screenplay_id,),
            ).fetchall()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading project data."}), 500

    project_dict = {
        "id": proj_row["id"],
        "title": proj_row["title"],
        "genre": proj_row["genre"],
        "format": proj_row["format"],
    }
    screenplay_dict = {
        "id": sp_row["id"],
        "title": sp_row["title"],
        "scenes": scenes,
    }
    analyses_list = [
        {
            "sceneId": r["scene_id"],
            "analysis": json.loads(r["analysis_json"]),
        }
        for r in analysis_rows
    ]

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "llama-3.3-70b-versatile")

    try:
        plan_data = generate_production_plan(
            api_key=api_key,
            model=model,
            project=project_dict,
            screenplay=screenplay_dict,
            analyses=analyses_list,
            currency=currency,
            target_budget=target_budget,
        )
    except Exception as exc:
        return _handle_groq_error(exc)

    plan_title = f"{sp_row['title']} — Production Plan"
    shoot_days_count = len(plan_data.get("shootingSchedule") or []) or 1

    try:
        with db_session(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO production_plans (
                    project_id, screenplay_id, title, currency, target_budget, model, plan_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id,
                    screenplay_id,
                    plan_title,
                    currency,
                    target_budget,
                    model,
                    json.dumps(plan_data),
                ),
            )
            plan_id = cursor.lastrowid
            conn.execute(
                """
                UPDATE projects
                SET shoot_days = ?, stage = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?;
                """,
                (shoot_days_count, "Production Planning", project_id),
            )
            saved_row = conn.execute(
                "SELECT * FROM production_plans WHERE id = ?;", (plan_id,)
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while saving production plan."}), 500

    return (
        jsonify(
            {
                "message": "Production plan generated and saved to SQLite.",
                "plan": _serialize_plan_row(saved_row),
            }
        ),
        201,
    )
