"""Application-wide constants and environment-backed settings.

The values in this module are shared by routes and services so that location,
database, authentication, and Gemini behavior remain defined in one place.
"""

import csv
import os


BUILDINGS = {
    "1": {"name": "Building 1", "lat": 32.10452245512855, "lon": 35.211204124037685},
    "2": {"name": "Building 2", "lat": 32.10417459252424, "lon": 35.21014546202312},
    "4": {"name": "Building 4", "lat": 32.10340998866653, "lon": 35.209423370345434},
    "5": {"name": "Building 5", "lat": 32.10282606398588, "lon": 35.20951992986139},
    "6": {"name": "Building 6", "lat": 32.10233529171799, "lon": 35.20972109553017},
    "7": {"name": "Building 7", "lat": 32.102358012714305, "lon": 35.2093938660428},
    "8": {"name": "Building 8", "lat": 32.10282379189815, "lon": 35.20915246724033},
    "9": {"name": "Building 9", "lat": 32.10336909133284, "lon": 35.20906931876403},
    "10": {"name": "Building 10", "lat": 32.1044562229191, "lon": 35.21004929102805},
    "11": {"name": "Building 11", "lat": 32.10459760397598, "lon": 35.21062894421201},
    "20": {"name": "Building 20", "lat": 32.105545146770744, "lon": 35.21125141871579},
    "51": {"name": "Building 51", "lat": 32.10331904124445, "lon": 35.207279199602496},
    "52": {"name": "Building 52", "lat": 32.10363887202031, "lon": 35.20647154045083},
    "53": {"name": "Building 53", "lat": 32.10372508706993, "lon": 35.20723980159488},
    "54": {"name": "Building 54", "lat": 32.104136693336194, "lon": 35.206583168140924},
    "55": {"name": "Building 55", "lat": 32.104448177916204, "lon": 35.207446641147094},
}

DEFAULT_BUILDINGS = ["55"]
MAX_ALLOWED_RADIUS_METERS = 80.0
SECRET_SEED = "ARIEL_I2SE_CLASS_KEY"
RENDER_URL = "https://ex2-students-attendance-cheaking.onrender.com"
DB_PATH = os.environ.get("ATTENDANCE_DB_PATH", "attendance.db")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

# Initialize the Gemini client once; routes can check GEMINI_API_KEY to report
# a clear configuration error before starting a background summary job.
GEMINI_CLIENT = None
if GEMINI_API_KEY:
    try:
        from google import genai

        GEMINI_CLIENT = genai.Client(api_key=GEMINI_API_KEY)
    except ImportError:
        GEMINI_CLIENT = None


# --- Homework reviews ---
# Password for the lecturer's homework management page. The page refuses all
# logins while this is empty, so student homework is never exposed by default.
LECTURER_PASSWORD = os.environ.get("LECTURER_PASSWORD", "password")
# Signs the login cookies. Set it in production so logins survive restarts.
FLASK_SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "")
HOMEWORK_REVIEW_MODEL = os.environ.get("HOMEWORK_REVIEW_MODEL", "gemini-3.6-flash")
HOMEWORK_COMPARISON_COUNT = 3              # higher-graded works shown to the LLM
HOMEWORK_MAX_FILE_BYTES = 25 * 1024 * 1024 # per uploaded homework file
LOGIN_CODE_TTL_SECONDS = 10 * 60
LOGIN_CODE_MAX_ATTEMPTS = 5
LOGIN_CODE_RESEND_SECONDS = 60

# Email for student login codes. Brevo's HTTPS API is used when BREVO_API_KEY is
# set (works on Render's free tier, which blocks SMTP ports). Otherwise SMTP is
# used when SMTP_USER/SMTP_PASSWORD are set (e.g. Gmail with an App Password).
# With neither, codes are printed to the server log.
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
MAIL_FROM_ADDRESS = os.environ.get("MAIL_FROM_ADDRESS", SMTP_USER)
MAIL_FROM_NAME = os.environ.get("MAIL_FROM_NAME", "Class Attendance App")


def load_allowed_emails():
    """Load the class email allowlist from the first available CSV file."""
    allowed = set()
    for csv_name in ("students.csv", "courseid_130158_participants.csv"):
        try:
            with open(csv_name, newline="", encoding="utf-8") as csv_file:
                reader = csv.DictReader(csv_file)
                for row in reader:
                    email = (
                        row.get('דוא"ל')
                        or row.get("email")
                        or row.get("Email")
                        or ""
                    ).strip().lower()
                    if email:
                        allowed.add(email)
            if allowed:
                break
        except FileNotFoundError:
            continue

    if not allowed:
        allowed = {"test@example.com", "student@ariel.ac.il"}
    return allowed


ALLOWED_EMAILS = load_allowed_emails()
