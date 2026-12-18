"""Student self-service: own attendance history."""
from flask import Blueprint, g, render_template, request

from database.db import get_db
from services import attendance_service, report_service
from utils.decorators import role_required
from utils.validators import int_or_none

bp = Blueprint("portal", __name__, url_prefix="/my")


@bp.route("/attendance")
@role_required("student")
def my_attendance():
    db, sid = get_db(), g.student["id"]
    filters = {
        "course_id": int_or_none(request.args.get("course_id")),
        "status": request.args.get("status", ""),
        "date_from": request.args.get("date_from", "") or None,
        "date_to": request.args.get("date_to", "") or None,
    }
    summary = attendance_service.student_course_summary(db, sid)
    return render_template(
        "portal/my_attendance.html", records=attendance_service.student_records(db, sid, **filters),
        summary=summary, totals=report_service.status_totals(summary), filters=filters)
