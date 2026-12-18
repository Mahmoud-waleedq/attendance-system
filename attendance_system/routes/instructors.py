"""Instructor management (admin only)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from database.db import get_db
from services import course_service, department_service, instructor_service
from utils.decorators import role_required
from utils.validators import ValidationError, int_or_none

bp = Blueprint("instructors", __name__, url_prefix="/instructors")


@bp.route("/")
@role_required("admin")
def list_instructors():
    db = get_db()
    filters = {"q": request.args.get("q", "").strip(), "department_id": int_or_none(request.args.get("department_id"))}
    return render_template("instructors/list.html", instructors=instructor_service.list_instructors(db, **filters),
                           filters=filters, departments=department_service.list_departments(db))


@bp.route("/<int:instructor_id>")
@role_required("admin")
def detail(instructor_id):
    db = get_db()
    instructor = instructor_service.get_instructor(db, instructor_id)
    if instructor is None:
        abort(404)
    return render_template("instructors/detail.html", instructor=instructor,
                           courses=course_service.list_courses(db, instructor_id=instructor_id))


def _form_page(db, instructor=None, errors=None, form=None):
    return render_template("instructors/form.html", instructor=instructor, errors=errors or {},
                           form=form or {}, departments=department_service.list_departments(db))


@bp.route("/new", methods=["GET", "POST"])
@role_required("admin")
def create():
    db = get_db()
    if request.method == "POST":
        try:
            instructor_service.create_instructor(db, request.form)
            flash("Instructor added successfully.", "success")
            return redirect(url_for("instructors.list_instructors"))
        except ValidationError as exc:
            return _form_page(db, errors=exc.errors, form=request.form)
    return _form_page(db)


@bp.route("/<int:instructor_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit(instructor_id):
    db = get_db()
    instructor = instructor_service.get_instructor(db, instructor_id)
    if instructor is None:
        abort(404)
    if request.method == "POST":
        try:
            instructor_service.update_instructor(db, instructor_id, request.form)
            flash("Instructor updated.", "success")
            return redirect(url_for("instructors.detail", instructor_id=instructor_id))
        except ValidationError as exc:
            return _form_page(db, instructor, exc.errors, request.form)
    return _form_page(db, instructor)


@bp.route("/<int:instructor_id>/delete", methods=["POST"])
@role_required("admin")
def delete(instructor_id):
    try:
        instructor_service.delete_instructor(get_db(), instructor_id)
        flash("Instructor deleted.", "info")
    except ValidationError as exc:
        flash(exc.errors["_"], "danger")
    return redirect(url_for("instructors.list_instructors"))
