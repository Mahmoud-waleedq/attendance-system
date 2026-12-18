"""Class sessions and taking attendance (admin + the instructor who owns the course)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from database.db import get_db
from services import attendance_service, course_service, session_service
from utils.access import instructor_scope, require_course_access
from utils.decorators import role_required
from utils.validators import ValidationError, int_or_none

bp = Blueprint("sessions", __name__, url_prefix="/sessions")


def _my_courses(db):
    return course_service.list_courses(db, instructor_id=instructor_scope())


def _load_session(db, session_id):
    session = session_service.get_session(db, session_id)
    if session is None:
        abort(404)
    require_course_access(course_service.get_course(db, session["course_id"]))
    return session


@bp.route("/")
@role_required("admin", "instructor")
def list_sessions():
    db = get_db()
    filters = {
        "q": request.args.get("q", "").strip(),
        "course_id": int_or_none(request.args.get("course_id")),
        "state": request.args.get("state", ""),
        "date_from": request.args.get("date_from", ""),
        "date_to": request.args.get("date_to", ""),
    }
    sessions = session_service.list_sessions(db, instructor_id=instructor_scope(), **filters)
    return render_template("sessions/list.html", sessions=sessions, filters=filters, courses=_my_courses(db))


def _form_page(db, session=None, errors=None, form=None):
    return render_template("sessions/form.html", session=session, errors=errors or {}, form=form or {},
                           courses=_my_courses(db))


@bp.route("/new", methods=["GET", "POST"])
@role_required("admin", "instructor")
def create():
    db = get_db()
    if request.method == "POST":
        try:
            course_id = int_or_none(request.form.get("course_id"))
            if course_id:
                require_course_access(course_service.get_course(db, course_id))
            session_service.create_session(db, request.form)
            flash("Session created.", "success")
            return redirect(url_for("sessions.list_sessions"))
        except ValidationError as exc:
            return _form_page(db, errors=exc.errors, form=request.form)
    preset = {"course_id": request.args.get("course_id", "")}
    course = course_service.get_course(db, int_or_none(preset["course_id"])) if preset["course_id"] else None
    if course:
        preset.update(start_time=course["start_time"] or "", end_time=course["end_time"] or "", room=course["room"] or "")
    preset["session_date"] = request.args.get("session_date", "")
    return _form_page(db, form=preset)


@bp.route("/<int:session_id>/edit", methods=["GET", "POST"])
@role_required("admin", "instructor")
def edit(session_id):
    db = get_db()
    session = _load_session(db, session_id)
    if request.method == "POST":
        try:
            course_id = int_or_none(request.form.get("course_id"))
            if course_id:
                require_course_access(course_service.get_course(db, course_id))
            session_service.update_session(db, session_id, request.form)
            flash("Session updated.", "success")
            return redirect(url_for("sessions.list_sessions"))
        except ValidationError as exc:
            return _form_page(db, session, exc.errors, request.form)
    return _form_page(db, session)


@bp.route("/<int:session_id>/delete", methods=["POST"])
@role_required("admin", "instructor")
def delete(session_id):
    _load_session(get_db(), session_id)
    session_service.delete_session(get_db(), session_id)
    flash("Session deleted.", "info")
    return redirect(url_for("sessions.list_sessions"))


@bp.route("/generate", methods=["GET", "POST"])
@role_required("admin", "instructor")
def generate():
    db = get_db()
    errors = {}
    if request.method == "POST":
        course_id = int_or_none(request.form.get("course_id"))
        if not course_id:
            errors["course_id"] = "Choose a course."
        else:
            require_course_access(course_service.get_course(db, course_id))
            try:
                created = session_service.generate_weekly_sessions(
                    db, course_id, request.form.get("date_from"), request.form.get("date_to"))
                flash(f"{created} new session(s) generated from the course timetable.", "success")
                return redirect(url_for("sessions.list_sessions", course_id=course_id))
            except ValidationError as exc:
                errors = exc.errors
    return render_template("sessions/generate.html", courses=_my_courses(db), errors=errors, form=request.form)


@bp.route("/<int:session_id>/attendance", methods=["GET", "POST"])
@role_required("admin", "instructor")
def take_attendance(session_id):
    db = get_db()
    session = _load_session(db, session_id)
    roster = attendance_service.get_roster(db, session_id)
    if request.method == "POST":
        marks = {}
        for row in roster:
            sid = row["student_id"]
            status = request.form.get(f"status_{sid}")
            if status:
                marks[sid] = (status, request.form.get(f"note_{sid}", ""))
        try:
            if not marks:
                raise ValidationError({"_": "There are no students to mark."})
            attendance_service.save_attendance(db, session_id, marks, g.user["id"])
            flash(f"Attendance saved for {len(marks)} student(s).", "success")
            return redirect(url_for("sessions.list_sessions", course_id=session["course_id"]))
        except ValidationError as exc:
            flash(exc.errors.get("_", "Could not save attendance."), "danger")
    return render_template("sessions/attendance.html", session=session, roster=roster)
