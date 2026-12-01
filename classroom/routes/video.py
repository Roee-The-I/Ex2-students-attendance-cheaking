"""Video upload and Gemini lecture-summary routes."""

import hashlib
import os
import tempfile
import threading
import time
import traceback

from flask import Blueprint, jsonify, render_template, request

from classroom.config import GEMINI_API_KEY, GEMINI_CLIENT


video_bp = Blueprint("video", __name__)
summary_jobs = {}


@video_bp.route("/video-summary")
def video_summary_page():
    return render_template("video_summary.html")


def process_video_summary(job_id, file_path, mime_type, original_filename):
    """Upload a video to Gemini and update the in-memory job result."""
    try:
        print(f"=== Starting job {job_id} ===")
        print(f"File: {file_path} | Size: {os.path.getsize(file_path)} bytes")

        uploaded_file = GEMINI_CLIENT.files.upload(
            file=file_path,
            config={"mime_type": mime_type},
        )
        print(f"Uploaded. Name: {uploaded_file.name}")

        while uploaded_file.state.name == "PROCESSING":
            time.sleep(3)
            uploaded_file = GEMINI_CLIENT.files.get(name=uploaded_file.name)
            print(f"State: {uploaded_file.state.name}")

        if uploaded_file.state.name == "FAILED":
            raise RuntimeError("Gemini failed to process the file")

        print("Generating critique...")
        response = GEMINI_CLIENT.models.generate_content(
            model="gemini-3.6-flash",
            contents=[
                """אתה מנתח הרצאות אקדמיות מקצועי. צפה בהרצאה המוקלטת וכתוב ביקורת מפורטת בעברית על איכות ההסבר של המרצה.

התמקד בנקודות הבאות:

1. **הסברים ברורים ומובנים**
- אילו חלקים הוסברו בצורה ברורה, מסודרת וקלה להבנה?
- ציין דוגמאות ספציפיות (אם אפשר עם חותמת זמן משוערת).

2. **גמגום, טעויות או הסברים לא ברורים**
- איפה המרצה גמגם, חזר על עצמו, או הסביר בצורה מבולבלת?
- האם היו טעויות עובדתיות או הסברים לא מדויקים?
- ציין את הנקודות האלה בצורה עניינית.

3. **מה כדאי לשפר**
- המלצות קונקרטיות לשיפור ההסבר, המבנה, או אופן ההעברה.

4. **מה כדאי להשאיר**
- נקודות חזקות שכדאי לשמר בהרצאות הבאות.

כתוב את הביקורת בצורה מסודרת, עניינית ובונה. השתמש בכותרות ונקודות.""",
                uploaded_file,
            ],
        )
        summary = response.text if response.text else "לא התקבל סיכום."
        summary_jobs[job_id].update({
            "status": "done",
            "summary": summary,
            "filename": original_filename,
        })
        print(f"=== Job {job_id} DONE ===")

    except Exception as error:
        print(f"=== ERROR in job {job_id} ===")
        print(str(error))
        traceback.print_exc()
        summary_jobs[job_id].update({
            "status": "error",
            "error": str(error),
        })
    finally:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError:
            pass


@video_bp.route("/api/summarize-video", methods=["POST"])
def summarize_video():
    if not GEMINI_API_KEY or GEMINI_CLIENT is None:
        return jsonify({
            "success": False,
            "message": "GEMINI_API_KEY not configured on the server.",
        }), 500

    uploaded_video = request.files.get("video")
    if not uploaded_video or uploaded_video.filename == "":
        return jsonify({
            "success": False,
            "message": "No video file uploaded.",
        }), 400

    suffix = os.path.splitext(uploaded_video.filename)[1] or ".mp4"
    temporary = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    uploaded_video.save(temporary.name)
    temporary.close()

    job_id = hashlib.sha256(
        f"{time.time()}_{uploaded_video.filename}".encode()
    ).hexdigest()[:12]
    summary_jobs[job_id] = {
        "status": "queued",
        "summary": None,
        "error": None,
    }

    thread = threading.Thread(
        target=process_video_summary,
        args=(
            job_id,
            temporary.name,
            uploaded_video.content_type or "video/mp4",
            uploaded_video.filename,
        ),
        daemon=True,
    )
    thread.start()
    return jsonify({"success": True, "job_id": job_id})


@video_bp.route("/api/summary-status/<job_id>")
def summary_status(job_id):
    job = summary_jobs.get(job_id)
    if not job:
        return jsonify({"status": "not_found"}), 404
    return jsonify(job)
