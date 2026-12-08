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
from app.services.groq_service import generate_story
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    login_required,
    verify_project_owner,
)

story_bp = Blueprint("story", __name__)


def _serialize_story_row(row) -> dict:
    """Convert a SQLite3 story row into a camelCase JSON response dict."""
    try:
        story_data = json.loads(row["story_json"])
    except (TypeError, json.JSONDecodeError):
        story_data = {
            "title": row["title"],
            "premise": row["premise"],
            "synopsis": row["synopsis"],
        }

    english_story = story_data.get("englishStory") if isinstance(story_data, dict) else None

    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "title": row["title"],
        "premise": row["premise"],
        "synopsis": row["synopsis"],
        "structure": row["structure"],
        "pacing": row["pacing"],
        "genre": row["genre"],
        "tone": row["tone"],
        "language": (row["language"] if "language" in row.keys() and row["language"] else "English"),
        "model": row["model"],
        "story": story_data,
        "englishStory": english_story,
        "createdAt": row["created_at"],
    }


@story_bp.get("/api/stories")
@login_required
def list_stories():
    """Retrieve saved generated stories for projects owned by the current user."""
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
                "SELECT * FROM stories WHERE project_id = ? ORDER BY id DESC;",
                (project_id,),
            ).fetchall()
    else:
        with db_session(db_path) as conn:
            rows = conn.execute(
                """
                SELECT s.*
                FROM stories s
                JOIN projects p ON s.project_id = p.id
                WHERE p.user_id = ?
                ORDER BY s.id DESC;
                """,
                (user_id,),
            ).fetchall()

    return jsonify({"stories": [_serialize_story_row(r) for r in rows]}), 200


@story_bp.post("/api/story/generate")
@login_required
@csrf_required
def generate_story_route():
    """Generate a film story treatment via Groq Cloud API and save it to SQLite3."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    premise = (payload.get("premise") or "").strip()
    structure = (payload.get("structure") or "Three-Act Structure").strip()
    pacing = (payload.get("pacing") or "Slow-Burn Suspense").strip()
    themes = (payload.get("themes") or "").strip()
    genre = (payload.get("genre") or "").strip()
    project_format = (payload.get("format") or payload.get("projectFormat") or "").strip()
    raw_tone = payload.get("tone")
    if isinstance(raw_tone, list):
        tone = ", ".join(dict.fromkeys(str(t).strip() for t in raw_tone if str(t).strip()))
    else:
        tone = (raw_tone or "").strip()
    language = (payload.get("language") or "").strip()
    project_title = (payload.get("projectTitle") or "").strip()

    raw_project_id = payload.get("project_id")
    if raw_project_id is None:
        raw_project_id = payload.get("projectId")

    project_id = None
    if raw_project_id is not None and raw_project_id != "":
        try:
            project_id = int(raw_project_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid project_id."}), 400

    errors = {}
    if not premise:
        errors["premise"] = "Core premise / film idea is required."
    elif len(premise) > 2000:
        errors["premise"] = "Premise must be 2000 characters or fewer."

    if errors:
        return (
            jsonify(
                {
                    "error": "Please provide a valid film premise before generating.",
                    "errors": errors,
                }
            ),
            400,
        )

    db_path = current_app.config["SQLITE_DB_PATH"]
    user_id = get_current_user_id()
    if project_id is not None:
        with db_session(db_path) as conn:
            project_row = verify_project_owner(conn, project_id, user_id)
            if project_row is None:
                return jsonify({"error": "Selected project was not found."}), 404
            if not genre:
                genre = (project_row["genre"] or "").strip()
            if not project_format:
                project_format = (project_row["format"] or "").strip()
            if not tone:
                tone = (project_row["tone"] or "").strip()
            if not language and "language" in project_row.keys():
                language = (project_row["language"] or "").strip()
            if not project_title:
                project_title = (project_row["title"] or "").strip()

    genre = genre or "Drama"
    project_format = project_format or "Feature Film"
    tone = tone or "Cinematic, Atmospheric"
    language = language or "English"

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model = current_app.config.get("GROQ_MODEL", "llama-3.3-70b-versatile")

    try:
        story = generate_story(
            api_key=api_key,
            model=model,
            premise=premise,
            genre=genre,
            project_format=project_format,
            tone=tone,
            language=language,
            structure=structure,
            pacing=pacing,
            themes=themes,
            project_title=project_title,
        )

        english_story = None
        if language.lower() != "english":
            english_story = generate_story(
                api_key=api_key,
                model=model,
                premise=premise,
                genre=genre,
                project_format=project_format,
                tone=tone,
                language="English",
                structure=structure,
                pacing=pacing,
                themes=themes,
                project_title=project_title,
            )
            story["englishStory"] = english_story

        with db_session(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO stories (
                    project_id, title, premise, synopsis, structure,
                    pacing, genre, tone, language, model, story_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id,
                    story["title"],
                    story["premise"],
                    story["synopsis"],
                    structure,
                    pacing,
                    genre,
                    tone,
                    language,
                    model,
                    json.dumps(story),
                ),
            )
            story_id = cursor.lastrowid

        return (
            jsonify(
                {
                    "story": story,
                    "englishStory": english_story,
                    "storyId": story_id,
                    "projectId": project_id,
                    "language": language,
                    "model": model,
                }
            ),
            200,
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
        current_app.logger.warning("Groq 429 rate limit headers (story): %s", rate_headers)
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
                    "error": "Groq rejected the generation request. Please check your model or input."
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
            jsonify({"error": "An unexpected error occurred while generating the story."}),
            500,
        )
