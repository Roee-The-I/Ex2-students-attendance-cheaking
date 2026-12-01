# 4. Statement of Work (SoW)

## 4.1 Project overview
**Project:** Smart Classroom Assistant – QR attendance, live polls, lecture-video feedback and AI homework reviews.
**Client:** The course lecturer (Ariel University, Python & Object-Oriented course).
**Supplier:** The student project team (see the repository contributors).
**Deliverable type:** A small (KISS) web application, deployed on Render, plus its design documents.

Today a lecturer loses class time on paper attendance sheets, has no quick way to ask the class a question,
gets little feedback on how clearly they taught, and cannot give every student detailed written feedback on
graded homework. This project delivers one simple web app that covers those four needs from a phone or laptop.

## 4.2 Objectives
1. Take attendance in under a minute by scanning a rotating QR code, and only accept students who are
   physically near the selected campus building and are on the class list.
2. Let the lecturer run a live one-question poll and see results update in real time.
3. Let the lecturer upload a recorded lecture and receive an AI critique (Gemini) of the explanation quality.
4. Let students get a detailed AI review of their graded homework, compared anonymously with higher-graded work.
5. Keep all data permanently (hosted PostgreSQL) so nothing is lost when the free server restarts.

## 4.3 Scope
**In scope**
- Lecturer pages: rotating QR display + live attendance list, building selection, poll creation/results/ending,
  video summary upload, homework upload (files + grades CSV) and review management.
- Student pages: QR check-in with GPS, poll voting, comments page, homework review page.
- Class list from `data/students.csv` (used to validate attendance, votes and homework logins).
- Deployment to Render with a Neon PostgreSQL database; local run with SQLite.
- Documents for items 4–12 of the assignment (this `docs/` folder) and an automated test suite.

**Out of scope**
- Integration with the university's Moodle / student information system.
- Strong student authentication (students are identified by email only – a known, accepted limitation).
- Native mobile apps; multi-course or multi-lecturer support; grade editing inside the app.

## 4.4 Deliverables
| # | Deliverable | Location |
|---|---|---|
| D1 | SoW (this document) | `docs/04-SoW.md` |
| D2 | Software Requirements Specification | `docs/05-SRS.md` |
| D3 | Use cases / client stories | `docs/06-use-cases.md` |
| D4 | Main software components | `docs/07-components.md` |
| D5 | Class and sequence diagrams | `docs/08-class-and-sequence-diagrams.md` |
| D6 | Testing strategy + automated tests | `docs/09-testing-strategy.md`, `tests/` |
| D7 | Working demo web application | `classroom/` package + `app.py`, deployed on Render |
| D8 | In-class demo script | `docs/11-demo.md` |
| D9 | Conclusion and results | `docs/12-conclusion.md` |

## 4.5 Milestones
| Milestone | Content | Status |
|---|---|---|
| M1 | QR attendance with GPS check and class list | Done |
| M2 | Live polls (create, vote, results, end) | Done |
| M3 | Lecture video critique with Gemini | Done |
| M4 | Homework upload and AI reviews | Done |
| M5 | Permanent storage on PostgreSQL, deployment on Render | Done |
| M6 | Documentation, tests, in-class demo | Documents and tests done; demo in class |

## 4.6 Technology and assumptions
- Python 3, Flask, Jinja2 templates (Hebrew, RTL), vanilla JavaScript.
- `geopy` for distance, `qrcode` for QR images, `google-genai` for Gemini, `psycopg` for PostgreSQL.
- Hosting: Render free web service + Neon free PostgreSQL.
- Students have a smartphone with a camera, GPS and a browser.
- A Gemini API key is available for the AI features.

## 4.7 Acceptance criteria
The client accepts the work when every "Must" requirement in the SRS passes its acceptance test
(see the testing strategy), the app runs on Render, and the in-class demo completes the flows in `docs/11-demo.md`.
