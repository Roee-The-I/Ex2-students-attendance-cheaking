# 5. Software Requirements Specification (SRS)

## 5.1 Introduction
**Purpose.** This document specifies what the Smart Classroom Assistant must do, for the team and the lecturer (client).
**Product scope.** A Flask web application with a Hebrew right-to-left interface for attendance, polls,
lecture-video feedback and AI homework reviews (see the SoW, `04-SoW.md`).

**Definitions**
| Term | Meaning |
|---|---|
| Class list | `data/students.csv` – first name, last name, email of every enrolled student |
| QR token | 12-character HMAC of a secret and the current 5-second time window |
| Session token | Signed timestamp given to a student after a valid QR scan; valid for 120 s |
| Selected buildings | Campus buildings the lecturer marked as today's location |
| Review | Gemini-generated Markdown feedback on one student's graded homework |

## 5.2 Users
| User | Description |
|---|---|
| Lecturer | Runs the class from a laptop/projector; manages QR, polls, videos and homework. |
| Student | Uses a phone to check in, vote, leave comments and read homework reviews. |
| System admin | Deploys to Render and sets environment variables (in practice, the team). |

## 5.3 Functional requirements
Priority: **M** = Must, **S** = Should, **C** = Could.

### Attendance
| ID | Requirement | P |
|---|---|---|
| FR-1 | The lecturer QR page shows a QR code that changes every 5 seconds and links to `/checkin?token=…`. | M |
| FR-2 | `/checkin` accepts the current or the previous QR token only; otherwise it shows "Session expired". | M |
| FR-3 | A valid scan issues a session token valid for 120 seconds for submitting attendance. | M |
| FR-4 | Attendance is accepted only for emails in the class list (case-insensitive). | M |
| FR-5 | Attendance is accepted only if the student is within `MAX_ALLOWED_RADIUS_METERS` (80 m) of a selected building, allowing for half the GPS accuracy. | M |
| FR-6 | A student can be recorded at most once per day. | M |
| FR-7 | The lecturer can choose which buildings are active; the choice is saved. Default: building 55. | M |
| FR-8 | The lecturer sees a live attendance list (name, email, date, time, distance, building). | M |

### Polls
| ID | Requirement | P |
|---|---|---|
| FR-9 | The lecturer can create a poll with a question and comma-separated options; creating one closes any older poll. | M |
| FR-10 | Students vote at `/poll` with their email and one option. | M |
| FR-11 | Only emails in the class list may vote; others get a clear Hebrew error and nothing is stored. | M |
| FR-12 | Each email may vote once per poll. | M |
| FR-13 | The lecturer sees live totals and percentages per option, and can end the poll. | M |
| FR-14 | When no poll is active, students see a friendly, styled "no active poll" page. | S |

### Lecture video feedback
| ID | Requirement | P |
|---|---|---|
| FR-15 | The lecturer uploads a lecture video; the server sends it to Gemini in the background. | S |
| FR-16 | The page polls the job status and shows the Hebrew critique (clear parts, unclear parts, what to improve, what to keep). | S |

### Homework reviews
| ID | Requirement | P |
|---|---|---|
| FR-17 | The lecturer logs in with `LECTURER_PASSWORD` to manage homework. | M |
| FR-18 | The lecturer creates an assignment and uploads homework files (PDF, code/text, DOCX, IPYNB, ZIP) plus a grades CSV; each file is matched to a student by the email in its name. | M |
| FR-19 | The upload returns a report of unmatched files, students without files, unreadable files and CSV problems. | S |
| FR-20 | A student logs in with a class-list email and sees only their own assignments, grades and comments. | M |
| FR-21 | A student can request a review; Gemini compares the work with up to 3 higher-graded classmates' works, anonymized. | M |
| FR-22 | Reviews are saved; pending reviews resume after a server restart; the lecturer can regenerate a review. | S |
| FR-23 | When a Gemini model is busy, the next model in `HOMEWORK_REVIEW_MODELS` is tried. | S |

### General
| ID | Requirement | P |
|---|---|---|
| FR-24 | A home page for students and a home page for the lecturer link to every feature. | M |
| FR-25 | A comments/suggestions page is available to students. | C |

## 5.4 Non-functional requirements
| ID | Requirement |
|---|---|
| NFR-1 Usability | All user-facing text is Hebrew, RTL, and usable on a phone screen. |
| NFR-2 Performance | A check-in or vote completes in under 2 seconds on a normal connection; AI work runs in background threads so pages never block. |
| NFR-3 Persistence | All data is stored in PostgreSQL when `DATABASE_URL` is set (production), otherwise in SQLite; nothing is deleted automatically. |
| NFR-4 Security | QR tokens expire after ≤10 s; session tokens after 120 s; HMAC comparisons are constant-time; lecturer pages need a password; secrets come from environment variables. |
| NFR-5 Privacy | Classmates' work sent to Gemini has emails redacted; the model is instructed never to identify or quote classmates. |
| NFR-6 Portability | Runs locally with `python EX2.py` on Windows/macOS/Linux and on Render with Gunicorn (`app:app`). |
| NFR-7 Maintainability | Code is split into small modules (config, database, security, routes per feature); follows KISS. |

## 5.5 Constraints and assumptions
- Free hosting tiers: Render sleeps after ~15 minutes idle and wipes local disk, hence PostgreSQL.
- Student identity is email only (no password); anyone knowing a classmate's email could use it. Accepted for a classroom demo.
- GPS accuracy on phones varies; the radius check subtracts half the reported accuracy.

## 5.6 Data model
Tables: `attendance`, `settings`, `polls`, `poll_votes (UNIQUE poll_id+email)`, `homework_assignments`,
`homework_submissions`, `homework_reviews (PK assignment_id+email)`. See `classroom/database.py` and the class diagram in `08-class-and-sequence-diagrams.md`.

## 5.7 Traceability
Each requirement maps to a use case in `06-use-cases.md` and to tests in `09-testing-strategy.md`.
