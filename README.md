# Student Attendance and Lecture Summary App

This Flask application is organized into focused modules:

- `app.py` - primary WSGI entry point for Gunicorn or hosting platforms
- `EX2.py` - backward-compatible entry point for direct `python EX2.py` usage
- `app_factory.py` - creates and configures the Flask application
- `config.py` - buildings, email allowlist, API settings, and constants
- `database.py` - SQLite schema setup and request-local connections
- `security.py` - QR and student-session token helpers
- `buildings.py` - selected-building persistence
- `routes/pages.py` - HTML pages and poll routes
- `routes/api.py` - QR, building, attendance, and attendance-list JSON APIs
- `routes/video.py` - video upload and Gemini summary background jobs
- `routes/homework.py` - homework upload (lecturer), email-code login and AI reviews (students)
- `homework_files.py` - reads PDF, code/text, Word, notebook and zip homework files
- `homework_review.py` - builds the review prompt and runs Gemini in the background
- `mailer.py` - sends student login codes (Brevo API, SMTP, or server log)
- `static/markdown.js` - safe Markdown rendering for reviews
- `templates/` - navigable HTML templates for each page

Run locally with:

```powershell
python EX2.py
```

For a WSGI server, use `app:app`. Set `GEMINI_API_KEY` to enable recorded-lecture summaries.

## Homework reviews (AI feedback)

**Lecturer** (`/lecturer/homework`, linked from `/lecturer`):

1. Log in with `LECTURER_PASSWORD`.
2. Create an assignment (title, max grade, optional instructions; instructions make reviews more accurate).
3. Upload all graded homework files at once, plus a grades CSV:
   - Each file name must contain the student's email, e.g. `dana@gmail.com.pdf` or `dana@gmail.com_hw3.zip`. One file per student.
   - Supported: PDF, code/text files, Word `.docx`, Jupyter `.ipynb`, and `.zip` projects.
   - CSV columns: `email`, `grade`, `comment` (comment optional; Hebrew headers `דוא"ל`, `ציון`, `הערה` also work).
   - The upload report lists files that didn't match a student, students without a file, unreadable files, etc.
   - Uploading again replaces that student's file/grade and clears their old review. Uploading only a CSV updates grades.

**Student** (`/homework`, linked from `/`):

1. Enter their email and receive a 6-digit login code (valid 10 minutes, 5 attempts).
2. See their own graded assignments and ask for a detailed review.
3. Gemini reviews the work and compares it with up to 3 classmates' works that got a **higher** grade.
   Classmates are anonymized (emails redacted, the model is told never to identify or quote them).
   The review is saved, so later visits show it instantly. The lecturer can regenerate it.

Students can only see their own homework and reviews. Other students' work is only ever sent to Gemini.

### Environment variables

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Required for reviews (same key as lecture summaries). |
| `HOMEWORK_REVIEW_MODEL` | Optional, default `gemini-3.6-flash`. |
| `LECTURER_PASSWORD` | Required; the homework management page refuses all logins without it. |
| `FLASK_SECRET_KEY` | Long random string that signs login cookies. Without it, logins reset on every restart and break with multiple Gunicorn workers. |
| `BREVO_API_KEY`, `MAIL_FROM_ADDRESS` | Send login codes through [Brevo](https://www.brevo.com/) (free, 300/day). Use this on Render's free tier, which blocks SMTP. `MAIL_FROM_ADDRESS` must be a sender verified in Brevo. |
| `SMTP_USER`, `SMTP_PASSWORD` (`SMTP_HOST`, `SMTP_PORT`) | Alternative for local runs: e.g. Gmail with an [App Password](https://myaccount.google.com/apppasswords). Defaults to `smtp.gmail.com:587`. |
| `MAIL_FROM_NAME` | Optional sender name. |

With no email service configured, login codes are printed to the server log (handy for local testing).

**Storage note:** homework files and reviews are stored in the SQLite database. On Render's free tier the
disk is wiped whenever the service restarts or wakes up from sleep, so upload homework shortly before using it.
