# 11. In-Class Demo

**Live app:** https://ex2-students-attendance-cheaking.onrender.com
(Render's free plan sleeps when idle – open the link ~2 minutes before the demo to wake it up.)

## 11.1 Setup (before class)
1. Open the live app on the laptop connected to the projector; open `/lecturer`.
2. Confirm the selected building is the classroom's building.
3. Create a test poll and delete nothing – the database keeps everything.
4. Have 2–3 classmates' phones ready, with emails that are in `data/students.csv`, and one email that is not.
5. Have a short lecture video (1–2 min) and the `data/sample_homework/` files ready.
6. Run the automated tests once: `python -m unittest discover -s tests -v`.

## 11.2 Demo script (~10 minutes)
| Step | Presenter does | Audience sees | Requirement |
|---|---|---|---|
| 1 | Open `/qr` on the projector | QR code that changes every 5 s | FR-1 |
| 2 | Classmates scan it, enter email, allow location | "Attendance recorded at Building N"; names appear in the live list | FR-2–FR-8 |
| 3 | Scan with a photo taken 15 s earlier | "Session expired" | FR-2 |
| 4 | Lecturer creates a poll at `/create-poll` | Poll created, empty results panel | FR-9 |
| 5 | Classmates vote at `/poll`; one votes twice; one uses an unlisted email | Results update live; "already voted" and "not in class list" pages | FR-10–FR-13 |
| 6 | End the poll, refresh `/poll` on a phone | Styled "no active poll" page | FR-13, FR-14 |
| 7 | Upload the short video at `/video-summary` | Hebrew critique of the lecture | FR-15, FR-16 |
| 8 | Lecturer uploads `data/sample_homework/` + `grades.csv` | Upload report with matched files and problems | FR-17–FR-19 |
| 9 | A student logs in at `/homework` and requests a review | Detailed Hebrew review, compared anonymously with higher grades | FR-20–FR-22 |
| 10 | Show `docs/` and run the tests | 31 tests pass | Item 9 |

## 11.3 Backup plan
- If Render is slow or down: run locally with `python EX2.py` and use a phone hotspot so phones reach the laptop.
- If GPS is inaccurate indoors: temporarily select more buildings on `/lecturer`.
- If Gemini is overloaded: show a review that was generated before class (reviews are saved).
