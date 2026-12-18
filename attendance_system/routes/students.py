"""Student management. Admin: full CRUD. Instructor: read-only, restricted to own students."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from database.db import get_db
from services import attendance_service, department_service, student_service
from utils.access import instructor_scope
from utils.decorators import role_required
from utils.validators import ValidationError, int_or_none

bp = Blueprint("students", __name__, url_prefix="/students")


@bp.route("/")
@role_required("admin", "instructor")
def list_students():
    db = get_db()
    filters = {
        "q": request.args.get("q", "").strip(),
        "department_id": int_or_none(request.args.get("department_id")),
        "level": int_or_none(request.args.get("level")),
        "status": request.args.get("status", ""),
    }
    students = student_service.list_students(db, instructor_id=instructor_scope(), **filters)
    return render_template("students/list.html", students=students, filters=filters,
                           departments=department_service.list_departments(db))


@bp.route("/<int:student_id>")
@role_required("admin", "instructor")
def detail(student_id):
    db = get_db()
    student = student_service.get_student(db, student_id)
    if student is None:
        abort(404)
    summary = attendance_service.student_course_summary(db, student_id)
    scope = instructor_scope()
    if scope:
        mine = {r["id"] for r in db.execute("SELECT id FROM courses WHERE instructor_id = ?", (scope,))}
        summary = [r for r in summary if r["course_id"] in mine]
        if not summary:
            abort(403)
    records = attendance_service.student_records(db, student_id)
    if scope:
        codes = {r["code"] for r in summary}
        records = [r for r in records if r["course_code"] in codes]
    return render_template("students/detail.html", student=student, summary=summary, records=records[:30])


def _form_page(db, student=None, errors=None, form=None, new_code=None):
    return render_template("students/form.html", student=student, errors=errors or {}, form=form or {},
                           departments=department_service.list_departments(db), new_code=new_code)


@bp.route("/new", methods=["GET", "POST"])
@role_required("admin")
def create():
    db = get_db()
    if request.method == "POST":
        try:
            student_service.create_student(db, request.form)
            flash("Student added successfully.", "success")
            return redirect(url_for("students.list_students"))
        except ValidationError as exc:
            return _form_page(db, errors=exc.errors, form=request.form)
    return _form_page(db, new_code=student_service.next_student_code(db))


@bp.route("/<int:student_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit(student_id):
    db = get_db()
    student = student_service.get_student(db, student_id)
    if student is None:
        abort(404)
    if request.method == "POST":
        try:
            student_service.update_student(db, student_id, request.form)
            flash("Student updated.", "success")
            return redirect(url_for("students.detail", student_id=student_id))
        except ValidationError as exc:
            return _form_page(db, student=student, errors=exc.errors, form=request.form)
    return _form_page(db, student=student)


@bp.route("/<int:student_id>/delete", methods=["POST"])
@role_required("admin")
def delete(student_id):
    student_service.delete_student(get_db(), student_id)
    flash("Student and all related enrollments and attendance records were deleted.", "info")
    return redirect(url_for("students.list_students"))
