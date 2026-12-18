"""Role-specific dashboards and the profile page."""
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for

from database.db import get_db
from services import (attendance_service, auth_service, course_service, report_service,
                      session_service)
from utils.decorators import login_required
from utils.validators import ValidationError, optional_email, optional_phone, required

bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def dashboard():
    db, role = get_db(), g.user["role"]
    threshold = current_app.config["AT_RISK_THRESHOLD"]
    if role == "admin":
        stats = report_service.dashboard_stats(db, threshold)
        by_course = sorted(report_service.course_summary(db), key=lambda r: (r["rate"] is None, r["rate"] or 0))
        return render_template("dashboard_admin.html", stats=stats, by_course=by_course[:5])
    if role == "instructor":
        iid = g.instructor["id"]
        stats = report_service.dashboard_stats(db, threshold, instructor_id=iid)
        today_sessions = session_service.list_sessions(db, instructor_id=iid, date_from=_today(), date_to=_today())
        pending = session_service.list_sessions(db, instructor_id=iid, state="pending")
        courses = course_service.list_courses(db, instructor_id=iid)
        return render_template("dashboard_instructor.html", stats=stats, today_sessions=today_sessions,
                               pending=pending[:6], courses=courses)
    # student
    sid = g.student["id"]
    summary = attendance_service.student_course_summary(db, sid)
    totals = report_service.status_totals(summary)
    upcoming = session_service.list_sessions(db, student_id=sid, state="upcoming")
    upcoming = sorted(upcoming, key=lambda s: (s["session_date"], s["start_time"]))[:5]
    return render_template("dashboard_student.html", summary=summary, totals=totals, upcoming=upcoming)


def _today():
    from datetime import date
    return date.today().isoformat()


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db, errors = get_db(), {}
    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "profile":
                e = {}
                name = required(request.form, "full_name", "Full name", e)
                email = optional_email(request.form, "email", e)
                phone = optional_phone(request.form, "phone", e)
                if e:
                    raise ValidationError(e)
                auth_service.update_profile(db, g.user["id"], name, email, phone)
                flash("Profile updated.", "success")
            elif action == "password":
                auth_service.change_password(
                    db, g.user["id"], request.form.get("current_password", ""),
                    request.form.get("new_password", ""), request.form.get("confirm", ""),
                    current_app.config["MIN_PASSWORD_LENGTH"],
                )
                flash("Password changed successfully.", "success")
            return redirect(url_for("main.profile"))
        except ValidationError as exc:
            errors = exc.errors
            errors["_action"] = action
    from services import instructor_service, student_service
    detail = (student_service.get_by_user(db, g.user["id"]) if g.user["role"] == "student"
              else instructor_service.get_by_user(db, g.user["id"]) if g.user["role"] == "instructor" else None)
    return render_template("profile.html", errors=errors, detail=detail,
                           user=db.execute("SELECT * FROM users WHERE id = ?", (g.user["id"],)).fetchone())
