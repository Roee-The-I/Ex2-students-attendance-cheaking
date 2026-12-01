"""Attendance, QR, and building JSON API routes."""

import base64
import io
from datetime import datetime

import qrcode
from flask import Blueprint, jsonify, request
from geopy.distance import geodesic

from classroom.services.buildings import get_selected_buildings, save_selected_buildings
from classroom.config import (
    ALLOWED_EMAILS,
    BUILDINGS,
    MAX_ALLOWED_RADIUS_METERS,
    RENDER_URL,
    STUDENT_DIRECTORY,
)
from classroom.database import get_db
from classroom.routes.pages import poll_summary
from classroom.services.security import (
    generate_token,
    is_session_token_valid,
)


api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/qr-code")
def get_qr_code():
    token = generate_token()
    target_url = f"{RENDER_URL}/checkin?token={token}"
    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data(target_url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    image_string = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return jsonify({"qr_image": f"data:image/png;base64,{image_string}"})


@api_bp.route("/buildings", methods=["GET", "POST"])
def api_buildings():
    if request.method == "POST":
        data = request.json or {}
        selected = data.get("selected")
        if not isinstance(selected, list):
            return jsonify({"success": False, "message": "Invalid selection format."}), 400

        valid = [
            str(building_id)
            for building_id in selected
            if str(building_id) in BUILDINGS
        ]
        if not valid:
            return jsonify({
                "success": False,
                "message": "Please select at least one building.",
            }), 400

        saved = save_selected_buildings(valid)
        return jsonify({
            "success": True,
            "selected": saved,
            "selected_names": [BUILDINGS[building_id]["name"] for building_id in saved],
        })

    selected = get_selected_buildings()
    buildings_list = [
        {
            "id": building_id,
            "name": information["name"],
            "lat": information["lat"],
            "lon": information["lon"],
        }
        for building_id, information in BUILDINGS.items()
    ]
    return jsonify({
        "buildings": buildings_list,
        "selected": selected,
        "selected_names": [BUILDINGS[building_id]["name"] for building_id in selected],
    })


@api_bp.route("/submit-attendance", methods=["POST"])
def submit_attendance():
    data = request.json or {}
    email = (data.get("email") or "").strip().lower()
    token = data.get("token")

    if not is_session_token_valid(token):
        return jsonify({
            "success": False,
            "message": "Session expired. Please scan the QR again.",
        }), 400

    if not email or data.get("latitude") is None or data.get("longitude") is None:
        return jsonify({
            "success": False,
            "message": "Missing email or location.",
        }), 400

    if email not in ALLOWED_EMAILS:
        return jsonify({
            "success": False,
            "message": "Email not found in class list.",
        }), 403

    today = datetime.now().strftime("%Y-%m-%d")
    db = get_db()
    existing = db.execute(
        "SELECT id FROM attendance WHERE email = ? AND date = ?",
        (email, today),
    ).fetchone()
    if existing:
        return jsonify({
            "success": False,
            "message": "Already marked attendance today.",
        }), 400

    try:
        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))
        accuracy = float(data.get("accuracy", 0))
    except (ValueError, TypeError):
        return jsonify({
            "success": False,
            "message": "Invalid coordinates received.",
        }), 400

    student_coordinates = (latitude, longitude)
    selected_ids = get_selected_buildings()
    closest_building = None
    distance_meters = None
    for building_id in selected_ids:
        building = BUILDINGS[building_id]
        distance = geodesic(
            (building["lat"], building["lon"]),
            student_coordinates,
        ).meters
        if distance_meters is None or distance < distance_meters:
            distance_meters = distance
            closest_building = building

    effective_distance = max(0.0, distance_meters - (accuracy / 2))
    if effective_distance > MAX_ALLOWED_RADIUS_METERS:
        accuracy_text = f" (accuracy: ±{accuracy:.0f}m)" if accuracy > 0 else ""
        return jsonify({
            "success": False,
            "message": (
                f"Too far from {closest_building['name']} "
                f"({distance_meters:.0f}m away{accuracy_text}). "
                f"Max allowed is {int(MAX_ALLOWED_RADIUS_METERS)}m."
            ),
        }), 403

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        "INSERT INTO attendance "
        "(email, name, timestamp, date, distance, building) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            email,
            STUDENT_DIRECTORY.get(email, email),
            now,
            today,
            round(distance_meters, 1),
            closest_building["name"],
        ),
    )
    db.commit()

    return jsonify({
        "success": True,
        "message": (
            f"Attendance recorded at {closest_building['name']}! "
            f"({distance_meters:.0f}m away)"
        ),
    })


@api_bp.route("/poll-results")
def api_poll_results():
    """Live totals: how many voted, and how many chose each option."""
    return jsonify(poll_summary(get_db()))


@api_bp.route("/poll/end", methods=["POST"])
def api_end_poll():
    """Close the active poll so students can no longer vote."""
    db = get_db()
    cursor = db.execute("UPDATE polls SET is_active = 0 WHERE is_active = 1")
    db.commit()
    ended = cursor.rowcount > 0
    return jsonify({
        "success": True,
        "ended": ended,
        "message": "הסקר הסתיים." if ended else "אין סקר פעיל.",
        "poll": poll_summary(db),
    })


@api_bp.route("/attendance-list")
def attendance_list():
    db = get_db()
    rows = db.execute(
        "SELECT email, name, timestamp, date, distance, building "
        "FROM attendance ORDER BY date DESC, timestamp DESC",
    ).fetchall()
    return jsonify([
        {
            "email": row["email"],
            "name": row["name"] or STUDENT_DIRECTORY.get(row["email"], row["email"]),
            "date": row["date"],
            "time": row["timestamp"].split(" ")[1],
            "distance": row["distance"],
            "building": row["building"] or "-",
        }
        for row in rows
    ])
