# 7. Main Software Components

## 7.1 Architecture
A classic three-layer Flask application: **presentation** (Jinja2 templates + small JavaScript), **application**
(Flask blueprints per feature + service modules) and **data** (one database: PostgreSQL in production, SQLite locally).
Two external services are used: the student's browser GPS and Google Gemini.

```mermaid
flowchart TB
    subgraph Client[Browser - phone or laptop]
        T[templates/*.html<br/>Hebrew RTL pages + JS]
        MD[static/markdown.js]
    end

    subgraph Server[Flask application]
        ENTRY[app.py / EX2.py<br/>entry points]
        FACT[app_factory.py<br/>create_app]
        subgraph Routes[classroom/routes/ - blueprints]
            P[pages.py<br/>pages + polls]
            A[api.py<br/>QR, buildings, attendance, poll API]
            V[video.py<br/>lecture critique jobs]
            H[homework.py<br/>homework + reviews]
        end
        SEC[security.py<br/>QR & session tokens]
        BLD[buildings.py<br/>selected buildings]
        HF[homework_files.py<br/>file text extraction]
        HR[homework_review.py<br/>Gemini review jobs]
        CFG[config.py<br/>constants, class list, env]
        DB[database.py<br/>connections + schema]
    end

    PG[(PostgreSQL - Neon<br/>or SQLite file)]
    GEM[[Google Gemini API]]
    CSV[/data/students.csv/]

    T -->|HTTP| Routes
    ENTRY --> FACT --> Routes
    P & A --> SEC
    A --> BLD
    H --> HF & HR
    Routes & BLD & HR --> DB --> PG
    V & HR --> GEM
    CFG --> CSV
    Routes -.uses.-> CFG
```

## 7.2 Folder layout
```
app.py, EX2.py          entry points (Render runs `gunicorn app:app`)
classroom/              the Flask application package
├── app_factory.py      create_app()
├── config.py           settings, buildings, class list
├── database.py         connections + schema
├── routes/             one blueprint per feature: pages, api, video, homework
├── services/           logic used by routes: security, buildings, homework_files, homework_review
├── templates/          Hebrew RTL HTML pages
└── static/             markdown.js
data/                   students.csv (class list) and sample_homework/ for demos
docs/                   assignment documents (items 4-12)
tests/                  automated tests
```

## 7.3 Component responsibilities
| Component | File(s) | Responsibility | Main interface |
|---|---|---|---|
| Entry points | `app.py`, `EX2.py` | Build the app for Gunicorn (`app:app`) or run locally (`python EX2.py`). | `app` object |
| App factory | `classroom/app_factory.py` | Configure Flask (upload limit, secret key, cookies), create tables, resume pending reviews, register blueprints. | `create_app()` |
| Configuration | `classroom/config.py` | Buildings and coordinates, radius, secrets, DB URL, Gemini client, model list, class list loading. | `BUILDINGS`, `ALLOWED_EMAILS`, `STUDENT_DIRECTORY`, `load_student_directory()` |
| Data access | `classroom/database.py` | Open per-request connections, wrap PostgreSQL to look like SQLite, create the schema. | `get_db()`, `close_db()`, `init_db()`, `IntegrityError` |
| Security | `classroom/services/security.py` | HMAC-based rotating QR tokens (5 s) and session tokens (120 s). | `generate_token()`, `is_token_valid()`, `generate_session_token()`, `is_session_token_valid()` |
| Buildings | `classroom/services/buildings.py` | Load/save the lecturer's active buildings in the `settings` table. | `get_selected_buildings()`, `save_selected_buildings()` |
| Pages & polls | `classroom/routes/pages.py` | HTML pages, poll creation, voting (class-list check, one vote) and poll summaries. | `/`, `/lecturer`, `/qr`, `/checkin`, `/poll`, `/create-poll`, `/comments`; `poll_summary()`, `split_poll_options()` |
| JSON API | `classroom/routes/api.py` | QR image, building selection, attendance submission with GPS check, attendance list, poll results / end. | `/api/qr-code`, `/api/buildings`, `/api/submit-attendance`, `/api/attendance-list`, `/api/poll-results`, `/api/poll/end` |
| Video critique | `classroom/routes/video.py` | Accept a video, run a Gemini job in a background thread, expose job status. | `/video-summary`, `/api/summarize-video`, `/api/summary-status/<id>` |
| Homework | `classroom/routes/homework.py` | Lecturer login, assignments, bulk upload + CSV parsing, student email login, own reviews. | `/homework`, `/lecturer/homework`, `/api/homework/...` |
| File extraction | `classroom/services/homework_files.py` | Read PDF/DOCX/IPYNB/ZIP/text, find the email in a file name, redact emails. | `extract_homework()`, `email_from_filename()`, `redact_emails()`, `ExtractedHomework` |
| Review engine | `classroom/services/homework_review.py` | Build the anonymized prompt, call Gemini with model fallback, save results, resume after restart. | `start_review()`, `resume_pending_reviews()`, `generate_with_fallback()` |
| UI | `classroom/templates/`, `classroom/static/markdown.js` | Hebrew RTL pages for every feature; safe Markdown rendering of AI output. | HTML forms and `fetch()` calls |

## 7.4 Design decisions (KISS)
- **Blueprint per feature** keeps each file small and lets team members work in parallel.
- **No ORM**: plain SQL through one tiny wrapper, so the same queries run on SQLite and PostgreSQL.
- **Stateless tokens** (HMAC of secret + time) instead of storing QR codes in the database.
- **Background threads** for AI work instead of a task queue – enough for one classroom.
- **Class list as a CSV file** loaded once at startup – the lecturer exports it straight from Moodle.
