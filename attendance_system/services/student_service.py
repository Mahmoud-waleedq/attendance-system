"""Student CRUD, search and filtering."""
import sqlite3

from services import auth_service
from utils import validators as v
from utils.validators import ValidationError

STUDENT_STATUSES = ["active", "suspended", "graduated"]

_BASE = """
    SELECT st.id, st.user_id, st.student_code, st.level, st.status, st.enrollment_date,
           st.department_id, d.name AS department, d.code AS department_code,
           u.username, u.full_name, u.email, u.phone, u.is_active,
           (SELECT COUNT(*) FROM enrollments e WHERE e.student_id = st.id) AS course_count
    FROM students st
    JOIN users u ON u.id = st.user_id
    JOIN departments d ON d.id = st.department_id
"""


def list_students(db, q="", department_id=None, level=None, status="", instructor_id=None):
    """Search by name / code / email / username and filter by department, level and status.

    instructor_id restricts the result to students enrolled in that instructor's courses."""
    sql, params = _BASE + " WHERE 1=1", []
    if q:
        sql += " AND (u.full_name LIKE ? OR st.student_code LIKE ? OR u.email LIKE ? OR u.username LIKE ?)"
        params += [f"%{q}%"] * 4
    if department_id:
        sql += " AND st.department_id = ?"
        params.append(department_id)
    if level:
        sql += " AND st.level = ?"
        params.append(level)
    if status:
        sql += " AND st.status = ?"
        params.append(status)
    if instructor_id:
        sql += (" AND st.id IN (SELECT e.student_id FROM enrollments e JOIN courses c ON c.id = e.course_id "
                "WHERE c.instructor_id = ?)")
        params.append(instructor_id)
    return db.execute(sql + " ORDER BY u.full_name", params).fetchall()


def get_student(db, student_id):
    return db.execute(_BASE + " WHERE st.id = ?", (student_id,)).fetchone()


def get_by_user(db, user_id):
    return db.execute(_BASE + " WHERE st.user_id = ?", (user_id,)).fetchone()


def _validate(form, creating):
    errors = {}
    data = {
        "full_name": v.required(form, "full_name", "Full name", errors),
        "student_code": v.required(form, "student_code", "Student ID", errors, 20),
        "email": v.optional_email(form, "email", errors),
        "phone": v.optional_phone(form, "phone", errors),
        "department_id": v.int_or_none(form.get("department_id")),
        "level": v.integer_in_range(form, "level", "Level", 1, 6, errors),
        "status": v.choice(form, "status", "status", STUDENT_STATUSES, errors),
        "enrollment_date": v.parse_date(form.get("enrollment_date"), "enrollment_date", "Enrollment date", errors),
    }
    if not data["department_id"]:
        errors["department_id"] = "Choose a department."
    if creating:
        data["username"] = v.username(form, "username", errors)
        data["password"] = (form.get("password") or "")
        problem = auth_service.check_password_strength(data["password"])
        if problem:
            errors["password"] = problem
    if errors:
        raise ValidationError(errors)
    return data


def create_student(db, form):
    data = _validate(form, creating=True)
    try:
        user_id = auth_service.create_user(
            db, data["username"], data["password"], "student",
            data["full_name"], data["email"], data["phone"],
        )
        cur = db.execute(
            "INSERT INTO students (user_id, student_code, department_id, level, status, enrollment_date) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, data["student_code"], data["department_id"], data["level"],
             data["status"], data["enrollment_date"]),
        )
        db.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError({"student_code": "This Student ID already exists."})
    except ValidationError:
        db.rollback()
        raise


def update_student(db, student_id, form):
    student = get_student(db, student_id)
    data = _validate(form, creating=False)
    try:
        db.execute(
            "UPDATE users SET full_name = ?, email = ?, phone = ? WHERE id = ?",
            (data["full_name"], data["email"], data["phone"], student["user_id"]),
        )
        db.execute(
            "UPDATE students SET student_code = ?, department_id = ?, level = ?, status = ?, "
            "enrollment_date = ? WHERE id = ?",
            (data["student_code"], data["department_id"], data["level"], data["status"],
             data["enrollment_date"], student_id),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "email" in str(exc):
            raise ValidationError({"email": "This email is already used by another account."})
        raise ValidationError({"student_code": "This Student ID already exists."})


def delete_student(db, student_id):
    """Deleting the user cascades to the student, enrollments and attendance records."""
    student = get_student(db, student_id)
    if student:
        db.execute("DELETE FROM users WHERE id = ?", (student["user_id"],))
        db.commit()


def next_student_code(db):
    row = db.execute("SELECT MAX(CAST(student_code AS INTEGER)) FROM students").fetchone()[0]
    return str((row or 20260000) + 1)
