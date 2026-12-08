from functools import wraps
import hmac
import secrets
from flask import current_app, jsonify, request, session
from app.db import db_session


def get_current_user_id() -> int | None:
    """Return the authenticated user's ID from the Flask session, or None."""
    user_id = session.get("user_id")
    if isinstance(user_id, int) and not isinstance(user_id, bool):
        return user_id
    return None


def get_or_create_csrf_token() -> str:
    """Return the current session's CSRF token, creating one if absent."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def rotate_csrf_token() -> str:
    """Generate and store a fresh CSRF token in the Flask session."""
    token = secrets.token_urlsafe(32)
    session["_csrf_token"] = token
    return token


def validate_csrf_token() -> bool:
    """Validate X-CSRF-Token header against the session CSRF token."""
    submitted = (request.headers.get("X-CSRF-Token") or "").strip()
    stored = session.get("_csrf_token") or ""
    if not submitted or not stored:
        return False
    return hmac.compare_digest(submitted, stored)


def csrf_required(fn):
    """Decorator enforcing CSRF token validation on state-changing routes."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not validate_csrf_token():
            return jsonify({"error": "Invalid or missing CSRF token."}), 403
        return fn(*args, **kwargs)

    return wrapper


def login_required(fn):
    """Decorator enforcing an authenticated, non-revoked Flask session."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user_id = get_current_user_id()
        if user_id is None:
            return jsonify({"error": "Authentication required."}), 401

        db_path = current_app.config.get("SQLITE_DB_PATH")
        if db_path:
            with db_session(db_path) as conn:
                row = conn.execute(
                    "SELECT session_version FROM users WHERE id = ?;",
                    (user_id,),
                ).fetchone()
            if row is None or session.get("session_version") != row["session_version"]:
                session.clear()
                return jsonify({"error": "Authentication required."}), 401

        return fn(*args, **kwargs)

    return wrapper


def verify_project_owner(conn, project_id: int, user_id: int):
    """Return the project row if owned by user_id, else None."""
    return conn.execute(
        "SELECT * FROM projects WHERE id = ? AND user_id = ?;",
        (project_id, user_id),
    ).fetchone()


def verify_screenplay_owner(conn, screenplay_id: int, user_id: int):
    """Return the screenplay row if its parent project is owned by user_id, else None."""
    return conn.execute(
        """
        SELECT s.*
        FROM screenplays s
        JOIN projects p ON s.project_id = p.id
        WHERE s.id = ? AND p.user_id = ?;
        """,
        (screenplay_id, user_id),
    ).fetchone()


def verify_character_owner(conn, character_id: int, user_id: int):
    """Return the character row if its parent project is owned by user_id, else None."""
    return conn.execute(
        """
        SELECT c.*
        FROM characters c
        JOIN projects p ON c.project_id = p.id
        WHERE c.id = ? AND p.user_id = ?;
        """,
        (character_id, user_id),
    ).fetchone()


def verify_analysis_owner(conn, analysis_id: int, user_id: int):
    """Return the scene analysis row if owned via screenplay -> project -> user_id."""
    return conn.execute(
        """
        SELECT sa.*
        FROM scene_analyses sa
        JOIN screenplays s ON sa.screenplay_id = s.id
        JOIN projects p ON s.project_id = p.id
        WHERE sa.id = ? AND p.user_id = ?;
        """,
        (analysis_id, user_id),
    ).fetchone()


def verify_production_plan_owner(conn, plan_id: int, user_id: int):
    """Return the production plan row if its parent project is owned by user_id, else None."""
    return conn.execute(
        """
        SELECT pp.*
        FROM production_plans pp
        JOIN projects p ON pp.project_id = p.id
        WHERE pp.id = ? AND p.user_id = ?;
        """,
        (plan_id, user_id),
    ).fetchone()


def verify_memory_owner(conn, memory_id: int, user_id: int):
    """Return the character memory row if its parent project is owned by user_id, else None."""
    return conn.execute(
        """
        SELECT cm.*
        FROM character_memories cm
        JOIN projects p ON cm.project_id = p.id
        WHERE cm.id = ? AND p.user_id = ?;
        """,
        (memory_id, user_id),
    ).fetchone()
