"""Courses & enrollment. Admin: full control. Instructor: own courses. Student: enrolled courses."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from database.db import get_db
from services import attendance_service, course_service, department_service, instructor_service
from utils.access import instructor_scope, require_course_access
from utils.decorators import login_required, role_required
from utils.validators import DAYS, ValidationError, int_or_none

bp = Blueprint("courses", __name__, url_prefix="/courses")


@bp.route("/")
@login_required
def list_courses():
    db = get_db()
    filters = {
        "q": request.args.get("q", "").strip(),
        "department_id": int_or_none(request.args.get("department_id")),
        "semester": request.args.get("semester", ""),
        "instructor_id": int_or_none(request.args.get("instructor_id")),
    }
    scope = {}
    if g.user["role"] == "instructor":
        filters["instructor_id"] = g.instructor["id"]
    elif g.user["role"] == "student":
        scope["student_id"] = g.student["id"]
    courses = course_service.list_courses(db, **filters, **scope)
    return render_template("courses/list.html", courses=courses, filters=filters,
                           departments=department_service.list_departments(db),
                           instructors=instructor_service.list_instructors(db),
                           semesters=course_service.list_semesters(db))


@bp.route("/<int:course_id>")
@login_required
def detail(course_id):
    db = get_db()
    course = course_service.get_course(db, course_id)
    if course is None:
        abort(404)
    if g.user["role"] == "student":
        enrolled_ids = {r["id"] for r in course_service.enrolled_students(db, course_id)}
        if g.student["id"] not in enrolled_ids:
            abort(403)
        return render_template("courses/detail.html", course=course, roster=[], available=[])
    require_course_access(course)
    roster = course_service.enrolled_students(db, course_id)
    available = course_service.available_students(db, course_id) if g.user["role"] == "admin" else []
    return render_template("courses/detail.html", course=course, roster=roster, available=available)


def _form_page(db, course=None, errors=None, form=None):
    return render_template("courses/form.html", course=course, errors=errors or {}, form=form or {},
                           departments=department_service.list_departments(db),
                           instructors=instructor_service.list_instructors(db), days=DAYS)


@bp.route("/new", methods=["GET", "POST"])
@role_required("admin")
def create():
    db = get_db()
    if request.method == "POST":
        try:
            course_id = course_service.create_course(db, request.form)
            flash("Course created.", "success")
            return redirect(url_for("courses.detail", course_id=course_id))
        except ValidationError as exc:
            return _form_page(db, errors=exc.errors, form=request.form)
    return _form_page(db)


@bp.route("/<int:course_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit(course_id):
    db = get_db()
    course = course_service.get_course(db, course_id)
    if course is None:
        abort(404)
    if request.method == "POST":
        try:
            course_service.update_course(db, course_id, request.form)
            flash("Course updated.", "success")
            return redirect(url_for("courses.detail", course_id=course_id))
        except ValidationError as exc:
            return _form_page(db, course, exc.errors, request.form)
    return _form_page(db, course)


@bp.route("/<int:course_id>/delete", methods=["POST"])
@role_required("admin")
def delete(course_id):
    course_service.delete_course(get_db(), course_id)
    flash("Course deleted together with its sessions and attendance records.", "info")
    return redirect(url_for("courses.list_courses"))


@bp.route("/<int:course_id>/enroll", methods=["POST"])
@role_required("admin")
def enroll(course_id):
    ids = [i for i in (int_or_none(x) for x in request.form.getlist("student_ids")) if i]
    if not ids:
        flash("Select at least one student to enroll.", "warning")
    else:
        added = course_service.enroll_students(get_db(), course_id, ids)
        flash(f"{added} student(s) enrolled.", "success")
    return redirect(url_for("courses.detail", course_id=course_id))


@bp.route("/<int:course_id>/unenroll/<int:student_id>", methods=["POST"])
@role_required("admin")
def unenroll(course_id, student_id):
    course_service.unenroll_student(get_db(), course_id, student_id)
    flash("Student removed from the course.", "info")
    return redirect(url_for("courses.detail", course_id=course_id))
