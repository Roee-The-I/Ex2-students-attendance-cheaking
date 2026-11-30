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
- `templates/` - navigable HTML templates for each page

Run locally with:

```powershell
python EX2.py
```

For a WSGI server, use `app:app`. Set `GEMINI_API_KEY` to enable recorded-lecture summaries.