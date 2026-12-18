"""Taking attendance and querying attendance history."""
from utils.validators import STATUSES, ValidationError


def get_roster(db, session_id):
    """Every student enrolled in the session's course, with any existing mark."""
    return db.execute(
        """SELECT st.id AS student_id, st.student_code, u.full_name,
                  a.status, a.note
           FROM class_sessions s
           JOIN enrollments e ON e.course_id = s.course_id
           JOIN students st ON st.id = e.student_id
           JOIN users u ON u.id = st.user_id
           LEFT JOIN attendance_records a ON a.session_id = s.id AND a.student_id = st.id
           WHERE s.id = ?
           ORDER BY u.full_name""",
        (session_id,),
    ).fetchall()


def save_attendance(db, session_id, marks, marked_by):
    """marks: {student_id: (status, note)}. Upserts one record per student."""
    roster_ids = {r["student_id"] for r in get_roster(db, session_id)}
    for student_id, (status, note) in marks.items():
        if student_id not in roster_ids:
            raise ValidationError({"_": "A student in the form is not enrolled in this course."})
        if status not in STATUSES:
            raise ValidationError({"_": f"Invalid status for student {student_id}."})
    for student_id, (status, note) in marks.items():
        db.execute(
            """INSERT INTO attendance_records (session_id, student_id, status, note, marked_by)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(session_id, student_id) DO UPDATE SET
                   status = excluded.status, note = excluded.note,
                   marked_by = excluded.marked_by, marked_at = datetime('now')""",
            (session_id, student_id, status, (note or "").strip()[:200] or None, marked_by),
        )
    db.commit()
    return len(marks)


def student_records(db, student_id, course_id=None, status="", date_from=None, date_to=None):
    sql = """SELECT a.status, a.note, s.session_date, s.start_time, s.end_time, s.topic,
                    c.code AS course_code, c.name AS course_name
             FROM attendance_records a
             JOIN class_sessions s ON s.id = a.session_id
             JOIN courses c ON c.id = s.course_id
             WHERE a.student_id = ?"""
    params = [student_id]
    if course_id:
        sql += " AND s.course_id = ?"
        params.append(course_id)
    if status:
        sql += " AND a.status = ?"
        params.append(status)
    if date_from:
        sql += " AND s.session_date >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND s.session_date <= ?"
        params.append(date_to)
    return db.execute(sql + " ORDER BY s.session_date DESC, s.start_time", params).fetchall()


def rate(present, late, absent):
    """Attendance rate (%) = (present + late) / (present + late + absent). Excused is excluded."""
    denominator = present + late + absent
    return round(100.0 * (present + late) / denominator, 1) if denominator else None


def student_course_summary(db, student_id):
    """Per-course attendance breakdown for one student."""
    rows = db.execute(
        """SELECT c.id AS course_id, c.code, c.name,
                  COALESCE(SUM(a.status = 'present'), 0) AS present,
                  COALESCE(SUM(a.status = 'late'), 0)    AS late,
                  COALESCE(SUM(a.status = 'absent'), 0)  AS absent,
                  COALESCE(SUM(a.status = 'excused'), 0) AS excused
           FROM enrollments e
           JOIN courses c ON c.id = e.course_id
           LEFT JOIN class_sessions s ON s.course_id = c.id
           LEFT JOIN attendance_records a ON a.session_id = s.id AND a.student_id = e.student_id
           WHERE e.student_id = ?
           GROUP BY c.id ORDER BY c.code""",
        (student_id,),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["rate"] = rate(d["present"], d["late"], d["absent"])
        out.append(d)
    return out
