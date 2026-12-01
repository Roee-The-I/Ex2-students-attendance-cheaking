# 10. Implementation – Demo (KISS) Web Application

## 10.1 What was built
A working Flask web application – the code in this repository – deployed on Render with a Neon PostgreSQL
database. It implements every Must requirement in the SRS: QR + GPS attendance, live polls, lecture video
critique and AI homework reviews. Run locally:

```powershell
pip install -r requirements.txt
```
```powershell
python EX2.py
```
Then open `http://localhost:5000/` (student home) and `http://localhost:5000/lecturer` (lecturer home).

## 10.2 Vibe coding vs. find-and-compose
The assignment asks to compare two ways of building the demo. We used both, each where it fits best:

| Approach | Where we used it | Why |
|---|---|---|
| **Find and compose** (reuse existing, proven libraries and patterns) | Flask + blueprints, Jinja2 templates, `qrcode` for QR images, `geopy.geodesic` for distances, HMAC from Python's `hmac`/`hashlib` for tokens, `psycopg` for PostgreSQL, Google's `google-genai` SDK, the class list exported from Moodle as CSV | These are hard to get right from scratch (geodesy, crypto, DB drivers). Reusing them is safer and shorter. |
| **Vibe coding** (describing the feature to an AI coding assistant and iterating on its code) | Page layouts and Hebrew RTL styling, poll pages and results panel, homework upload report, file-text extraction, Gemini prompts, PostgreSQL wrapper, this documentation and the test suite | Fast for glue code and UI; we reviewed every change, ran it, and kept it small. |

**Lessons learned**
- Vibe coding is fastest for UI and glue code, but the generated code must be read and tested – the test
  suite written for item 9 caught a crash in token validation.
- Find-and-compose gives reliability for anything security- or math-related.
- Keeping each feature in its own small module made AI-generated changes easy to review.

## 10.3 KISS choices
- One Flask app, one database, no ORM, no task queue, no front-end framework.
- Stateless HMAC tokens instead of stored QR codes.
- Class list in a CSV file, loaded once.
- Background threads for AI jobs.
- Same SQL for SQLite (local) and PostgreSQL (production).

## 10.4 Repository map
See the module list in the main `README.md` and the component table in `07-components.md`.
