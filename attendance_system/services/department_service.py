"""Department lookup and management."""
import sqlite3

from utils.validators import ValidationError, clean


def list_departments(db):
    return db.execute(
        """SELECT d.*,
                  (SELECT COUNT(*) FROM students s WHERE s.department_id = d.id)    AS student_count,
                  (SELECT COUNT(*) FROM instructors i WHERE i.department_id = d.id) AS instructor_count,
                  (SELECT COUNT(*) FROM courses c WHERE c.department_id = d.id)     AS course_count
           FROM departments d ORDER BY d.name"""
    ).fetchall()


def create_department(db, form):
    errors = {}
    code, name = clean(form, "code").upper(), clean(form, "name")
    if not code or len(code) > 10:
        errors["code"] = "Code is required (max 10 characters)."
    if not name:
        errors["name"] = "Name is required."
    if errors:
        raise ValidationError(errors)
    try:
        db.execute("INSERT INTO departments (code, name) VALUES (?, ?)", (code, name))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError({"code": "A department with this code or name already exists."})


def delete_department(db, dept_id):
    try:
        db.execute("DELETE FROM departments WHERE id = ?", (dept_id,))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError(
            {"_": "Cannot delete a department that still has students, instructors or courses."}
        )
