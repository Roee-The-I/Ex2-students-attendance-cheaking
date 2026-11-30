"""Email delivery for student login codes.

Brevo's HTTPS API is preferred because Render's free tier blocks outgoing SMTP.
SMTP (e.g. Gmail with an App Password) works when running locally or on a paid
instance. Without either, the code is printed to the server log so the login
flow can still be tested.
"""

import smtplib
import ssl
from email.message import EmailMessage

import requests

from config import (
    BREVO_API_KEY,
    LOGIN_CODE_TTL_SECONDS,
    MAIL_FROM_ADDRESS,
    MAIL_FROM_NAME,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USER,
)

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def send_login_code(email, code):
    """Send the code and return which channel was used: 'brevo', 'smtp' or 'log'."""
    minutes = LOGIN_CODE_TTL_SECONDS // 60
    subject = "קוד כניסה למשוב על עבודות בית"
    text = (
        f"קוד הכניסה שלך: {code}\n\n"
        f"הקוד תקף ל-{minutes} דקות. אם לא ביקשת קוד, אפשר להתעלם מהודעה זו."
    )

    if BREVO_API_KEY:
        _send_with_brevo(email, subject, text)
        return "brevo"
    if SMTP_USER and SMTP_PASSWORD:
        _send_with_smtp(email, subject, text)
        return "smtp"

    print(f"[homework login] No email service configured. Code for {email}: {code}")
    return "log"


def _send_with_brevo(email, subject, text):
    if not MAIL_FROM_ADDRESS:
        raise RuntimeError("MAIL_FROM_ADDRESS must be set when using Brevo.")
    response = requests.post(
        BREVO_URL,
        headers={"api-key": BREVO_API_KEY, "accept": "application/json"},
        json={
            "sender": {"name": MAIL_FROM_NAME, "email": MAIL_FROM_ADDRESS},
            "to": [{"email": email}],
            "subject": subject,
            "textContent": text,
        },
        timeout=15,
    )
    if response.status_code >= 300:
        raise RuntimeError(f"Brevo returned {response.status_code}: {response.text[:300]}")


def _send_with_smtp(email, subject, text):
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{MAIL_FROM_NAME} <{MAIL_FROM_ADDRESS or SMTP_USER}>"
    message["To"] = email
    message.set_content(text)

    context = ssl.create_default_context()
    if SMTP_PORT == 465:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=15) as server:
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(message)
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.starttls(context=context)
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(message)
