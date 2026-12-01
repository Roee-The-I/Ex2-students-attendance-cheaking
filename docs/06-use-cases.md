# 6. Main Use Cases (Client Stories)

## 6.1 Use-case diagram

```mermaid
flowchart LR
    L([Lecturer])
    S([Student])
    G[[Gemini AI]]

    subgraph App[Smart Classroom Assistant]
        UC1(UC-1 Show rotating QR)
        UC2(UC-2 Check in to class)
        UC3(UC-3 Choose active buildings)
        UC4(UC-4 View attendance list)
        UC5(UC-5 Create poll)
        UC6(UC-6 Vote in poll)
        UC7(UC-7 View results / end poll)
        UC8(UC-8 Get lecture video critique)
        UC9(UC-9 Upload graded homework)
        UC10(UC-10 Get homework review)
        UC11(UC-11 Leave a comment)
    end

    L --- UC1 & UC3 & UC4 & UC5 & UC7 & UC8 & UC9
    S --- UC2 & UC6 & UC10 & UC11
    UC8 --- G
    UC10 --- G
```

## 6.2 Client stories
| ID | As a… | I want to… | So that… | Requirements |
|---|---|---|---|---|
| US-1 | lecturer | project a QR code that keeps changing | students can't send a photo of it to friends at home | FR-1, FR-2 |
| US-2 | student | scan the QR, type my email and allow location | I'm marked present in seconds | FR-3–FR-6 |
| US-3 | lecturer | pick the building I'm teaching in today | the location check matches the real classroom | FR-7 |
| US-4 | lecturer | see who checked in, live | I don't need a paper sheet | FR-8 |
| US-5 | lecturer | ask the class a multiple-choice question | I can check understanding during the lecture | FR-9 |
| US-6 | student | vote from my phone, once | my answer counts and isn't diluted by spam | FR-10–FR-12, FR-14 |
| US-7 | lecturer | watch results update and close the poll | I can discuss the answers with the class | FR-13 |
| US-8 | lecturer | upload my recorded lecture and get honest feedback | I can improve my teaching | FR-15, FR-16 |
| US-9 | lecturer | upload all graded homework and a grades CSV at once | every student can get detailed feedback without me writing it | FR-17–FR-19 |
| US-10 | student | read a detailed review that explains my grade | I know what to improve next time | FR-20–FR-23 |
| US-11 | student | leave an anonymous suggestion | the course can improve | FR-25 |

## 6.3 Detailed use cases

### UC-2 Check in to class
- **Actor:** Student. **Precondition:** Lecturer's QR page (`/qr`) is open on the projector.
- **Main flow:**
  1. Student scans the QR → browser opens `/checkin?token=…`.
  2. System validates the token (current or previous 5-second window) and returns the check-in page with a session token.
  3. Student enters their email; the browser reads GPS position and accuracy.
  4. Browser POSTs `/api/submit-attendance`.
  5. System checks the session token, class list, one-per-day rule and distance to the selected buildings.
  6. System stores the record and shows "Attendance recorded at Building N".
- **Alternative flows:** 2a token expired → "Session expired, scan again" (403). 5a email not in class list → 403.
  5b already checked in today → 400. 5c too far → message with the distance (403). 5d session token older than 120 s → 400.

### UC-5 Create poll / UC-7 View results
- **Actor:** Lecturer.
- **Main flow:** Lecturer opens `/create-poll`, types a question and options "A, B, C", submits. System closes older polls, saves the new one and shows the live results panel, which refreshes from `/api/poll-results`. Lecturer clicks "End poll" → `/api/poll/end`.

### UC-6 Vote in poll
- **Actor:** Student. **Precondition:** a poll is active.
- **Main flow:** Student opens `/poll`, enters email, picks an option and submits. System normalizes the email (trim + lowercase), confirms it is in the class list, stores the vote and shows a "Thank you" page.
- **Alternative flows:** no active poll → styled "no active poll" page. Email not in class list → styled error, nothing stored (403). Already voted → styled "already voted" page (409).

### UC-8 Lecture video critique
- **Actor:** Lecturer. **Main flow:** upload video at `/video-summary` → server saves a temp file, starts a background job and returns a job id → page polls `/api/summary-status/<id>` → Gemini's Hebrew critique is shown. **Alternative:** no API key → error 500 with a clear message.

### UC-9 Upload graded homework
- **Actor:** Lecturer. **Main flow:** log in → create assignment → upload files named with each student's email plus `grades.csv` → system extracts text, matches emails, saves submissions and returns an upload report.

### UC-10 Get homework review
- **Actor:** Student. **Main flow:** log in at `/homework` with class email → see own graded assignments → click "Get review" → background job sends the student's work plus up to 3 anonymized higher-graded works to Gemini → page polls until the review is shown and saved.
- **Alternative flows:** Gemini busy → next model is tried; all busy → friendly "try again later". Server restarts mid-review → job resumes on startup.
