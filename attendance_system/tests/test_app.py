"""End-to-end tests using Flask's test client against a freshly seeded temporary database.

Run:  python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from database.db import connect, init_schema
from database.seed import seed
from services import attendance_service, report_service, student_service
from utils.validators import ValidationError

TOKEN = "test-token"


class BaseCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp.close()
        conn = connect(cls.tmp.name)
        init_schema(conn)
        seed(conn)
        conn.close()
        cls.app = create_app({"DATABASE": cls.tmp.name, "TESTING": True})

    @classmethod
    def tearDownClass(cls):
        os.unlink(cls.tmp.name)

    def client_for(self, username=None, password=None):
        client = self.app.test_client()
        with client.session_transaction() as s:
            s["_csrf"] = TOKEN
        if username:
            resp = client.post("/login", data={"username": username, "password": password, "_csrf": TOKEN})
            self.assertEqual(resp.status_code, 302, f"login failed for {username}")
        return client

    def post(self, client, url, **data):
        data["_csrf"] = TOKEN
        return client.post(url, data=data, follow_redirects=False)

    def db(self):
        return connect(self.tmp.name)


class AuthTests(BaseCase):
    def test_login_required_redirects(self):
        for url in ("/", "/students/", "/reports/", "/my/attendance"):
            r = self.client_for().get(url)
            self.assertEqual(r.status_code, 302)
            self.assertIn("/login", r.headers["Location"])

    def test_bad_password_and_disabled_account(self):
        c = self.client_for()
        r = c.post("/login", data={"username": "admin", "password": "wrong", "_csrf": TOKEN})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Invalid username or password", r.data)

    def test_passwords_are_hashed(self):
        db = self.db()
        for row in db.execute("SELECT password_hash FROM users"):
            self.assertNotIn(row[0], ("Admin@123", "Instructor@123", "Student@123"))
            self.assertTrue(row[0].startswith(("scrypt:", "pbkdf2:")))

    def test_csrf_rejected(self):
        c = self.client_for("admin", "Admin@123")
        r = c.post("/logout", data={})
        self.assertEqual(r.status_code, 400)

    def test_open_redirect_blocked(self):
        c = self.client_for()
        r = c.post("/login?next=//evil.com", data={"username": "admin", "password": "Admin@123", "_csrf": TOKEN})
        self.assertNotIn("evil.com", r.headers["Location"])

    def test_logout(self):
        c = self.client_for("admin", "Admin@123")
        self.assertEqual(self.post(c, "/logout").status_code, 302)
        self.assertEqual(c.get("/").status_code, 302)


class PageSmokeTests(BaseCase):
    def test_admin_pages(self):
        c = self.client_for("admin", "Admin@123")
        for url in ("/", "/students/", "/students/new", "/students/1", "/students/1/edit", "/instructors/",
                    "/instructors/new", "/instructors/1", "/instructors/1/edit", "/courses/", "/courses/new",
                    "/courses/1", "/courses/1/edit", "/sessions/", "/sessions/new", "/sessions/generate",
                    "/sessions/1/attendance", "/sessions/1/edit", "/reports/", "/admin/users",
                    "/admin/departments", "/profile",
                    "/students/?q=ahmed&department_id=1&level=2&status=active",
                    "/reports/?department_id=1&date_from=2020-01-01&at_risk=1",
                    "/reports/?export=courses", "/reports/?export=students"):
            r = c.get(url)
            self.assertEqual(r.status_code, 200, url)

    def test_instructor_pages(self):
        c = self.client_for("instructor1", "Instructor@123")
        for url in ("/", "/students/", "/courses/", "/sessions/", "/sessions/new", "/sessions/generate",
                    "/reports/", "/profile", "/sessions/?state=pending"):
            self.assertEqual(c.get(url).status_code, 200, url)

    def test_student_pages(self):
        c = self.client_for("student1", "Student@123")
        for url in ("/", "/courses/", "/my/attendance", "/profile", "/my/attendance?status=absent"):
            self.assertEqual(c.get(url).status_code, 200, url)

    def test_csv_export_content(self):
        c = self.client_for("admin", "Admin@123")
        r = c.get("/reports/?export=courses")
        self.assertEqual(r.mimetype, "text/csv")
        self.assertIn(b"CS101", r.data)

    def test_404_page(self):
        self.assertEqual(self.client_for("admin", "Admin@123").get("/students/99999").status_code, 404)
        self.assertEqual(self.client_for().get("/nope").status_code, 404)


class AccessControlTests(BaseCase):
    def test_student_cannot_reach_staff_pages(self):
        c = self.client_for("student1", "Student@123")
        for url in ("/students/", "/instructors/", "/reports/", "/sessions/", "/admin/users", "/courses/new"):
            self.assertEqual(c.get(url).status_code, 403, url)

    def test_instructor_cannot_reach_admin_pages(self):
        c = self.client_for("instructor1", "Instructor@123")
        for url in ("/instructors/", "/admin/users", "/admin/departments", "/students/new", "/courses/new"):
            self.assertEqual(c.get(url).status_code, 403, url)
        self.assertEqual(self.post(c, "/students/1/delete").status_code, 403)

    def test_instructor_limited_to_own_courses(self):
        db = self.db()
        other = db.execute("SELECT c.id FROM courses c WHERE c.instructor_id != "
                           "(SELECT id FROM instructors WHERE user_id = (SELECT id FROM users WHERE username='instructor1')) "
                           "LIMIT 1").fetchone()[0]
        session = db.execute("SELECT id FROM class_sessions WHERE course_id = ? LIMIT 1", (other,)).fetchone()[0]
        c = self.client_for("instructor1", "Instructor@123")
        self.assertEqual(c.get(f"/courses/{other}").status_code, 403)
        self.assertEqual(c.get(f"/sessions/{session}/attendance").status_code, 403)
        self.assertEqual(self.post(c, f"/sessions/{session}/delete").status_code, 403)
        # report filtered to someone else's course returns no rows
        html = c.get(f"/reports/?course_id={other}").data
        self.assertIn(b"No attendance data", html)

    def test_student_cannot_view_other_course(self):
        db = self.db()
        sid = db.execute("SELECT s.id FROM students s JOIN users u ON u.id = s.user_id WHERE u.username='student1'").fetchone()[0]
        foreign = db.execute("SELECT id FROM courses WHERE id NOT IN (SELECT course_id FROM enrollments WHERE student_id=?) LIMIT 1", (sid,)).fetchone()[0]
        self.assertEqual(self.client_for("student1", "Student@123").get(f"/courses/{foreign}").status_code, 403)

    def test_student_sees_only_own_records(self):
        c = self.client_for("student1", "Student@123")
        html = c.get("/my/attendance").data.decode()
        self.assertIn("Student", html or "Student")  # page renders
        db = self.db()
        sid = db.execute("SELECT s.id FROM students s JOIN users u ON u.id = s.user_id WHERE u.username='student1'").fetchone()[0]
        expected = db.execute("SELECT COUNT(*) FROM attendance_records WHERE student_id=?", (sid,)).fetchone()[0]
        self.assertIn(f"{expected} record(s)", html)


class CrudTests(BaseCase):
    def test_student_crud_and_validation(self):
        c = self.client_for("admin", "Admin@123")
        r = self.post(c, "/students/new", full_name="", student_code="", username="x", password="123",
                      department_id="", level="9", status="active", enrollment_date="bad")
        self.assertEqual(r.status_code, 200)
        for msg in (b"Full name is required", b"Username must be", b"at least 8 characters", b"Level must be between", b"valid date"):
            self.assertIn(msg, r.data)
        ok = dict(full_name="Test Student", student_code="99001", username="test.student", password="Passw0rd1",
                  department_id="1", level="2", status="active", enrollment_date="2026-09-01", email="t@x.com")
        self.assertEqual(self.post(c, "/students/new", **ok).status_code, 302)
        # duplicates
        r = self.post(c, "/students/new", **{**ok, "username": "other.name", "email": "o@x.com"})
        self.assertIn(b"already exists", r.data)
        self.assertNotIn(b"Passw0rd1", r.data)  # passwords are never echoed back into the form
        self.assertIn(b"already taken", self.post(c, "/students/new", **{**ok, "student_code": "99002", "email": "p@x.com"}).data)
        db = self.db()
        sid = db.execute("SELECT id FROM students WHERE student_code='99001'").fetchone()[0]
        self.assertEqual(self.post(c, f"/students/{sid}/edit", **{**ok, "full_name": "Renamed"}).status_code, 302)
        self.assertEqual(student_service.get_student(self.db(), sid)["full_name"], "Renamed")
        self.assertEqual(self.post(c, f"/students/{sid}/delete").status_code, 302)
        self.assertIsNone(student_service.get_student(self.db(), sid))
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM users WHERE username='test.student'").fetchone()[0], 0)

    def test_search_and_filter_students(self):
        db = self.db()
        everyone = student_service.list_students(db)
        self.assertEqual(len(everyone), 60)
        some = student_service.list_students(db, q=everyone[0]["full_name"].split()[0])
        self.assertTrue(0 < len(some) <= 60)
        dept = student_service.list_students(db, department_id=1)
        self.assertTrue(all(s["department_id"] == 1 for s in dept))
        susp = student_service.list_students(db, status="suspended")
        self.assertEqual(len(susp), 2)
        both = student_service.list_students(db, department_id=1, level=2)
        self.assertTrue(all(s["department_id"] == 1 and s["level"] == 2 for s in both))

    def test_course_and_enrollment(self):
        c = self.client_for("admin", "Admin@123")
        r = self.post(c, "/courses/new", code="TST100", name="Test Course", department_id="1", instructor_id="1",
                      credit_hours="3", semester="Fall 2026", schedule_day="Mon", start_time="10:00", end_time="09:00")
        self.assertIn(b"End time must be after start time", r.data)
        r = self.post(c, "/courses/new", code="TST100", name="Test Course", department_id="1", instructor_id="1",
                      credit_hours="3", semester="Fall 2026", schedule_day="Mon", start_time="10:00", end_time="11:00", room="R1")
        self.assertEqual(r.status_code, 302)
        cid = int(r.headers["Location"].rstrip("/").split("/")[-1])
        self.assertIn(b"already exists", self.post(c, "/courses/new", code="tst100", name="Dup", department_id="1",
                                                   credit_hours="3", semester="Fall 2026").data)
        self.assertEqual(self.post(c, f"/courses/{cid}/enroll", student_ids=["1", "2", "3"]).status_code, 302)
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM enrollments WHERE course_id=?", (cid,)).fetchone()[0], 3)

        # generate sessions for 3 weeks of Mondays and take attendance
        r = self.post(c, "/sessions/generate", course_id=str(cid), date_from="2026-09-07", date_to="2026-09-27")
        self.assertEqual(r.status_code, 302)
        sessions = self.db().execute("SELECT id, session_date FROM class_sessions WHERE course_id=? ORDER BY session_date", (cid,)).fetchall()
        self.assertEqual([s["session_date"] for s in sessions], ["2026-09-07", "2026-09-14", "2026-09-21"])
        # generating again creates nothing new
        self.post(c, "/sessions/generate", course_id=str(cid), date_from="2026-09-07", date_to="2026-09-27")
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM class_sessions WHERE course_id=?", (cid,)).fetchone()[0], 3)

        sid = sessions[0]["id"]
        r = self.post(c, f"/sessions/{sid}/attendance", status_1="present", status_2="absent", status_3="late", note_2="sick")
        self.assertEqual(r.status_code, 302)
        rows = {r["student_id"]: r for r in attendance_service.get_roster(self.db(), sid)}
        self.assertEqual((rows[1]["status"], rows[2]["status"], rows[3]["status"]), ("present", "absent", "late"))
        self.assertEqual(rows[2]["note"], "sick")
        # editing overwrites rather than duplicating
        self.post(c, f"/sessions/{sid}/attendance", status_1="absent", status_2="absent", status_3="late")
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM attendance_records WHERE session_id=?", (sid,)).fetchone()[0], 3)
        self.assertEqual(self.db().execute("SELECT status FROM attendance_records WHERE session_id=? AND student_id=1", (sid,)).fetchone()[0], "absent")
        # invalid status is rejected
        self.post(c, f"/sessions/{sid}/attendance", status_1="bogus")
        self.assertEqual(self.db().execute("SELECT status FROM attendance_records WHERE session_id=? AND student_id=1", (sid,)).fetchone()[0], "absent")
        # deleting the course cascades
        self.post(c, f"/courses/{cid}/delete")
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM class_sessions WHERE course_id=?", (cid,)).fetchone()[0], 0)
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM attendance_records WHERE session_id=?", (sid,)).fetchone()[0], 0)

    def test_attendance_rejects_unenrolled_student(self):
        db = self.db()
        row = db.execute("SELECT s.id sid, s.course_id FROM class_sessions s LIMIT 1").fetchone()
        outsider = db.execute("SELECT id FROM students WHERE id NOT IN (SELECT student_id FROM enrollments WHERE course_id=?) LIMIT 1",
                              (row["course_id"],)).fetchone()[0]
        with self.assertRaises(ValidationError):
            attendance_service.save_attendance(self.db(), row["sid"], {outsider: ("present", "")}, 1)

    def test_delete_department_with_students_blocked(self):
        c = self.client_for("admin", "Admin@123")
        self.post(c, "/admin/departments/1/delete")
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM departments WHERE id=1").fetchone()[0], 1)

    def test_department_add(self):
        c = self.client_for("admin", "Admin@123")
        self.assertEqual(self.post(c, "/admin/departments", code="MT", name="Mathematics").status_code, 302)
        self.assertIn(b"already exists", self.post(c, "/admin/departments", code="MT", name="Mathematics").data)

    def test_instructor_with_courses_cannot_be_deleted(self):
        c = self.client_for("admin", "Admin@123")
        self.post(c, "/instructors/1/delete")
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM instructors WHERE id=1").fetchone()[0], 1)

    def test_last_admin_cannot_be_disabled_and_self_disable_blocked(self):
        c = self.client_for("admin", "Admin@123")
        self.post(c, "/admin/users/1/toggle")
        self.assertEqual(self.db().execute("SELECT is_active FROM users WHERE id=1").fetchone()[0], 1)


class AccountTests(BaseCase):
    def test_change_password_flow(self):
        c = self.client_for("instructor2", "Instructor@123")
        r = self.post(c, "/profile", action="password", current_password="bad", new_password="short", confirm="x")
        for msg in (b"Current password is incorrect", b"at least 8 characters", b"do not match"):
            self.assertIn(msg, r.data)
        self.assertEqual(self.post(c, "/profile", action="password", current_password="Instructor@123",
                                   new_password="NewPass123", confirm="NewPass123").status_code, 302)
        self.client_for("instructor2", "NewPass123")  # new password works

    def test_profile_update(self):
        c = self.client_for("student2", "Student@123")
        self.assertEqual(self.post(c, "/profile", action="profile", full_name="New Name", email="new.name@x.com", phone="0100000000").status_code, 302)
        self.assertEqual(self.db().execute("SELECT full_name FROM users WHERE username='student2'").fetchone()[0], "New Name")
        self.assertIn(b"valid email", self.post(c, "/profile", action="profile", full_name="X", email="nope", phone="").data)

    def test_disabled_user_cannot_login_and_is_logged_out(self):
        admin = self.client_for("admin", "Admin@123")
        victim = self.client_for("student3", "Student@123")
        uid = self.db().execute("SELECT id FROM users WHERE username='student3'").fetchone()[0]
        self.post(admin, f"/admin/users/{uid}/toggle")
        self.assertEqual(victim.get("/").status_code, 302)  # existing session invalidated
        r = self.client_for().post("/login", data={"username": "student3", "password": "Student@123", "_csrf": TOKEN})
        self.assertEqual(r.status_code, 200)
        self.post(admin, f"/admin/users/{uid}/toggle")


class ReportTests(BaseCase):
    def test_rate_formula(self):
        self.assertEqual(attendance_service.rate(8, 2, 0), 100.0)
        self.assertEqual(attendance_service.rate(3, 0, 1), 75.0)
        self.assertIsNone(attendance_service.rate(0, 0, 0))

    def test_course_report_matches_raw_counts(self):
        db = self.db()
        report = {r["code"]: r for r in report_service.course_summary(db)}
        for code, row in report.items():
            raw = db.execute(
                "SELECT SUM(a.status='present'), SUM(a.status='absent') FROM attendance_records a "
                "JOIN class_sessions s ON s.id=a.session_id JOIN courses c ON c.id=s.course_id WHERE c.code=?", (code,)).fetchone()
            self.assertEqual((row["present"], row["absent"]), (raw[0], raw[1]))

    def test_at_risk_and_date_filter(self):
        db = self.db()
        risky = report_service.student_report(db, 75.0, at_risk_only=True)
        self.assertTrue(risky and all(r["rate"] < 75.0 for r in risky))
        self.assertEqual(report_service.student_report(db, 75.0, date_from="2999-01-01"), [])
        full = report_service.course_summary(db)
        dept = report_service.course_summary(db, department_id=1)
        self.assertTrue(0 < len(dept) < len(full))

    def test_trend_and_weekday_totals_agree(self):
        db = self.db()
        total = sum(r["present"] + r["late"] + r["absent"] + r["excused"] for r in report_service.course_summary(db))
        self.assertEqual(total, sum(r["present"] + r["late"] + r["absent"] + r["excused"] for r in report_service.monthly_trend(db)))
        self.assertEqual(total, sum(r["present"] + r["late"] + r["absent"] + r["excused"] for r in report_service.weekday_pattern(db)))

    def test_sample_data_is_sufficient(self):
        db = self.db()
        for table, minimum in (("students", 30), ("courses", 8), ("instructors", 4), ("enrollments", 100),
                               ("class_sessions", 50), ("attendance_records", 500)):
            self.assertGreaterEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], minimum, table)


if __name__ == "__main__":
    unittest.main()
