"""Instructor CRUD and search."""
import sqlite3

from services import auth_service
from utils import validators as v
from utils.validators import ValidationError

_BASE = """
    SELECT i.id, i.user_id, i.title, i.office, i.department_id, d.name AS department,
           u.username, u.full_name, u.email, u.phone, u.is_active,
           (SELECT COUNT(*) FROM courses c WHERE c.instructor_id = i.id) AS course_count
    FROM instructors i
    JOIN users u ON u.id = i.user_id
    JOIN departments d ON d.id = i.department_id
"""


def list_instructors(db, q="", department_id=None):
    sql, params = _BASE + " WHERE 1=1", []
    if q:
        sql += " AND (u.full_name LIKE ? OR u.email LIKE ? OR u.username LIKE ?)"
        params += [f"%{q}%"] * 3
    if department_id:
        sql += " AND i.department_id = ?"
        params.append(department_id)
    return db.execute(sql + " ORDER BY u.full_name", params).fetchall()


def get_instructor(db, instructor_id):
    return db.execute(_BASE + " WHERE i.id = ?", (instructor_id,)).fetchone()


def get_by_user(db, user_id):
    return db.execute(_BASE + " WHERE i.user_id = ?", (user_id,)).fetchone()


def _validate(form, creating):
    errors = {}
    data = {
        "full_name": v.required(form, "full_name", "Full name", errors),
        "title": v.required(form, "title", "Title", errors, 40),
        "office": v.clean(form, "office") or None,
        "email": v.optional_email(form, "email", errors),
        "phone": v.optional_phone(form, "phone", errors),
        "department_id": v.int_or_none(form.get("department_id")),
    }
    if not data["department_id"]:
        errors["department_id"] = "Choose a department."
    if creating:
        data["username"] = v.username(form, "username", errors)
        data["password"] = form.get("password") or ""
        problem = auth_service.check_password_strength(data["password"])
        if problem:
            errors["password"] = problem
    if errors:
        raise ValidationError(errors)
    return data


def create_instructor(db, form):
    data = _validate(form, creating=True)
    try:
        user_id = auth_service.create_user(
            db, data["username"], data["password"], "instructor",
            data["full_name"], data["email"], data["phone"],
        )
        cur = db.execute(
            "INSERT INTO instructors (user_id, department_id, title, office) VALUES (?, ?, ?, ?)",
            (user_id, data["department_id"], data["title"], data["office"]),
        )
        db.commit()
        return cur.lastrowid
    except (sqlite3.IntegrityError, ValidationError):
        db.rollback()
        raise


def update_instructor(db, instructor_id, form):
    instructor = get_instructor(db, instructor_id)
    data = _validate(form, creating=False)
    try:
        db.execute(
            "UPDATE users SET full_name = ?, email = ?, phone = ? WHERE id = ?",
            (data["full_name"], data["email"], data["phone"], instructor["user_id"]),
        )
        db.execute(
            "UPDATE instructors SET department_id = ?, title = ?, office = ? WHERE id = ?",
            (data["department_id"], data["title"], data["office"], instructor_id),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError({"email": "This email is already used by another account."})


def delete_instructor(db, instructor_id):
    instructor = get_instructor(db, instructor_id)
    if instructor["course_count"]:
        raise ValidationError(
            {"_": "Reassign this instructor's courses before deleting the instructor."}
        )
    db.execute("DELETE FROM users WHERE id = ?", (instructor["user_id"],))
    db.commit()
