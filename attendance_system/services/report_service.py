"""Reports & statistics. Every report is aggregated in SQL from the database.

Common filters (all optional):
    department_id  - course's department
    course_id      - a single course
    instructor_id  - restrict to one instructor's courses (used to scope instructor accounts)
    date_from/date_to - session date range (ISO strings)
"""
from datetime import date

from services.attendance_service import rate


def _filters(department_id=None, course_id=None, instructor_id=None, date_from=None, date_to=None):
    """Build a WHERE fragment + params that reference alias c (courses) and s (class_sessions)."""
    where, params = [], {}
    if department_id:
        where.append("c.department_id = :dept")
        params["dept"] = department_id
    if course_id:
        where.append("c.id = :course")
        params["course"] = course_id
    if instructor_id:
        where.append("c.instructor_id = :instr")
        params["instr"] = instructor_id
    if date_from:
        where.append("s.session_date >= :dfrom")
        params["dfrom"] = date_from
    if date_to:
        where.append("s.session_date <= :dto")
        params["dto"] = date_to
    return (" AND " + " AND ".join(where)) if where else "", params


_COUNTS = """
    COALESCE(SUM(a.status = 'present'), 0) AS present,
    COALESCE(SUM(a.status = 'late'), 0)    AS late,
    COALESCE(SUM(a.status = 'absent'), 0)  AS absent,
    COALESCE(SUM(a.status = 'excused'), 0) AS excused
"""


def _with_rate(rows):
    out = []
    for r in rows:
        d = dict(r)
        d["rate"] = rate(d["present"], d["late"], d["absent"])
        out.append(d)
    return out


# ---- Report 1: attendance summary per course -----------------------------------------------

def course_summary(db, **filters):
    extra, params = _filters(**filters)
    rows = db.execute(
        f"""SELECT c.id, c.code, c.name, d.name AS department, u.full_name AS instructor,
                   (SELECT COUNT(*) FROM enrollments e WHERE e.course_id = c.id) AS enrolled,
                   COUNT(DISTINCT s.id) AS sessions_held,
                   {_COUNTS}
            FROM attendance_records a
            JOIN class_sessions s ON s.id = a.session_id
            JOIN courses c ON c.id = s.course_id
            JOIN departments d ON d.id = c.department_id
            LEFT JOIN instructors i ON i.id = c.instructor_id
            LEFT JOIN users u ON u.id = i.user_id
            WHERE 1=1 {extra}
            GROUP BY c.id ORDER BY c.code""",
        params,
    ).fetchall()
    return _with_rate(rows)


# ---- Report 2: student attendance & at-risk list --------------------------------------------

def student_report(db, threshold=75.0, at_risk_only=False, **filters):
    extra, params = _filters(**filters)
    rows = db.execute(
        f"""SELECT st.id, st.student_code, u.full_name, d.code AS department, st.level,
                   COUNT(a.id) AS records,
                   {_COUNTS}
            FROM attendance_records a
            JOIN class_sessions s ON s.id = a.session_id
            JOIN courses c ON c.id = s.course_id
            JOIN students st ON st.id = a.student_id
            JOIN users u ON u.id = st.user_id
            JOIN departments d ON d.id = st.department_id
            WHERE 1=1 {extra}
            GROUP BY st.id""",
        params,
    ).fetchall()
    result = _with_rate(rows)
    for r in result:
        r["at_risk"] = r["rate"] is not None and r["rate"] < threshold
    if at_risk_only:
        result = [r for r in result if r["at_risk"]]
    # Lowest attendance first; students with no countable records last
    result.sort(key=lambda r: (r["rate"] is None, r["rate"] if r["rate"] is not None else 0, r["full_name"]))
    return result


# ---- Report 3: monthly trend ----------------------------------------------------------------

def monthly_trend(db, **filters):
    extra, params = _filters(**filters)
    rows = db.execute(
        f"""SELECT strftime('%Y-%m', s.session_date) AS month,
                   COUNT(DISTINCT s.id) AS sessions_held,
                   {_COUNTS}
            FROM attendance_records a
            JOIN class_sessions s ON s.id = a.session_id
            JOIN courses c ON c.id = s.course_id
            WHERE 1=1 {extra}
            GROUP BY month ORDER BY month""",
        params,
    ).fetchall()
    return _with_rate(rows)


# ---- Report 4: absences by weekday ----------------------------------------------------------

_WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def weekday_pattern(db, **filters):
    extra, params = _filters(**filters)
    rows = db.execute(
        f"""SELECT CAST(strftime('%w', s.session_date) AS INTEGER) AS dow,
                   COUNT(DISTINCT s.id) AS sessions_held,
                   {_COUNTS}
            FROM attendance_records a
            JOIN class_sessions s ON s.id = a.session_id
            JOIN courses c ON c.id = s.course_id
            WHERE 1=1 {extra}
            GROUP BY dow ORDER BY dow""",
        params,
    ).fetchall()
    out = _with_rate(rows)
    for r in out:
        r["weekday"] = _WEEKDAYS[r["dow"]]
        total = r["present"] + r["late"] + r["absent"] + r["excused"]
        r["absence_pct"] = round(100.0 * r["absent"] / total, 1) if total else None
    return out


def status_totals(rows):
    """Aggregate present/late/absent/excused across report rows (for the distribution chart)."""
    totals = {k: sum(r[k] for r in rows) for k in ("present", "late", "absent", "excused")}
    totals["rate"] = rate(totals["present"], totals["late"], totals["absent"])
    totals["total"] = sum(totals[k] for k in ("present", "late", "absent", "excused"))
    return totals


# ---- Dashboard KPIs -------------------------------------------------------------------------

def dashboard_stats(db, threshold=75.0, instructor_id=None):
    """Headline numbers; when instructor_id is given everything is scoped to that instructor."""
    today = date.today().isoformat()
    if instructor_id:
        course_clause, p = "WHERE instructor_id = :instr", {"instr": instructor_id}
        students = db.execute(
            "SELECT COUNT(DISTINCT e.student_id) FROM enrollments e JOIN courses c ON c.id = e.course_id "
            "WHERE c.instructor_id = :instr", p).fetchone()[0]
    else:
        course_clause, p = "", {}
        students = db.execute("SELECT COUNT(*) FROM students WHERE status = 'active'").fetchone()[0]
    courses = db.execute(f"SELECT COUNT(*) FROM courses {course_clause}", p).fetchone()[0]
    sess_scope = "AND c.instructor_id = :instr" if instructor_id else ""
    sessions = db.execute(
        f"SELECT COUNT(*) FROM class_sessions s JOIN courses c ON c.id = s.course_id WHERE 1=1 {sess_scope}", p
    ).fetchone()[0]
    pending = db.execute(
        f"""SELECT COUNT(*) FROM class_sessions s JOIN courses c ON c.id = s.course_id
            WHERE s.session_date <= :today {sess_scope}
              AND NOT EXISTS (SELECT 1 FROM attendance_records a WHERE a.session_id = s.id)
              AND EXISTS (SELECT 1 FROM enrollments e WHERE e.course_id = s.course_id)""",
        {**p, "today": today},
    ).fetchone()[0]
    summary = status_totals(course_summary(db, instructor_id=instructor_id))
    at_risk = student_report(db, threshold, at_risk_only=True, instructor_id=instructor_id)
    stats = {"students": students, "courses": courses, "sessions": sessions,
             "pending_sessions": pending, "overall_rate": summary["rate"],
             "totals": summary, "at_risk_count": len(at_risk), "at_risk": at_risk[:5]}
    if not instructor_id:
        stats["instructors"] = db.execute("SELECT COUNT(*) FROM instructors").fetchone()[0]
    return stats
