"""Building list and selected-building persistence."""

import json

from classroom.config import BUILDINGS, DEFAULT_BUILDINGS
from classroom.database import get_db


def get_selected_buildings():
    """Return valid active building IDs from SQLite or the default selection."""
    db = get_db()
    row = db.execute(
        "SELECT value FROM settings WHERE key = 'selected_buildings'"
    ).fetchone()
    if not row:
        return list(DEFAULT_BUILDINGS)

    try:
        ids = json.loads(row["value"])
        valid = [str(building_id) for building_id in ids if str(building_id) in BUILDINGS]
        return valid if valid else list(DEFAULT_BUILDINGS)
    except (ValueError, TypeError):
        return list(DEFAULT_BUILDINGS)


def save_selected_buildings(building_ids):
    """Validate, de-duplicate, and persist the lecturer's building choices."""
    valid = [str(building_id) for building_id in building_ids if str(building_id) in BUILDINGS]
    ordered = [building_id for building_id in BUILDINGS if building_id in valid]

    db = get_db()
    db.execute(
        "INSERT INTO settings (key, value) VALUES ('selected_buildings', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (json.dumps(ordered),),
    )
    db.commit()
    return ordered
