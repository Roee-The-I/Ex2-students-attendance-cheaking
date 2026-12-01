"""Automated tests for the Smart Classroom Assistant.

Run from the repository root with:
    python -m unittest discover -s tests -v

The tests use a temporary SQLite database, so they never touch real data,
and they never call Gemini.
"""

import os
import sqlite3
import sys
import tempfile
import time
import unittest

# Use a throwaway SQLite database before any app module is imported.
_TMP_DIR = tempfile.mkdtemp()
os.environ["ATTENDANCE_DB_PATH"] = os.path.join(_TMP_DIR, "test.db")
os.environ.pop("DATABASE_URL", None)
os.environ.pop("GEMINI_API_KEY", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from classroom.services import security  # noqa: E402
from classroom.app_factory import create_app  # noqa: E402
from classroom.services.buildings import get_selected_buildings, save_selected_buildings  # noqa: E402
from classroom.config import (  # noqa: E402
    ALLOWED_EMAILS,
    BUILDINGS,
    DATA_DIR,
    DB_PATH,
    DEFAULT_BUILDINGS,
    MAX_ALLOWED_RADIUS_METERS,
    STUDENT_DIRECTORY,
)
from classroom.services.homework_files import email_from_filename, extract_homework, redact_emails  # noqa: E402
from classroom.routes.pages import poll_summary, split_poll_options  # noqa: E402

APP = create_app()
APP.config["TESTING"] = True
STUDENT = sorted(ALLOWED_EMAILS)[0]
OTHER_STUDENT = sorted(ALLOWED_EMAILS)[1]
STRANGER = "not.in.class@example.com"


def clear_tables():
    conn = sqlite3.connect(DB_PATH)
    for table in ("attendance", "settings", "polls", "poll_votes"):
        conn.execute(f"DELETE FROM {table}")
    conn.commit()
    conn.close()


def count_rows(table):
    conn = sqlite3.connect(DB_PATH)
    count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    conn.close()
    return count


class AppTestCase(unittest.TestCase):
    def setUp(self):
        clear_tables()
        self.client = APP.test_client()


# ---------------------------------------------------------------- config
class ConfigTests(unittest.TestCase):
    def test_class_list_loaded_and_lowercase(self):
        self.assertGreater(len(ALLOWED_EMAILS), 1)
        for email in ALLOWED_EMAILS:
            self.assertEqual(email, email.strip().lower())
            self.assertIn("@", email)

    def test_real_class_list_from_data_folder(self):
        # If data/students.csv were not found, config falls back to two fake emails.
        self.assertTrue(os.path.exists(os.path.join(DATA_DIR, "students.csv")))
        self.assertNotIn("test@example.com", ALLOWED_EMAILS)
        self.assertGreater(len(ALLOWED_EMAILS), 10)

    def test_directory_has_names(self):
        self.assertEqual(set(STUDENT_DIRECTORY), ALLOWED_EMAILS)

    def test_default_buildings_exist(self):
        for building_id in DEFAULT_BUILDINGS:
            self.assertIn(building_id, BUILDINGS)


# -------------------------------------------------------------- security
class SecurityTests(unittest.TestCase):
    def test_current_and_previous_qr_token_valid(self):
        window = int(time.time() // 5)
        self.assertTrue(security.is_token_valid(security.generate_token(window)))
        self.assertTrue(security.is_token_valid(security.generate_token(window - 1)))

    def test_old_qr_token_invalid(self):
        window = int(time.time() // 5)
        self.assertFalse(security.is_token_valid(security.generate_token(window - 5)))
        self.assertFalse(security.is_token_valid("garbage"))

    def test_session_token_valid_then_expired(self):
        token = security.generate_session_token()
        self.assertTrue(security.is_session_token_valid(token))
        self.assertFalse(security.is_session_token_valid(token, max_age_seconds=-1))

    def test_session_token_tampered_or_malformed(self):
        timestamp, signature = security.generate_session_token().split("_")
        self.assertFalse(security.is_session_token_valid(f"{timestamp}_{'0' * 16}"))
        self.assertFalse(security.is_session_token_valid("no-underscore"))
        self.assertFalse(security.is_session_token_valid(None))


# --------------------------------------------------------- poll helpers
class PollHelperTests(AppTestCase):
    def test_split_poll_options_trims_and_dedupes(self):
        self.assertEqual(split_poll_options(" A, B ,,A, C "), ["A", "B", "C"])
        self.assertEqual(split_poll_options(""), [])
        self.assertEqual(split_poll_options(None), [])

    def test_poll_summary_counts_and_percentages(self):
        self.client.post("/create-poll", data={"question": "Q?", "options": "A,B,C"})
        self.client.post("/poll", data={"email": STUDENT, "choice": "A"})
        self.client.post("/poll", data={"email": OTHER_STUDENT, "choice": "B"})
        with APP.app_context():
            from classroom.database import get_db
            summary = poll_summary(get_db())
        self.assertEqual(summary["total_votes"], 2)
        votes = {o["label"]: (o["votes"], o["percent"]) for o in summary["options"]}
        self.assertEqual(votes, {"A": (1, 50.0), "B": (1, 50.0), "C": (0, 0)})


# ------------------------------------------------------------ poll pages
class PollRouteTests(AppTestCase):
    def create_poll(self):
        return self.client.post(
            "/create-poll", data={"question": "Q?", "options": "A,B"}, follow_redirects=True
        )

    def test_no_active_poll_shows_styled_page(self):
        response = self.client.get("/poll")
        self.assertEqual(response.status_code, 200)
        self.assertIn("רגע של הפסקה", response.get_data(as_text=True))

    def test_create_poll_shows_confirmation(self):
        response = self.create_poll()
        self.assertIn("הסקר נוצר ופורסם", response.get_data(as_text=True))

    def test_new_poll_closes_old_one(self):
        self.create_poll()
        self.create_poll()
        conn = sqlite3.connect(DB_PATH)
        active = conn.execute("SELECT COUNT(*) FROM polls WHERE is_active = 1").fetchone()[0]
        conn.close()
        self.assertEqual(active, 1)

    def test_listed_student_votes_once(self):
        self.create_poll()
        first = self.client.post("/poll", data={"email": f"  {STUDENT.upper()} ", "choice": "A"})
        self.assertEqual(first.status_code, 200)
        self.assertIn("ההצבעה נרשמה", first.get_data(as_text=True))
        again = self.client.post("/poll", data={"email": STUDENT, "choice": "B"})
        self.assertEqual(again.status_code, 409)
        self.assertIn("כבר הצבעת", again.get_data(as_text=True))
        self.assertEqual(count_rows("poll_votes"), 1)

    def test_unlisted_email_rejected_and_not_stored(self):
        self.create_poll()
        response = self.client.post("/poll", data={"email": STRANGER, "choice": "A"})
        self.assertEqual(response.status_code, 403)
        self.assertIn("לא נמצא ברשימת הכיתה", response.get_data(as_text=True))
        self.assertEqual(count_rows("poll_votes"), 0)

    def test_end_poll(self):
        self.create_poll()
        response = self.client.post("/api/poll/end").get_json()
        self.assertTrue(response["ended"])
        self.assertIn("רגע של הפסקה", self.client.get("/poll").get_data(as_text=True))


# ------------------------------------------------------------ buildings
class BuildingTests(AppTestCase):
    def test_default_when_nothing_saved(self):
        with APP.app_context():
            self.assertEqual(get_selected_buildings(), DEFAULT_BUILDINGS)

    def test_save_filters_invalid_and_keeps_order(self):
        with APP.app_context():
            saved = save_selected_buildings(["55", "999", "1", "1"])
            self.assertEqual(saved, ["1", "55"])
            self.assertEqual(get_selected_buildings(), ["1", "55"])


# ----------------------------------------------------------- attendance
class AttendanceTests(AppTestCase):
    def submit(self, email=STUDENT, lat=None, lon=None, token=None, accuracy=0):
        building = BUILDINGS[DEFAULT_BUILDINGS[0]]
        return self.client.post("/api/submit-attendance", json={
            "email": email,
            "token": token or security.generate_session_token(),
            "latitude": building["lat"] if lat is None else lat,
            "longitude": building["lon"] if lon is None else lon,
            "accuracy": accuracy,
        })

    def test_checkin_page_requires_fresh_qr(self):
        self.assertEqual(self.client.get("/checkin?token=bad").status_code, 403)
        good = security.generate_token()
        self.assertEqual(self.client.get(f"/checkin?token={good}").status_code, 200)

    def test_valid_attendance_recorded_once_per_day(self):
        self.assertEqual(self.submit().status_code, 200)
        duplicate = self.submit()
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(count_rows("attendance"), 1)
        listing = self.client.get("/api/attendance-list").get_json()
        self.assertEqual(listing[0]["email"], STUDENT)

    def test_unknown_email_rejected(self):
        self.assertEqual(self.submit(email=STRANGER).status_code, 403)
        self.assertEqual(count_rows("attendance"), 0)

    def test_too_far_rejected(self):
        # About 1 km north of the building.
        building = BUILDINGS[DEFAULT_BUILDINGS[0]]
        response = self.submit(lat=building["lat"] + 0.01)
        self.assertEqual(response.status_code, 403)
        self.assertIn("Too far", response.get_json()["message"])

    def test_gps_accuracy_is_taken_into_account(self):
        # ~110 m away: too far with perfect GPS, accepted with ±100 m accuracy.
        building = BUILDINGS[DEFAULT_BUILDINGS[0]]
        lat = building["lat"] + 0.001
        self.assertGreater(110, MAX_ALLOWED_RADIUS_METERS)
        self.assertEqual(self.submit(lat=lat).status_code, 403)
        self.assertEqual(self.submit(lat=lat, accuracy=100).status_code, 200)

    def test_expired_session_token_rejected(self):
        old = f"{int(time.time()) - 1000}_x"
        self.assertEqual(self.submit(token=old).status_code, 400)


# ------------------------------------------------------ homework files
class HomeworkFileTests(unittest.TestCase):
    def test_email_from_filename(self):
        known = {"dana@x.com", "omer@x.com"}
        self.assertEqual(email_from_filename("dana@x.com_hw1.zip", known), "dana@x.com")
        self.assertEqual(email_from_filename("Omer@X.com.pdf", known), "omer@x.com")
        self.assertIsNone(email_from_filename("no_email_here.py", known))

    def test_redact_emails(self):
        self.assertEqual(redact_emails("by dana@x.com"), "by [email]")

    def test_extract_text_file(self):
        extracted = extract_homework("dana@x.com.py", b"print('hello')\n")
        self.assertFalse(extracted.is_empty)
        self.assertIn("print('hello')", extracted.texts[0][1])


# ------------------------------------------------------------- pages
class PageSmokeTests(AppTestCase):
    def test_main_pages_load(self):
        for path in ("/", "/lecturer", "/qr", "/comments", "/create-poll",
                     "/video-summary", "/homework", "/lecturer/homework"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_video_summary_without_api_key(self):
        response = self.client.post("/api/summarize-video")
        self.assertEqual(response.status_code, 500)

    def test_homework_student_login(self):
        bad = self.client.post("/api/homework/login", json={"email": STRANGER})
        self.assertEqual(bad.status_code, 403)
        self.assertEqual(self.client.get("/api/homework/me").status_code, 401)
        good = self.client.post("/api/homework/login", json={"email": STUDENT})
        self.assertEqual(good.status_code, 200)
        self.assertEqual(self.client.get("/api/homework/me").get_json()["email"], STUDENT)

    def test_lecturer_api_requires_login(self):
        self.assertEqual(self.client.get("/api/homework/lecturer/assignments").status_code, 401)


if __name__ == "__main__":
    unittest.main()
