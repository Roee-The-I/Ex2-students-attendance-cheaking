# 9. Testing Strategy

## 9.1 Goals
- Prove every **Must** requirement in the SRS (`05-SRS.md`) works.
- Cover each main component / class from `07-components.md` and `08-class-and-sequence-diagrams.md`.
- Keep tests fast, repeatable and free: no real database, no Gemini calls, no network.

## 9.2 Test levels
| Level | What | How | Where |
|---|---|---|---|
| Unit | Pure functions and classes: tokens, poll option parsing, file-name matching, text extraction, building validation, class-list loading | `unittest`, direct calls | `tests/test_app.py` |
| Integration | Routes + database together: polls, attendance, check-in, homework login | Flask `test_client()` on a **temporary SQLite file** (`ATTENDANCE_DB_PATH`), tables cleared before each test | `tests/test_app.py` |
| System / manual | Full flows on real phones: QR scan, GPS, Hebrew RTL layout, live results, Gemini output | Checklist in §9.5, run on the Render deployment before the demo | `docs/11-demo.md` |
| Acceptance | Client (lecturer) runs the in-class demo | Demo script | `docs/11-demo.md` |

AI features (video critique, homework review) are tested up to the Gemini boundary: input validation,
login rules, "no API key" handling and job status. The quality of Gemini's text is checked manually,
because it is non-deterministic.

## 9.3 Coverage per component (class)
| Component (from §7) | Test class in `tests/test_app.py` | What is checked |
|---|---|---|
| `config` | `ConfigTests` | Real class list loaded from `data/students.csv`, emails lowercased, directory matches allowlist, default buildings exist |
| `security` | `SecurityTests` | Current + previous QR window valid, older window and garbage invalid, session token expiry, tampered / missing / malformed session tokens rejected |
| `buildings` | `BuildingTests` | Default selection, invalid IDs dropped, duplicates removed, order kept, persisted |
| `classroom/routes/pages.py` – poll helpers | `PollHelperTests` | `split_poll_options` trims/dedupes; `poll_summary` totals, zero-vote options, percentages |
| `classroom/routes/pages.py` – poll pages | `PollRouteTests` | No-poll page, poll created, new poll closes old one, listed email votes once (case/space-insensitive), unlisted email rejected and not stored, ending a poll |
| `classroom/routes/api.py` – attendance | `AttendanceTests` | QR check-in page needs fresh token, valid check-in, once per day, unknown email, too far, GPS accuracy allowance, expired session token |
| `homework_files` (`ExtractedHomework`) | `HomeworkFileTests` | Email from file name (incl. case and odd separators), email redaction, text extraction |
| `classroom/routes/homework.py` | `PageSmokeTests` | Student login only for class emails, `/me` needs login, lecturer API needs login |
| `classroom/routes/video.py` | `PageSmokeTests` | Clear error when `GEMINI_API_KEY` is missing |
| `classroom/templates/` | `PageSmokeTests` | Every main page renders (HTTP 200) |
| `database` (`_PostgresConnection`) | Manual on Render | Same SQL runs on PostgreSQL; data survives a redeploy |
| `homework_review` | Manual | Review generated, saved, resumed after restart, model fallback |

## 9.4 Running the tests
```powershell
python -m unittest discover -s tests -v
```
Current result: **31 tests, all passing**. The suite also works with `pytest` if it is installed.

Writing these tests found one real bug: a check-in request with no session token crashed the server
(HTTP 500) instead of returning "session expired". `classroom/services/security.py` (`is_session_token_valid`) now returns `False` for it.

## 9.5 Manual system-test checklist (before each demo)
- [ ] `/qr` on the projector changes every 5 s; scanning a 15-second-old photo of it shows "Session expired".
- [ ] Check-in from inside the selected building succeeds; from far away is refused with the distance.
- [ ] Same student checking in twice the same day is refused.
- [ ] Poll: create, vote from two phones, results update live, end poll → students see "no active poll".
- [ ] Poll with an email not in `data/students.csv` → styled "not in class list" page.
- [ ] Pages look right on a phone (RTL Hebrew, no horizontal scroll).
- [ ] Video upload returns a Hebrew critique.
- [ ] Homework: upload sample files from `data/sample_homework/` + `grades.csv`, upload report is correct, student sees only their work and gets a review.
- [ ] Redeploy on Render → attendance, polls and reviews are still there.

## 9.6 Entry / exit criteria
- **Entry:** code merged to `main`, app starts locally.
- **Exit:** all automated tests pass, manual checklist complete, no open bug on a Must requirement.
