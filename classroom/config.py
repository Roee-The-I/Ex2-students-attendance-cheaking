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
# Repository root (one level above this package) and the folder with the class list.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
DB_PATH = os.environ.get(
    "ATTENDANCE_DB_PATH",
    os.path.join(PROJECT_ROOT, "attendance.db"),
)
# PostgreSQL connection URL (e.g. from Neon). When set, it replaces the SQLite file
# so data survives server restarts and redeploys.
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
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
# Models tried in order; the next one is used when a model is overloaded, rate
# limited, unavailable or too slow. Override with a comma-separated
# HOMEWORK_REVIEW_MODELS, or put one preferred model first with HOMEWORK_REVIEW_MODEL.
HOMEWORK_REVIEW_MODELS = [
    model.strip()
    for model in os.environ.get(
        "HOMEWORK_REVIEW_MODELS",
        "gemini-3.6-flash,gemini-3.7-flash,gemini-3.5-flash,gemini-3.5-flash-lite",
    ).split(",")
    if model.strip()
]
if os.environ.get("HOMEWORK_REVIEW_MODEL"):
    HOMEWORK_REVIEW_MODELS.insert(0, os.environ["HOMEWORK_REVIEW_MODEL"].strip())
HOMEWORK_REVIEW_TIMEOUT_SECONDS = 120     # per model attempt
HOMEWORK_COMPARISON_COUNT = 3              # higher-graded works shown to the LLM
HOMEWORK_MAX_FILE_BYTES = 25 * 1024 * 1024 # per uploaded homework file


def load_student_directory():
    """Load student names and emails from the first available class CSV in data/."""
    students = {}
    for csv_name in ("students.csv", "courseid_130158_participants.csv"):
        try:
            csv_path = os.path.join(DATA_DIR, csv_name)
            with open(csv_path, newline="", encoding="utf-8-sig") as csv_file:
                reader = csv.DictReader(csv_file)
                for row in reader:
                    email = (
                        row.get('דוא"ל')
                        or row.get("email")
                        or row.get("Email")
                        or ""
                    ).strip().lower()
                    if email:
                        first_name = (
                            row.get("שם פרטי")
                            or row.get("first_name")
                            or row.get("First Name")
                            or ""
                        ).strip()
                        last_name = (
                            row.get("שם משפחה")
                            or row.get("last_name")
                            or row.get("Last Name")
                            or ""
                        ).strip()
                        full_name = " ".join(
                            part for part in (first_name, last_name) if part
                        )
                        students[email] = full_name or email
            if students:
                break
        except FileNotFoundError:
            continue

    if not students:
        return {
            "test@example.com": "Test Student",
            "student@ariel.ac.il": "Student",
        }
    return students


STUDENT_DIRECTORY = load_student_directory()
ALLOWED_EMAILS = set(STUDENT_DIRECTORY)
