"""Courses, weekly timetable slots and student enrollment."""
import sqlite3

from utils import validators as v
from utils.validators import ValidationError

_BASE = """
    SELECT c.*, d.name AS department, d.code AS department_code,
           u.full_name AS instructor_name,
           (SELECT COUNT(*) FROM enrollments e WHERE e.course_id = c.id) AS enrolled,
           (SELECT COUNT(*) FROM class_sessions s WHERE s.course_id = c.id) AS session_count
    FROM courses c
    JOIN departments d ON d.id = c.department_id
    LEFT JOIN instructors i ON i.id = c.instructor_id
    LEFT JOIN users u ON u.id = i.user_id
"""


def list_courses(db, q="", department_id=None, instructor_id=None, semester="", student_id=None):
    sql, params = _BASE + " WHERE 1=1", []
    if q:
        sql += " AND (c.code LIKE ? OR c.name LIKE ?)"
        params += [f"%{q}%"] * 2
    if department_id:
        sql += " AND c.department_id = ?"
        params.append(department_id)
    if instructor_id:
        sql += " AND c.instructor_id = ?"
        params.append(instructor_id)
    if semester:
        sql += " AND c.semester = ?"
        params.append(semester)
    if student_id:
        sql += " AND c.id IN (SELECT course_id FROM enrollments WHERE student_id = ?)"
        params.append(student_id)
    return db.execute(sql + " ORDER BY c.code", params).fetchall()


def get_course(db, course_id):
    return db.execute(_BASE + " WHERE c.id = ?", (course_id,)).fetchone()


def list_semesters(db):
    return [r[0] for r in db.execute("SELECT DISTINCT semester FROM courses ORDER BY semester DESC")]


def _validate(form):
    errors = {}
    data = {
        "code": v.required(form, "code", "Course code", errors, 20).upper(),
        "name": v.required(form, "name", "Course name", errors),
        "semester": v.required(form, "semester", "Semester", errors, 30),
        "department_id": v.int_or_none(form.get("department_id")),
        "instructor_id": v.int_or_none(form.get("instructor_id")),
        "credit_hours": v.integer_in_range(form, "credit_hours", "Credit hours", 1, 6, errors),
        "room": v.clean(form, "room") or None,
        "schedule_day": v.clean(form, "schedule_day") or None,
        "start_time": v.parse_time(form.get("start_time"), "start_time", "Start time", errors, False),
        "end_time": v.parse_time(form.get("end_time"), "end_time", "End time", errors, False),
    }
    if not data["department_id"]:
        errors["department_id"] = "Choose a department."
    if data["schedule_day"] and data["schedule_day"] not in v.DAYS:
        errors["schedule_day"] = "Choose a valid day."
    if data["schedule_day"] and not (data["start_time"] and data["end_time"]):
        errors.setdefault("start_time", "Start and end time are required when a day is chosen.")
    if data["start_time"] and data["end_time"] and data["end_time"] <= data["start_time"]:
        errors["end_time"] = "End time must be after start time."
    if errors:
        raise ValidationError(errors)
    return data


_FIELDS = ("code", "name", "department_id", "instructor_id", "credit_hours", "semester",
           "schedule_day", "start_time", "end_time", "room")


def create_course(db, form):
    data = _validate(form)
    try:
        cur = db.execute(
            f"INSERT INTO courses ({', '.join(_FIELDS)}) VALUES ({', '.join('?' * len(_FIELDS))})",
            [data[f] for f in _FIELDS],
        )
        db.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError({"code": "A course with this code already exists."})


def update_course(db, course_id, form):
    data = _validate(form)
    try:
        db.execute(
            f"UPDATE courses SET {', '.join(f + ' = ?' for f in _FIELDS)} WHERE id = ?",
            [data[f] for f in _FIELDS] + [course_id],
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError({"code": "A course with this code already exists."})


def delete_course(db, course_id):
    db.execute("DELETE FROM courses WHERE id = ?", (course_id,))
    db.commit()


# ---- enrollment -----------------------------------------------------------------------------

def enrolled_students(db, course_id):
    return db.execute(
        """SELECT st.id, st.student_code, u.full_name, st.level, d.code AS department_code
           FROM enrollments e
           JOIN students st ON st.id = e.student_id
           JOIN users u ON u.id = st.user_id
           JOIN departments d ON d.id = st.department_id
           WHERE e.course_id = ? ORDER BY u.full_name""",
        (course_id,),
    ).fetchall()


def available_students(db, course_id):
    """Active students not yet enrolled in the course."""
    return db.execute(
        """SELECT st.id, st.student_code, u.full_name, st.level, d.code AS department_code
           FROM students st
           JOIN users u ON u.id = st.user_id
           JOIN departments d ON d.id = st.department_id
           WHERE st.status = 'active'
             AND st.id NOT IN (SELECT student_id FROM enrollments WHERE course_id = ?)
           ORDER BY u.full_name""",
        (course_id,),
    ).fetchall()


def enroll_students(db, course_id, student_ids):
    added = 0
    for sid in student_ids:
        cur = db.execute(
            "INSERT OR IGNORE INTO enrollments (student_id, course_id) VALUES (?, ?)", (sid, course_id)
        )
        added += cur.rowcount
    db.commit()
    return added


def unenroll_student(db, course_id, student_id):
    """Removes the enrollment and that student's attendance marks for this course."""
    db.execute(
        "DELETE FROM attendance_records WHERE student_id = ? AND session_id IN "
        "(SELECT id FROM class_sessions WHERE course_id = ?)",
        (student_id, course_id),
    )
    db.execute("DELETE FROM enrollments WHERE student_id = ? AND course_id = ?", (student_id, course_id))
    db.commit()
