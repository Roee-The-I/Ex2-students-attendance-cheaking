# 12. Conclusion and Results

## 12.1 Summary
We built a small, working classroom web application that replaces paper attendance, adds live polls,
gives the lecturer AI feedback on recorded lectures, and gives every student a detailed AI review of their
graded homework. It runs on Render with a permanent PostgreSQL database and has a Hebrew, phone-friendly interface.

## 12.2 Results against the goals
| Goal (SoW §4.2) | Result |
|---|---|
| Fast, location-checked attendance | Done. Rotating QR (5 s) + 120 s session token + class list + 80 m radius with GPS-accuracy allowance + once per day. |
| Live polls | Done. One active poll, class-list-only voting, one vote per email, live results, end poll, styled status pages. |
| Lecture video critique | Done. Background Gemini job with a structured Hebrew critique. |
| AI homework reviews | Done. Bulk upload with a problem report, anonymized comparison with up to 3 higher grades, model fallback, saved and resumable reviews. |
| Permanent storage | Done. PostgreSQL (Neon) in production, SQLite locally, same code. |
| Documents and tests | Done. Items 4–12 in `docs/`, 30 automated tests passing. |

## 12.3 What went well
- Splitting the app into a blueprint per feature let the team work in parallel branches and merge cleanly.
- Reusing proven libraries (find-and-compose) for QR, geodesy, crypto and the database avoided hard bugs.
- AI-assisted (vibe) coding made UI and glue code fast; tests caught the one crash it introduced.

## 12.4 Limitations
- Students are identified by email only, so someone who knows a classmate's email could vote or read their review.
- Indoor GPS can be inaccurate; the lecturer may need to select extra buildings.
- AI output quality depends on Gemini and is checked manually, not by automated tests.
- Render's free plan sleeps when idle, so the first request after a break is slow.

## 12.5 Future work
- Email one-time-code login (or university SSO) for students.
- Export attendance and poll results to CSV / Moodle.
- Support several courses and lecturers.
- Automated tests against PostgreSQL in CI (GitHub Actions).
