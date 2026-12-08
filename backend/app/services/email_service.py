from email.message import EmailMessage
import smtplib
import ssl


class EmailConfigurationError(RuntimeError):
    """Raised when SMTP settings are incomplete on the server."""


def send_password_reset_otp_email(
    config: dict,
    *,
    recipient_email: str,
    full_name: str,
    otp: str,
) -> None:
    """Send a Scriptoria-branded 6-digit password reset OTP via SMTP TLS."""
    host = (config.get("SMTP_HOST") or "").strip()
    port = int(config.get("SMTP_PORT") or 587)
    username = (config.get("SMTP_USER") or "").strip()
    password = (config.get("SMTP_PASSWORD") or "").strip()
    sender = (config.get("SMTP_FROM") or username).strip()

    if not host or not username or not password or not sender:
        raise EmailConfigurationError(
            "SMTP email delivery is not configured on the server."
        )

    greeting_name = (full_name or "Filmmaker").strip()

    msg = EmailMessage()
    msg["Subject"] = "Scriptoria — Password Reset Verification Code"
    msg["From"] = f"Scriptoria <{sender}>" if "<" not in sender else sender
    msg["To"] = recipient_email

    text_body = (
        f"Hello {greeting_name},\n\n"
        "We received a request to reset your Scriptoria account password.\n\n"
        f"Your 6-digit verification code is: {otp}\n\n"
        "This code expires in 5 minutes and can only be used once.\n\n"
        "Security Notice: If you did not request a password reset, please ignore this "
        "email and never share this code with anyone.\n\n"
        "— Scriptoria Pre-Production Studio"
    )

    html_body = f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; background-color: #07060b; color: #f4f4f5; padding: 32px;">
      <div style="max-width: 520px; margin: 0 auto; background-color: #0d0b14; border: 1px solid #2e2446; border-radius: 16px; padding: 32px;">
        <div style="font-size: 12px; letter-spacing: 2px; text-transform: uppercase; color: #a855f7; font-weight: 700;">
          SCRIPTORIA STUDIO
        </div>
        <h2 style="margin: 12px 0 8px; color: #ffffff; font-size: 20px;">
          Password Reset Verification Code
        </h2>
        <p style="color: #d4d4d8; font-size: 14px; line-height: 1.6;">
          Hello {greeting_name},<br/>
          Use the 6-digit verification code below to reset your Scriptoria password:
        </p>
        <div style="margin: 24px 0; padding: 18px; text-align: center; background-color: #161124; border: 1px solid #7c3aed; border-radius: 12px;">
          <span style="font-size: 32px; font-weight: 700; letter-spacing: 8px; color: #e9d5ff; font-family: monospace;">
            {otp}
          </span>
        </div>
        <p style="color: #a1a1aa; font-size: 13px; line-height: 1.5;">
          This verification code expires in <strong>5 minutes</strong> and can only be used once.
        </p>
        <p style="color: #fbbf24; font-size: 12px; line-height: 1.5; border-top: 1px solid #27272a; padding-top: 16px; margin-top: 20px;">
          <strong>Security Warning:</strong> If you did not request this password reset, ignore this email. Never share your verification code with anyone.
        </p>
      </div>
    </div>
    """

    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()
    with smtplib.SMTP(host, port, timeout=15) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(username, password)
        server.send_message(msg)
