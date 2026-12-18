# Student Attendance Management System

A web application (Python · Flask · SQLite) for managing students, instructors, courses, class sessions and attendance, with reports that flag students at risk.
Built for the *Python Course Project – 2nd – 2627* specification.

## Quick start

```bash
pip install -r requirements.txt      # installs Flask only
python app.py                         # open http://127.0.0.1:5000
```
The submitted `attendance.db` already contains sample data. To rebuild it from scratch:
```bash
python -m database.seed --reset
```
Run the tests (32 end-to-end/unit tests):
```bash
python -m unittest discover -s tests -v
```

## Default test accounts

| Role | Username | Password | Can do |
|---|---|---|---|
| **Admin** | `admin` | `Admin@123` | Everything: students, instructors, courses, enrollment, sessions, attendance, reports, user accounts, departments |
| **Instructor** | `instructor1` … `instructor8` | `Instructor@123` | Own courses only: sessions, take attendance, own students, reports for own courses |
| **Student** | `student1` … `student60` | `Student@123` | Own dashboard, own courses, own attendance history |

Try `student9` (a low-attendance student) to see the at-risk warning, and `student17` / `student44` (suspended, no enrollments).

## Features
* Secure login (salted scrypt hashes), CSRF protection, session timeout, role- and row-level access control
* Students / instructors / courses / departments — full CRUD with validation and friendly error messages
* Search + multiple filters on every list (students, instructors, courses, sessions, my attendance, reports)
* Weekly timetable per course; **auto-generate sessions** for a date range
* **Attendance sheet**: Present / Late / Absent / Excused + notes, mark-all buttons, live counters, safe re-editing
* **Reports & Statistics**: course summary, student attendance + at-risk list, monthly trend, weekday absence pattern; filters; CSV export; print
* Three role-specific dashboards

Attendance rate = (present + late) ÷ (present + late + absent); excused absences are not counted against the student. At-risk threshold: 75 % (`config.py`).

## Project structure
```
app.py                  App factory & entry point
config.py               Settings (secret key, DB path, at-risk threshold)
attendance.db           SQLite database with sample data
database/               schema.sql · db.py (connections) · seed.py (sample data)
services/               Business logic + all SQL (auth, students, instructors, courses,
                        sessions, attendance, reports, departments)
routes/                 Flask blueprints (HTTP, permissions, forms)
utils/                  validators · decorators (access control) · CSV export · access helpers
templates/  static/     Jinja pages, CSS, JS
tests/test_app.py       Automated tests
docs/                   ERD.png · make_erd.py · Project_Documentation.docx
PROJECT_ANALYSIS.md     Requirements analysis & plan
```

## Where to look (for explaining the code)
| Topic | File |
|---|---|
| Password hashing & login | `services/auth_service.py` |
| Role checks | `utils/decorators.py`, `utils/access.py` |
| Attendance upsert (`ON CONFLICT`) | `services/attendance_service.py` |
| Report SQL (GROUP BY / aggregates) | `services/report_service.py` |
| Session generation from timetable | `services/session_service.py` |
| Table definitions & constraints | `database/schema.sql` |

## Notes
* Set the `SECRET_KEY` environment variable for any real deployment.
* The demo-credentials box on the login page is for evaluators; remove it in production.
