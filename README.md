# Student Attendance and Lecture Summary App

**Assignment documents (items 4–12):** SoW, SRS, use cases, components, class & sequence diagrams,
testing strategy, implementation notes, demo script and conclusion are in [`docs/`](docs/README.md).
Run the automated tests with `python -m unittest discover -s tests -v`.

## Project layout

```
app.py                     entry point for Gunicorn / Render (`gunicorn app:app`)
EX2.py                     entry point for local runs (`python EX2.py`)
requirements.txt, render.yaml
classroom/                 the Flask application package
├── app_factory.py         creates and configures the Flask app
├── config.py              buildings, email allowlist, API settings and constants
├── database.py            schema and connections (PostgreSQL via DATABASE_URL, otherwise SQLite)
├── routes/                one blueprint per feature
│   ├── pages.py           HTML pages and poll routes
│   ├── api.py             QR, building, attendance and attendance-list JSON APIs
│   ├── video.py           video upload and Gemini summary background jobs
│   └── homework.py        homework upload (lecturer), email login and AI reviews (students)
├── services/              logic used by the routes
│   ├── security.py        QR and student-session token helpers
│   ├── buildings.py       selected-building persistence
│   ├── homework_files.py  reads PDF, code/text, Word, notebook and zip homework files
│   └── homework_review.py builds the review prompt and runs Gemini in the background
├── templates/             Hebrew RTL HTML pages
└── static/markdown.js     safe Markdown rendering for reviews
data/
├── students.csv           the class list (replace it with your course's export)
└── sample_homework/       sample homework files and grades for demos
docs/                      assignment documents (SoW, SRS, diagrams, testing, demo, conclusion)
tests/                     automated tests
```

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

1. Enter their course email (from `data/students.csv` or an uploaded homework). There is no verification step.
2. See their own graded assignments and ask for a detailed review.
3. Gemini reviews the work and compares it with up to 3 classmates' works that got a **higher** grade.
   Classmates are anonymized (emails redacted, the model is told never to identify or quote them).
   The review is saved, so later visits show it instantly. The lecturer can regenerate it.

The student pages only show the logged-in email's homework and reviews; other students' work is only ever sent to Gemini.
Because login is by email alone, anyone who knows a classmate's email can open that classmate's review.

### Environment variables

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Required for reviews (same key as lecture summaries). |
| `HOMEWORK_REVIEW_MODELS` | Optional comma-separated models tried in order when one is overloaded. Default `gemini-3.6-flash,gemini-3.7-flash,gemini-3.5-flash,gemini-3.5-flash-lite`. |
| `LECTURER_PASSWORD` | Required; the homework management page refuses all logins without it. |
| `FLASK_SECRET_KEY` | Long random string that signs login cookies. Without it, logins reset on every restart and break with multiple Gunicorn workers. |
| `DATABASE_URL` | PostgreSQL connection URL (e.g. from Neon). **Required on Render** so data is never lost; see below. |
| `ATTENDANCE_DB_PATH` | Local SQLite file path, used only when `DATABASE_URL` is not set (default `attendance.db`). |

## Permanent storage

Attendance, polls, building settings, homework files, grades, lecturer comments and AI reviews are all
stored in one database and loaded from it on every request, so reopening the app always shows them.
Pending reviews are restarted automatically when the server starts. Nothing is ever deleted
automatically; only the lecturer's "delete assignment" button (after a confirmation) removes homework.

- **Locally** (no `DATABASE_URL`): a SQLite file, `attendance.db`.
- **On Render**: Render's free plan erases the server's disk whenever the app sleeps (after ~15 minutes
  without visitors), restarts or redeploys, which used to wipe the SQLite file. Keep the data in a free
  hosted PostgreSQL database instead:
  1. Create a free project at [neon.tech](https://neon.tech) and copy its connection string
     (`postgresql://...?sslmode=require`).
  2. In Render, open the service → **Environment** → add `DATABASE_URL` with that string → save
     (Render redeploys).
  3. The app creates its tables on startup; the logs no longer show the `DATABASE_URL is not set` warning.

  Don't use Render's own free PostgreSQL: it expires after 30 days.
