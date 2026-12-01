"""QR and session-token generation and validation."""

import hashlib
import hmac
import time

from classroom.config import SECRET_SEED


def generate_token(time_window=None):
    """Generate the short-lived QR token for the current five-second window."""
    if time_window is None:
        time_window = int(time.time() // 5)
    message = f"{SECRET_SEED}_{time_window}".encode()
    return hmac.new(SECRET_SEED.encode(), message, hashlib.sha256).hexdigest()[:12]


def is_token_valid(token):
    """Accept the current QR window and one immediately previous window."""
    current_window = int(time.time() // 5)
    return any(token == generate_token(current_window - offset) for offset in range(2))


def generate_session_token():
    """Generate a longer-lived signed session token after QR validation."""
    timestamp = int(time.time())
    message = f"{SECRET_SEED}_session_{timestamp}".encode()
    signature = hmac.new(SECRET_SEED.encode(), message, hashlib.sha256).hexdigest()[:16]
    return f"{timestamp}_{signature}"


def is_session_token_valid(session_token, max_age_seconds=120):
    """Verify that a session token is valid and not older than the allowed age."""
    try:
        parts = session_token.split("_", 1)
        if len(parts) != 2:
            return False
        timestamp = int(parts[0])
        signature = parts[1]
        if time.time() - timestamp > max_age_seconds:
            return False
        message = f"{SECRET_SEED}_session_{timestamp}".encode()
        expected = hmac.new(SECRET_SEED.encode(), message, hashlib.sha256).hexdigest()[:16]
        return hmac.compare_digest(signature, expected)
    except (ValueError, TypeError, AttributeError):
        # AttributeError: the token is missing (None) or not a string.
        return False
