# 8. Low-Level Class Diagrams and Sequence Diagrams

The code is written in a mostly functional Flask style, so Python modules are shown as classes with the
`<<module>>` stereotype; real Python classes (`_PostgresConnection`, `ExtractedHomework`, `AIServiceBusy`)
and the database tables (`<<table>>`) are shown as well. Diagrams use Mermaid, which GitHub renders directly.

## 8.1 Class diagram – application modules

```mermaid
classDiagram
    direction LR

    class config {
        <<module>>
        +BUILDINGS: dict
        +DEFAULT_BUILDINGS: list
        +MAX_ALLOWED_RADIUS_METERS: float = 80
        +SECRET_SEED: str
        +DATABASE_URL: str
        +GEMINI_CLIENT
        +HOMEWORK_REVIEW_MODELS: list
        +STUDENT_DIRECTORY: dict
        +ALLOWED_EMAILS: set
        +load_student_directory() dict
    }

    class security {
        <<module>>
        +generate_token(time_window) str
        +is_token_valid(token) bool
        +generate_session_token() str
        +is_session_token_valid(token, max_age_seconds=120) bool
    }

    class database {
        <<module>>
        +IntegrityError
        +connect()
        +get_db()
        +close_db(exception)
        +init_db()
        -_create_table(db, sql)
    }

    class _PostgresConnection {
        -_conn
        +execute(sql, params) cursor
        +commit()
        +rollback()
        +close()
    }

    class buildings {
        <<module>>
        +get_selected_buildings() list
        +save_selected_buildings(ids) list
    }

    class app_factory {
        <<module>>
        +create_app() Flask
    }

    class pages_bp {
        <<blueprint>>
        +home()
        +lecturer()
        +qr_page()
        +checkin()
        +poll()
        +create_poll()
        +comments()
        +split_poll_options(text) list
        +poll_summary(db) dict
    }

    class api_bp {
        <<blueprint>>
        +get_qr_code()
        +api_buildings()
        +submit_attendance()
        +attendance_list()
        +api_poll_results()
        +api_end_poll()
    }

    class video_bp {
        <<blueprint>>
        +summary_jobs: dict
        +video_summary_page()
        +summarize_video()
        +summary_status(job_id)
        +process_video_summary(job_id, path, mime, name)
    }

    class homework_bp {
        <<blueprint>>
        +lecturer_login()
        +lecturer_assignments()
        +lecturer_upload(assignment_id)
        +lecturer_regenerate_review(assignment_id, email)
        +student_login()
        +student_overview()
        +student_review(assignment_id)
        +lecturer_required(view)
        +student_required(view)
    }

    class homework_files {
        <<module>>
        +extract_homework(filename, data) ExtractedHomework
        +email_from_filename(filename, known) str
        +redact_emails(text) str
    }

    class ExtractedHomework {
        <<dataclass>>
        +texts: list
        +pdfs: list
        +skipped: list
        +is_empty: bool
    }

    class homework_review {
        <<module>>
        +PENDING_TIMEOUT_SECONDS = 900
        +start_review(db, assignment_id, email, force) str
        +resume_pending_reviews(db) int
        +generate_with_fallback(contents) str
        +build_contents(assignment, own, refs, uploaded) list
    }

    class AIServiceBusy {
        <<exception>>
    }

    app_factory ..> database : init_db
    app_factory ..> homework_review : resume
    app_factory ..> pages_bp
    app_factory ..> api_bp
    app_factory ..> video_bp
    app_factory ..> homework_bp
    database ..> _PostgresConnection : creates when DATABASE_URL set
    pages_bp ..> security
    pages_bp ..> database
    pages_bp ..> config : ALLOWED_EMAILS
    api_bp ..> security
    api_bp ..> buildings
    api_bp ..> config
    api_bp ..> pages_bp : poll_summary
    buildings ..> database
    homework_bp ..> homework_files
    homework_bp ..> homework_review
    homework_bp ..> config
    homework_files ..> ExtractedHomework : returns
    homework_review ..> AIServiceBusy : raises
    homework_review ..> homework_files
    video_bp ..> config : GEMINI_CLIENT
    AIServiceBusy --|> RuntimeError
```

## 8.2 Class diagram – data model

```mermaid
classDiagram
    direction LR
    class attendance {
        <<table>>
        +id: int PK
        +email: str
        +name: str
        +timestamp: str
        +date: str
        +distance: float
        +building: str
    }
    class settings {
        <<table>>
        +key: str PK
        +value: str (JSON)
    }
    class polls {
        <<table>>
        +id: int PK
        +question: str
        +options: str (comma separated)
        +created_at: str
        +is_active: int
    }
    class poll_votes {
        <<table>>
        +id: int PK
        +poll_id: int FK
        +email: str
        +choice: str
        +voted_at: str
        +unique_poll_email()
    }
    class homework_assignments {
        <<table>>
        +id: int PK
        +title: str
        +description: str
        +max_grade: float
        +created_at: str
    }
    class homework_submissions {
        <<table>>
        +id: int PK
        +assignment_id: int FK
        +email: str
        +filename: str
        +content: bytes
        +grade: float
        +teacher_comment: str
        +uploaded_at: str
    }
    class homework_reviews {
        <<table>>
        +assignment_id: int PK,FK
        +email: str PK
        +status: str (pending, done, error)
        +review: str
        +error: str
        +updated_at: float
    }
    polls "1" --> "0..*" poll_votes
    homework_assignments "1" --> "0..*" homework_submissions
    homework_submissions "1" --> "0..1" homework_reviews
```

## 8.3 Sequence diagram – QR check-in (attendance)

```mermaid
sequenceDiagram
    actor L as Lecturer
    actor S as Student (phone)
    participant QR as /qr page
    participant API as api_bp
    participant P as pages_bp
    participant SEC as security
    participant B as buildings
    participant DB as database

    L->>QR: open /qr
    loop every 5 seconds
        QR->>API: GET /api/qr-code
        API->>SEC: generate_token()
        API-->>QR: QR image of /checkin?token=T
    end
    S->>P: GET /checkin?token=T (scan)
    P->>SEC: is_token_valid(T)
    alt token expired
        P-->>S: 403 "Session expired"
    else valid
        P->>SEC: generate_session_token()
        P-->>S: student.html (session token)
    end
    S->>S: read GPS (lat, lon, accuracy)
    S->>API: POST /api/submit-attendance {email, token, lat, lon, accuracy}
    API->>SEC: is_session_token_valid(token)
    API->>API: email in ALLOWED_EMAILS?
    API->>DB: already recorded today?
    API->>B: get_selected_buildings()
    API->>API: geodesic distance to nearest building
    alt too far / unknown / duplicate
        API-->>S: error JSON (400/403)
    else ok
        API->>DB: INSERT attendance
        API-->>S: "Attendance recorded at Building N"
    end
    L->>API: GET /api/attendance-list (live table)
```

## 8.4 Sequence diagram – poll create, vote and results

```mermaid
sequenceDiagram
    actor L as Lecturer
    actor S as Student
    participant P as pages_bp
    participant API as api_bp
    participant DB as database

    L->>P: POST /create-poll {question, options}
    P->>DB: UPDATE polls SET is_active=0
    P->>DB: INSERT polls (is_active=1)
    P-->>L: redirect /create-poll?created=1
    S->>P: GET /poll
    P->>DB: SELECT active poll
    alt no active poll
        P-->>S: styled "no active poll" page
    else active
        P-->>S: poll form
        S->>P: POST /poll {email, choice}
        P->>P: email = strip().lower()
        alt email not in ALLOWED_EMAILS
            P-->>S: 403 styled "not in class list" (nothing stored)
        else listed
            P->>DB: INSERT poll_votes
            alt UNIQUE(poll_id, email) violated
                P->>DB: rollback
                P-->>S: 409 styled "already voted"
            else
                P-->>S: styled "thank you"
            end
        end
    end
    loop live results
        L->>API: GET /api/poll-results
        API->>P: poll_summary(db)
        API-->>L: totals and percentages
    end
    L->>API: POST /api/poll/end
```

## 8.5 Sequence diagram – homework review

```mermaid
sequenceDiagram
    actor S as Student
    participant H as homework_bp
    participant R as homework_review
    participant F as homework_files
    participant DB as database
    participant G as Gemini

    S->>H: POST /api/homework/login {email}
    H->>H: email in class list or submissions?
    H-->>S: session cookie
    S->>H: POST /api/homework/assignments/{id}/review
    H->>R: start_review(db, id, email)
    R->>DB: claim row (status = pending)
    R-)R: start background thread
    H-->>S: {status: pending}
    R->>DB: load own submission + up to 3 higher grades
    R->>F: extract_homework() / redact_emails()
    R->>G: generate_with_fallback(prompt)
    alt model busy
        G-->>R: error -> try next model
    end
    G-->>R: Markdown review (Hebrew)
    R->>DB: status = done, review saved
    loop until done
        S->>H: GET /api/homework/assignments/{id}/review
        H-->>S: status / review
    end
```

## 8.6 Sequence diagram – lecture video critique

```mermaid
sequenceDiagram
    actor L as Lecturer
    participant V as video_bp
    participant G as Gemini

    L->>V: POST /api/summarize-video (file)
    V->>V: save temp file, job_id, status=processing
    V-)V: thread process_video_summary()
    V-->>L: {job_id}
    V->>G: files.upload(video)
    loop while PROCESSING
        V->>G: files.get()
    end
    V->>G: generate_content(critique prompt, video)
    G-->>V: Hebrew critique
    V->>V: summary_jobs[job_id] = done
    loop poll
        L->>V: GET /api/summary-status/{job_id}
        V-->>L: status / summary
    end
```
