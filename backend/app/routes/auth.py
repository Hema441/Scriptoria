from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
import smtplib
import sqlite3
import time
from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from app.db import db_session
from app.services.email_service import (
    EmailConfigurationError,
    send_password_reset_otp_email,
)
from app.utils.auth import (
    csrf_required,
    get_current_user_id,
    get_or_create_csrf_token,
    rotate_csrf_token,
)

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
OTP_REGEX = re.compile(r"^\d{6}$")

OTP_EXPIRY_MINUTES = 5
RESET_TOKEN_EXPIRY_MINUTES = 10
RESEND_COOLDOWN_SECONDS = 60
MAX_OTP_ATTEMPTS = 5
IP_WINDOW_SECONDS = 900
IP_MAX_REQUESTS = 15
EMAIL_WINDOW_SECONDS = 3600
EMAIL_MAX_REQUESTS = 5

# In-memory rate-limiting stores (never store secrets, OTPs, or tokens)
_ip_requests: dict[str, list[float]] = {}
_email_requests: dict[str, list[float]] = {}
_email_last_sent: dict[str, float] = {}


def _serialize_user(row) -> dict:
    """Serialize a user row without ever exposing password_hash."""
    return {
        "id": row["id"],
        "fullName": row["full_name"],
        "email": row["email"],
        "createdAt": row["created_at"],
    }


def _normalize_email(raw_email: str) -> str:
    return (raw_email or "").strip().lower()


def _validate_password_strength(password: str) -> str | None:
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password):
        return "Password must contain at least one letter."
    if not re.search(r"[0-9]", password):
        return "Password must contain at least one number."
    return None


def _hash_otp(secret_key: str, user_id: int, otp: str, salt: str | None = None) -> str:
    """Create a salted HMAC-SHA256 hash of a 6-digit OTP."""
    use_salt = salt or secrets.token_hex(8)
    msg = f"otp:{user_id}:{use_salt}:{otp}".encode("utf-8")
    digest = hmac.new(secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{use_salt}${digest}"


def _verify_otp_hash(secret_key: str, user_id: int, otp: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, _ = stored_hash.split("$", 1)
    expected = _hash_otp(secret_key, user_id, otp, salt=salt)
    return hmac.compare_digest(expected, stored_hash)


def _hash_reset_token(secret_key: str, user_id: int, raw_token: str) -> str:
    msg = f"reset:{user_id}:{raw_token}".encode("utf-8")
    return hmac.new(secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def _check_rate_limits(email: str, ip_addr: str) -> tuple[bool, int | None, str | None]:
    """Check 60s resend cooldown, per-email hourly cap, and per-IP window."""
    now = time.time()

    last_sent = _email_last_sent.get(email)
    if last_sent is not None:
        elapsed = now - last_sent
        if elapsed < RESEND_COOLDOWN_SECONDS:
            wait = int(RESEND_COOLDOWN_SECONDS - elapsed) + 1
            return False, wait, f"Please wait {wait} seconds before requesting another code."

    ip_hist = [t for t in _ip_requests.get(ip_addr, []) if now - t < IP_WINDOW_SECONDS]
    if len(ip_hist) >= IP_MAX_REQUESTS:
        return False, 60, "Too many reset requests from this network. Please try again later."

    email_hist = [t for t in _email_requests.get(email, []) if now - t < EMAIL_WINDOW_SECONDS]
    if len(email_hist) >= EMAIL_MAX_REQUESTS:
        return False, 300, "Too many reset requests for this email. Please try again later."

    ip_hist.append(now)
    email_hist.append(now)
    _ip_requests[ip_addr] = ip_hist
    _email_requests[email] = email_hist
    _email_last_sent[email] = now
    return True, None, None


@auth_bp.get("/api/auth/csrf")
def get_csrf_token():
    """Return a session-bound CSRF token for state-changing requests."""
    token = get_or_create_csrf_token()
    return jsonify({"csrfToken": token}), 200


@auth_bp.post("/api/auth/register")
@csrf_required
def register():
    """Register a new user account using Werkzeug password hashing."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    full_name = (payload.get("fullName") or "").strip()
    email = _normalize_email(payload.get("email") or "")
    password = payload.get("password") or ""
    confirm_password = payload.get("confirmPassword") or ""

    errors = {}
    if not full_name:
        errors["fullName"] = "Full name is required."
    elif len(full_name) > 120:
        errors["fullName"] = "Full name must be 120 characters or fewer."

    if not email:
        errors["email"] = "Email address is required."
    elif not EMAIL_REGEX.match(email) or len(email) > 254:
        errors["email"] = "Please enter a valid email address."

    if not password:
        errors["password"] = "Password is required."
    else:
        pw_err = _validate_password_strength(password)
        if pw_err:
            errors["password"] = pw_err

    if not confirm_password:
        errors["confirmPassword"] = "Please confirm your password."
    elif password and password != confirm_password:
        errors["confirmPassword"] = "Passwords do not match."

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
    password_hash = generate_password_hash(password)

    try:
        with db_session(db_path) as conn:
            existing = conn.execute(
                "SELECT id FROM users WHERE email = ?;", (email,)
            ).fetchone()
            if existing is not None:
                return (
                    jsonify({"error": "An account with this email already exists."}),
                    409,
                )

            cursor = conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash)
                VALUES (?, ?, ?);
                """,
                (full_name, email, password_hash),
            )
            user_id = cursor.lastrowid
            user_row = conn.execute(
                "SELECT id, full_name, email, session_version, created_at FROM users WHERE id = ?;",
                (user_id,),
            ).fetchone()
    except sqlite3.IntegrityError:
        return jsonify({"error": "An account with this email already exists."}), 409
    except sqlite3.Error:
        return jsonify({"error": "Database error during registration."}), 500

    session.clear()
    session["user_id"] = user_row["id"]
    session["session_version"] = user_row["session_version"]
    session.permanent = False
    new_csrf = rotate_csrf_token()

    return (
        jsonify(
            {
                "message": "Registration successful.",
                "user": _serialize_user(user_row),
                "csrfToken": new_csrf,
            }
        ),
        201,
    )


@auth_bp.post("/api/auth/login")
@csrf_required
def login():
    """Authenticate an existing user and establish a fresh Flask session."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    email = _normalize_email(payload.get("email") or "")
    password = payload.get("password") or ""
    remember_me = bool(payload.get("rememberMe"))

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            user_row = conn.execute(
                """
                SELECT id, full_name, email, password_hash, session_version, created_at
                FROM users
                WHERE email = ?;
                """,
                (email,),
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error during login."}), 500

    if user_row is None or not check_password_hash(user_row["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session["user_id"] = user_row["id"]
    session["session_version"] = user_row["session_version"]
    session.permanent = remember_me
    new_csrf = rotate_csrf_token()

    return (
        jsonify(
            {
                "message": "Login successful.",
                "user": _serialize_user(user_row),
                "csrfToken": new_csrf,
            }
        ),
        200,
    )


@auth_bp.post("/api/auth/logout")
@csrf_required
def logout():
    """Terminate the current authenticated session."""
    session.clear()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.get("/api/auth/me")
def get_current_user():
    """Return the currently authenticated user profile (read-only)."""
    user_id = get_current_user_id()
    if user_id is None:
        return jsonify({"error": "Authentication required."}), 401

    db_path = current_app.config["SQLITE_DB_PATH"]
    try:
        with db_session(db_path) as conn:
            user_row = conn.execute(
                "SELECT id, full_name, email, session_version, created_at FROM users WHERE id = ?;",
                (user_id,),
            ).fetchone()
    except sqlite3.Error:
        return jsonify({"error": "Database error while loading profile."}), 500

    if user_row is None or session.get("session_version") != user_row["session_version"]:
        session.clear()
        return jsonify({"error": "Authentication required."}), 401

    return jsonify({"user": _serialize_user(user_row)}), 200


@auth_bp.post("/api/auth/forgot-password")
@csrf_required
def forgot_password():
    """Generate a 6-digit OTP, store its hash, and email it via Gmail SMTP."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    email = _normalize_email(payload.get("email") or "")
    if not email or not EMAIL_REGEX.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    ip_addr = request.remote_addr or "unknown"
    allowed, retry_after, rate_msg = _check_rate_limits(email, ip_addr)
    if not allowed:
        return jsonify({"error": rate_msg, "retryAfter": retry_after}), 429

    db_path = current_app.config["SQLITE_DB_PATH"]
    secret_key = current_app.config["SECRET_KEY"]

    try:
        with db_session(db_path) as conn:
            user_row = conn.execute(
                "SELECT id, full_name, email FROM users WHERE email = ?;",
                (email,),
            ).fetchone()

            if user_row is not None:
                otp = f"{secrets.randbelow(1_000_000):06d}"
                otp_hash = _hash_otp(secret_key, user_row["id"], otp)
                expires_at = (
                    datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRY_MINUTES)
                ).isoformat()

                conn.execute(
                    """
                    UPDATE password_reset_tokens
                    SET used_at = CURRENT_TIMESTAMP
                    WHERE user_id = ? AND token_type = 'otp' AND used_at IS NULL;
                    """,
                    (user_row["id"],),
                )
                cursor = conn.execute(
                    """
                    INSERT INTO password_reset_tokens (
                        user_id, token_hash, token_type, failed_attempts, expires_at
                    )
                    VALUES (?, ?, 'otp', 0, ?);
                    """,
                    (user_row["id"], otp_hash, expires_at),
                )
                otp_row_id = cursor.lastrowid

                try:
                    send_password_reset_otp_email(
                        current_app.config,
                        recipient_email=user_row["email"],
                        full_name=user_row["full_name"],
                        otp=otp,
                    )
                except EmailConfigurationError:
                    conn.execute(
                        "UPDATE password_reset_tokens SET used_at = CURRENT_TIMESTAMP WHERE id = ?;",
                        (otp_row_id,),
                    )
                    return (
                        jsonify(
                            {
                                "error": "Email delivery is not configured on the server. Please configure SMTP settings."
                            }
                        ),
                        503,
                    )
                except smtplib.SMTPException:
                    conn.execute(
                        "UPDATE password_reset_tokens SET used_at = CURRENT_TIMESTAMP WHERE id = ?;",
                        (otp_row_id,),
                    )
                    current_app.logger.warning("Failed to deliver password reset OTP via SMTP.")
                    return (
                        jsonify(
                            {
                                "error": "Unable to send verification email right now. Please try again shortly."
                            }
                        ),
                        502,
                    )
    except sqlite3.Error:
        return jsonify({"error": "Database error while processing reset request."}), 500

    return (
        jsonify(
            {
                "message": "If an account with that email exists, a 6-digit verification code has been sent.",
                "cooldownSeconds": RESEND_COOLDOWN_SECONDS,
            }
        ),
        200,
    )


@auth_bp.post("/api/auth/verify-reset-otp")
@csrf_required
def verify_reset_otp():
    """Verify a 6-digit OTP and issue a short-lived reset authorization token."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    email = _normalize_email(payload.get("email") or "")
    otp = str(payload.get("otp") or "").strip()

    if not email or not EMAIL_REGEX.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if not OTP_REGEX.match(otp):
        return jsonify({"error": "Please enter a valid 6-digit verification code."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    secret_key = current_app.config["SECRET_KEY"]

    try:
        with db_session(db_path) as conn:
            user_row = conn.execute(
                "SELECT id FROM users WHERE email = ?;", (email,)
            ).fetchone()
            if user_row is None:
                return jsonify({"error": "Invalid or expired verification code."}), 400

            otp_row = conn.execute(
                """
                SELECT * FROM password_reset_tokens
                WHERE user_id = ? AND token_type = 'otp' AND used_at IS NULL
                ORDER BY id DESC LIMIT 1;
                """,
                (user_row["id"],),
            ).fetchone()
            if otp_row is None:
                return jsonify({"error": "Invalid or expired verification code."}), 400

            now_utc = datetime.now(timezone.utc)
            if datetime.fromisoformat(otp_row["expires_at"]) < now_utc:
                conn.execute(
                    "UPDATE password_reset_tokens SET used_at = CURRENT_TIMESTAMP WHERE id = ?;",
                    (otp_row["id"],),
                )
                return (
                    jsonify(
                        {
                            "error": "Verification code has expired. Please request a new code."
                        }
                    ),
                    400,
                )

            if otp_row["failed_attempts"] >= MAX_OTP_ATTEMPTS:
                conn.execute(
                    "UPDATE password_reset_tokens SET used_at = CURRENT_TIMESTAMP WHERE id = ?;",
                    (otp_row["id"],),
                )
                return (
                    jsonify(
                        {
                            "error": "Too many incorrect attempts. Please request a new verification code."
                        }
                    ),
                    429,
                )

            if not _verify_otp_hash(secret_key, user_row["id"], otp, otp_row["token_hash"]):
                new_attempts = otp_row["failed_attempts"] + 1
                if new_attempts >= MAX_OTP_ATTEMPTS:
                    conn.execute(
                        """
                        UPDATE password_reset_tokens
                        SET failed_attempts = ?, used_at = CURRENT_TIMESTAMP
                        WHERE id = ?;
                        """,
                        (new_attempts, otp_row["id"]),
                    )
                    return (
                        jsonify(
                            {
                                "error": "Too many incorrect attempts. Please request a new verification code."
                            }
                        ),
                        429,
                    )

                conn.execute(
                    "UPDATE password_reset_tokens SET failed_attempts = ? WHERE id = ?;",
                    (new_attempts, otp_row["id"]),
                )
                remaining = MAX_OTP_ATTEMPTS - new_attempts
                return (
                    jsonify(
                        {
                            "error": f"Invalid verification code. {remaining} attempt(s) remaining."
                        }
                    ),
                    400,
                )

            # OTP is valid: consume OTP and issue short-lived reset token
            raw_reset_token = secrets.token_urlsafe(32)
            reset_hash = _hash_reset_token(secret_key, user_row["id"], raw_reset_token)
            reset_expires = (
                now_utc + timedelta(minutes=RESET_TOKEN_EXPIRY_MINUTES)
            ).isoformat()

            conn.execute(
                "UPDATE password_reset_tokens SET used_at = CURRENT_TIMESTAMP WHERE id = ?;",
                (otp_row["id"],),
            )
            conn.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND token_type = 'reset' AND used_at IS NULL;
                """,
                (user_row["id"],),
            )
            conn.execute(
                """
                INSERT INTO password_reset_tokens (
                    user_id, token_hash, token_type, failed_attempts, expires_at
                )
                VALUES (?, ?, 'reset', 0, ?);
                """,
                (user_row["id"], reset_hash, reset_expires),
            )
    except sqlite3.Error:
        return jsonify({"error": "Database error while verifying code."}), 500

    return (
        jsonify(
            {
                "message": "Verification code confirmed.",
                "resetToken": raw_reset_token,
            }
        ),
        200,
    )


@auth_bp.post("/api/auth/reset-password")
@csrf_required
def reset_password():
    """Reset the user's password using a verified one-time reset authorization token."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    email = _normalize_email(payload.get("email") or "")
    raw_token = str(
        payload.get("reset_token") or payload.get("resetToken") or ""
    ).strip()
    new_password = payload.get("new_password") or payload.get("newPassword") or ""
    confirm_password = (
        payload.get("confirm_password") or payload.get("confirmPassword") or ""
    )

    if not email or not EMAIL_REGEX.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if not raw_token:
        return jsonify({"error": "Reset authorization token is required."}), 400

    pw_err = _validate_password_strength(new_password)
    if pw_err:
        return jsonify({"error": pw_err}), 400
    if new_password != confirm_password:
        return jsonify({"error": "Passwords do not match."}), 400

    db_path = current_app.config["SQLITE_DB_PATH"]
    secret_key = current_app.config["SECRET_KEY"]

    try:
        with db_session(db_path) as conn:
            user_row = conn.execute(
                "SELECT id FROM users WHERE email = ?;", (email,)
            ).fetchone()
            if user_row is None:
                return (
                    jsonify({"error": "Invalid or expired reset authorization."}),
                    400,
                )

            reset_hash = _hash_reset_token(secret_key, user_row["id"], raw_token)
            token_row = conn.execute(
                """
                SELECT * FROM password_reset_tokens
                WHERE user_id = ? AND token_hash = ? AND token_type = 'reset'
                LIMIT 1;
                """,
                (user_row["id"], reset_hash),
            ).fetchone()

            if token_row is None or token_row["used_at"] is not None:
                return (
                    jsonify(
                        {
                            "error": "Invalid or already used reset authorization. Please request a new code."
                        }
                    ),
                    400,
                )

            if datetime.fromisoformat(token_row["expires_at"]) < datetime.now(timezone.utc):
                conn.execute(
                    "UPDATE password_reset_tokens SET used_at = CURRENT_TIMESTAMP WHERE id = ?;",
                    (token_row["id"],),
                )
                return (
                    jsonify(
                        {
                            "error": "Reset authorization has expired. Please request a new verification code."
                        }
                    ),
                    400,
                )

            new_hash = generate_password_hash(new_password)
            conn.execute(
                """
                UPDATE users
                SET password_hash = ?, session_version = session_version + 1, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?;
                """,
                (new_hash, user_row["id"]),
            )
            conn.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND used_at IS NULL;
                """,
                (user_row["id"],),
            )
    except sqlite3.Error:
        return jsonify({"error": "Database error while resetting password."}), 500

    session.clear()
    new_csrf = rotate_csrf_token()

    return (
        jsonify(
            {
                "message": "Password reset successfully. Please sign in with your new password.",
                "csrfToken": new_csrf,
            }
        ),
        200,
    )
