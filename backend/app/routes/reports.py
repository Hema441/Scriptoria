from io import BytesIO
import json
import re
import sqlite3
from flask import Blueprint, current_app, jsonify, request, send_file
from app.db import db_session
from app.services.pdf_service import build_production_report_pdf
from app.utils.auth import get_current_user_id, login_required, verify_project_owner

reports_bp = Blueprint("reports", __name__)


def _parse_optional_int(raw_val, field_name: str):
    if raw_val is None or raw_val == "":
        return None, None
    try:
        parsed = int(raw_val)
        if parsed <= 0:
            return None, f"Invalid {field_name} parameter."
        return parsed, None
    except (TypeError, ValueError):
        return None, f"Invalid {field_name} parameter."


def _assemble_production_report(
    db_path: str,
    project_id: int,
    user_id: int,
    screenplay_id: int | None = None,
    plan_id: int | None = None,
):
    """Gather all saved SQLite records for a project owned by user_id."""
    with db_session(db_path) as conn:
        proj_row = verify_project_owner(conn, project_id, user_id)
        if proj_row is None:
            return None, ("Project not found.", 404)

        # Screenplay
        if screenplay_id is not None:
            sp_row = conn.execute(
                "SELECT * FROM screenplays WHERE id = ? AND project_id = ?;",
                (screenplay_id, project_id),
            ).fetchone()
            if sp_row is None:
                return None, ("Selected screenplay not found for this project.", 404)
        else:
            sp_row = conn.execute(
                "SELECT * FROM screenplays WHERE project_id = ? ORDER BY id DESC LIMIT 1;",
                (project_id,),
            ).fetchone()

        # Production Plan
        if plan_id is not None:
            plan_row = conn.execute(
                "SELECT * FROM production_plans WHERE id = ? AND project_id = ?;",
                (plan_id, project_id),
            ).fetchone()
            if plan_row is None:
                return None, ("Selected production plan not found for this project.", 404)
        else:
            plan_row = conn.execute(
                "SELECT * FROM production_plans WHERE project_id = ? ORDER BY id DESC LIMIT 1;",
                (project_id,),
            ).fetchone()

        # Story (prefer story linked to selected screenplay, else latest for project)
        story_row = None
        if sp_row is not None and sp_row["story_id"] is not None:
            story_row = conn.execute(
                "SELECT * FROM stories WHERE id = ? AND project_id = ?;",
                (sp_row["story_id"], project_id),
            ).fetchone()
        if story_row is None:
            story_row = conn.execute(
                "SELECT * FROM stories WHERE project_id = ? ORDER BY id DESC LIMIT 1;",
                (project_id,),
            ).fetchone()

        # Characters
        char_rows = conn.execute(
            "SELECT * FROM characters WHERE project_id = ? ORDER BY id ASC;",
            (project_id,),
        ).fetchall()

        # Scene Analyses for selected screenplay
        analysis_rows = []
        if sp_row is not None:
            analysis_rows = conn.execute(
                "SELECT * FROM scene_analyses WHERE screenplay_id = ? ORDER BY id ASC;",
                (sp_row["id"],),
            ).fetchall()

    project_data = {
        "id": proj_row["id"],
        "title": proj_row["title"],
        "logline": proj_row["logline"],
        "genre": proj_row["genre"],
        "format": proj_row["format"],
        "tone": proj_row["tone"],
        "visualStyle": proj_row["visual_style"],
        "stage": proj_row["stage"],
        "shootDays": proj_row["shoot_days"],
    }

    story_data = None
    if story_row is not None:
        story_data = {
            "id": story_row["id"],
            "title": story_row["title"],
            "premise": story_row["premise"],
            "synopsis": story_row["synopsis"],
            "structure": story_row["structure"],
            "pacing": story_row["pacing"],
            "story": json.loads(story_row["story_json"]),
        }

    screenplay_data = None
    if sp_row is not None:
        screenplay_data = {
            "id": sp_row["id"],
            "storyId": sp_row["story_id"],
            "title": sp_row["title"],
            "model": sp_row["model"],
            "scenes": json.loads(sp_row["scenes_json"]),
        }

    characters_data = [
        {
            "id": c["id"],
            "name": c["name"],
            "age": c["age"],
            "gender": c["gender"],
            "role": c["role"],
            "appearance": c["appearance"],
            "traits": json.loads(c["traits_json"] or "[]"),
            "backstory": c["backstory"],
            "motivation": c["motivation"],
            "goals": c["goals"],
            "relationships": c["relationships"],
            "arc": c["arc"],
        }
        for c in char_rows
    ]

    analyses_data = [
        {
            "id": a["id"],
            "sceneId": a["scene_id"],
            "sceneNumber": a["scene_number"],
            "sceneHeading": a["scene_heading"],
            "analysis": json.loads(a["analysis_json"]),
        }
        for a in analysis_rows
    ]

    plan_data = None
    if plan_row is not None:
        plan_data = {
            "id": plan_row["id"],
            "screenplayId": plan_row["screenplay_id"],
            "title": plan_row["title"],
            "currency": plan_row["currency"],
            "targetBudget": plan_row["target_budget"],
            "plan": json.loads(plan_row["plan_json"]),
        }

    return {
        "project": project_data,
        "story": story_data,
        "screenplay": screenplay_data,
        "characters": characters_data,
        "sceneAnalyses": analyses_data,
        "productionPlan": plan_data,
    }, None


def _validate_report_params():
    project_id, err = _parse_optional_int(request.args.get("project_id"), "project_id")
    if err:
        return None, (err, 400)
    if project_id is None:
        return None, ("project_id query parameter is required.", 400)

    screenplay_id, err = _parse_optional_int(
        request.args.get("screenplay_id"), "screenplay_id"
    )
    if err:
        return None, (err, 400)

    plan_id, err = _parse_optional_int(request.args.get("plan_id"), "plan_id")
    if err:
        return None, (err, 400)

    return (project_id, screenplay_id, plan_id), None


@reports_bp.get("/api/reports/production")
@login_required
def get_production_report():
    """Return structured production report JSON assembled from SQLite3."""
    params, param_err = _validate_report_params()
    if param_err:
        return jsonify({"error": param_err[0]}), param_err[1]

    user_id = get_current_user_id()
    project_id, screenplay_id, plan_id = params
    db_path = current_app.config["SQLITE_DB_PATH"]

    try:
        report, err = _assemble_production_report(
            db_path, project_id, user_id, screenplay_id, plan_id
        )
    except sqlite3.Error:
        return jsonify({"error": "Database error while assembling production report."}), 500

    if err:
        return jsonify({"error": err[0]}), err[1]

    return jsonify({"report": report}), 200


@reports_bp.get("/api/reports/production/pdf")
@login_required
def download_production_report_pdf():
    """Generate and return a downloadable PDF production dossier."""
    params, param_err = _validate_report_params()
    if param_err:
        return jsonify({"error": param_err[0]}), param_err[1]

    user_id = get_current_user_id()
    project_id, screenplay_id, plan_id = params
    db_path = current_app.config["SQLITE_DB_PATH"]

    try:
        report, err = _assemble_production_report(
            db_path, project_id, user_id, screenplay_id, plan_id
        )
    except sqlite3.Error:
        return jsonify({"error": "Database error while assembling PDF report."}), 500

    if err:
        return jsonify({"error": err[0]}), err[1]

    pdf_bytes = build_production_report_pdf(report)
    safe_title = re.sub(
        r"[^a-zA-Z0-9_-]+", "_", report["project"]["title"] or "Scriptoria"
    ).strip("_")
    filename = f"{safe_title or 'Scriptoria'}_Production_Report.pdf"

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
