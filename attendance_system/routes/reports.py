"""Reports & Statistics screen (admin + instructor; instructors see only their own courses)."""
from flask import Blueprint, current_app, render_template, request

from database.db import get_db
from services import course_service, department_service, report_service
from utils.access import instructor_scope
from utils.decorators import role_required
from utils.exports import csv_response
from utils.validators import int_or_none

bp = Blueprint("reports", __name__, url_prefix="/reports")


@bp.route("/")
@role_required("admin", "instructor")
def index():
    db = get_db()
    threshold = current_app.config["AT_RISK_THRESHOLD"]
    f = {
        "department_id": int_or_none(request.args.get("department_id")),
        "course_id": int_or_none(request.args.get("course_id")),
        "date_from": request.args.get("date_from", "") or None,
        "date_to": request.args.get("date_to", "") or None,
    }
    at_risk_only = request.args.get("at_risk") == "1"
    scope = instructor_scope()
    query = dict(f, instructor_id=scope)

    courses = report_service.course_summary(db, **query)
    students = report_service.student_report(db, threshold, at_risk_only, **query)

    export = request.args.get("export")
    if export == "courses":
        return csv_response("course_attendance_report.csv",
                            ["Code", "Course", "Department", "Instructor", "Enrolled", "Sessions marked",
                             "Present", "Late", "Absent", "Excused", "Attendance rate %"],
                            [(c["code"], c["name"], c["department"], c["instructor"], c["enrolled"],
                              c["sessions_held"], c["present"], c["late"], c["absent"], c["excused"], c["rate"])
                             for c in courses])
    if export == "students":
        return csv_response("student_attendance_report.csv",
                            ["Student ID", "Name", "Department", "Level", "Present", "Late", "Absent",
                             "Excused", "Attendance rate %", "At risk"],
                            [(s["student_code"], s["full_name"], s["department"], s["level"], s["present"],
                              s["late"], s["absent"], s["excused"], s["rate"], "Yes" if s["at_risk"] else "No")
                             for s in students])

    return render_template(
        "reports/index.html", f=f, at_risk_only=at_risk_only, threshold=threshold,
        courses=courses, students=students,
        totals=report_service.status_totals(courses),
        trend=report_service.monthly_trend(db, **query),
        weekdays=report_service.weekday_pattern(db, **query),
        departments=department_service.list_departments(db),
        course_options=course_service.list_courses(db, instructor_id=scope),
        query_string=request.query_string.decode(),
    )
