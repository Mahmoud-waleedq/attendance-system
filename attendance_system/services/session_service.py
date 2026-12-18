"""Class sessions (concrete meetings) and automatic generation from a course's weekly slot."""
import sqlite3
from datetime import date, datetime, timedelta

from utils import validators as v
from utils.validators import ValidationError

_PY_WEEKDAY = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}

_BASE = """
    SELECT s.*, c.code AS course_code, c.name AS course_name, c.instructor_id,
           (SELECT COUNT(*) FROM enrollments e WHERE e.course_id = s.course_id) AS enrolled,
           (SELECT COUNT(*) FROM attendance_records a WHERE a.session_id = s.id) AS marked
    FROM class_sessions s
    JOIN courses c ON c.id = s.course_id
"""


def list_sessions(db, course_id=None, instructor_id=None, date_from=None, date_to=None,
                  state="", student_id=None, q=""):
    """Filter by course / date range / state (upcoming, pending = past but unmarked, marked)."""
    sql, params = _BASE + " WHERE 1=1", []
    if course_id:
        sql += " AND s.course_id = ?"
        params.append(course_id)
    if instructor_id:
        sql += " AND c.instructor_id = ?"
        params.append(instructor_id)
    if student_id:
        sql += " AND s.course_id IN (SELECT course_id FROM enrollments WHERE student_id = ?)"
        params.append(student_id)
    if date_from:
        sql += " AND s.session_date >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND s.session_date <= ?"
        params.append(date_to)
    if q:
        sql += " AND (s.topic LIKE ? OR c.name LIKE ? OR c.code LIKE ?)"
        params += [f"%{q}%"] * 3
    today = date.today().isoformat()
    if state == "upcoming":
        sql += " AND s.session_date > ?"
        params.append(today)
    elif state == "pending":
        sql += " AND s.session_date <= ? AND (SELECT COUNT(*) FROM attendance_records a WHERE a.session_id = s.id) = 0"
        params.append(today)
    elif state == "marked":
        sql += " AND (SELECT COUNT(*) FROM attendance_records a WHERE a.session_id = s.id) > 0"
    return db.execute(sql + " ORDER BY s.session_date DESC, s.start_time", params).fetchall()


def get_session(db, session_id):
    return db.execute(_BASE + " WHERE s.id = ?", (session_id,)).fetchone()


def _validate(form):
    errors = {}
    data = {
        "course_id": v.int_or_none(form.get("course_id")),
        "session_date": v.parse_date(form.get("session_date"), "session_date", "Date", errors),
        "start_time": v.parse_time(form.get("start_time"), "start_time", "Start time", errors),
        "end_time": v.parse_time(form.get("end_time"), "end_time", "End time", errors),
        "room": v.clean(form, "room") or None,
        "topic": v.clean(form, "topic") or None,
    }
    if not data["course_id"]:
        errors["course_id"] = "Choose a course."
    if data["start_time"] and data["end_time"] and data["end_time"] <= data["start_time"]:
        errors["end_time"] = "End time must be after start time."
    if errors:
        raise ValidationError(errors)
    return data


_FIELDS = ("course_id", "session_date", "start_time", "end_time", "room", "topic")


def create_session(db, form):
    data = _validate(form)
    try:
        cur = db.execute(
            f"INSERT INTO class_sessions ({', '.join(_FIELDS)}) VALUES ({', '.join('?' * len(_FIELDS))})",
            [data[f] for f in _FIELDS],
        )
        db.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError({"session_date": "This course already has a session at that date and time."})


def update_session(db, session_id, form):
    data = _validate(form)
    try:
        db.execute(
            f"UPDATE class_sessions SET {', '.join(f + ' = ?' for f in _FIELDS)} WHERE id = ?",
            [data[f] for f in _FIELDS] + [session_id],
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError({"session_date": "This course already has a session at that date and time."})


def delete_session(db, session_id):
    db.execute("DELETE FROM class_sessions WHERE id = ?", (session_id,))
    db.commit()


def generate_weekly_sessions(db, course_id, date_from, date_to):
    """Create one session for every matching weekday between two dates, skipping existing ones."""
    errors = {}
    start = v.parse_date(date_from, "date_from", "From date", errors)
    end = v.parse_date(date_to, "date_to", "To date", errors)
    course = db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if not course["schedule_day"] or not course["start_time"]:
        errors["_"] = "Set a weekly day and time on the course first."
    if start and end and end < start:
        errors["date_to"] = "To date must not be before From date."
    if start and end and (datetime.strptime(end, "%Y-%m-%d") - datetime.strptime(start, "%Y-%m-%d")).days > 200:
        errors["date_to"] = "Please generate at most ~6 months at a time."
    if errors:
        raise ValidationError(errors)

    weekday = _PY_WEEKDAY[course["schedule_day"]]
    current = datetime.strptime(start, "%Y-%m-%d").date()
    last = datetime.strptime(end, "%Y-%m-%d").date()
    created = 0
    while current <= last:
        if current.weekday() == weekday:
            cur = db.execute(
                "INSERT OR IGNORE INTO class_sessions (course_id, session_date, start_time, end_time, room) "
                "VALUES (?, ?, ?, ?, ?)",
                (course_id, current.isoformat(), course["start_time"], course["end_time"], course["room"]),
            )
            created += cur.rowcount
        current += timedelta(days=1)
    db.commit()
    return created
