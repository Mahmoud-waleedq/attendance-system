# PROJECT_ANALYSIS — Student Attendance Management System

## 1. What was in the project folder

| Item | Finding |
|---|---|
| `Python_Course_Project_Specifications___Requirement_261202_182057.pdf` | The only file. 11-page specification for the *Python Course Project – 2nd – 2627*. It is the **source of truth**. |
| Existing source code / database / images / Word files | **None.** This is a from-scratch build. |

The spec lists *Student Attendance Management System* as suggested idea **#5** (Education and Learning): *"Record attendance, manage student groups and sessions, and generate attendance summaries and absence reports."*

## 2. Requirements extracted from the specification

### Mandatory
| # | Requirement (spec §) | How it is met |
|---|---|---|
| 1 | At least **4 core features**, fully working (§3) | Student mgmt · Course/instructor/enrollment mgmt · Session scheduling · Attendance taking · Reports (+ auth, dashboards) |
| 2 | **GUI**, not CLI (§4.1) | Web GUI (Flask + Jinja templates + CSS), runs in any browser |
| 3 | **Database**, ≥3 related tables, meaningful PK/FK (§4.2) | SQLite, **8 tables**, all with PKs, 12 FKs, UNIQUE/CHECK constraints (see §5) |
| 4 | Data management / CRUD where relevant (§4.3) | Full CRUD for students, instructors, courses, sessions, departments; attendance upsert; enroll/unenroll |
| 5 | **Search + ≥1 extra filter**, results update (§4.4) | Every list screen has search + several filters (e.g. students: text, department, level, status) |
| 6 | Separate **Reports & Statistics** screen, ≥2 analyses from the DB, summarised not raw (§4.5) | `/reports` — **4 reports** (course summary, student/at-risk, monthly trend, weekday pattern) + CSV export |
| 7 | **Login**, ≥2 roles with different permissions (§4.6) | 3 roles: admin, instructor, student |
| 8 | Default test account per role, documented (§4.6) | `admin`, `instructor1`, `student1` (+ more) — listed in README and documentation |
| 9 | Passwords **hashed**, never plain text (§4.6) | Werkzeug salted **scrypt** hashes |
| 10 | **Modular** multi-file structure, DB code separate from UI (§4.8) | `database/`, `services/`, `routes/`, `utils/`, `templates/` |
| 11 | Clear naming + comments (§4.9) | Docstrings/comments on non-obvious logic |
| 12 | **Sample data**, realistic, enough for search & reports (§7) | `attendance.db` ships with 69 users, 60 students, 12 courses, 146 sessions, about 2,500 attendance records |
| 13 | **AI usage documented** (§6) | Section in `docs/Project_Documentation.docx` |
| 14 | Deliverables: code+DB, **ERD**, **documentation (PDF/Word)**, **2–3 min demo video** (§10) | See §7 below |

### Recommended / preferred (implemented where they add value)
Validation & friendly errors ✔ · OOP — *not used* (service modules of functions chosen deliberately; allowed by §4.9) · Export to CSV ✔ · User account management ✔ (enable/disable, reset password) · Charts ✔ (CSS bar charts, no extra library) · Import CSV ✘ (not needed for this domain) · Version control — `.gitignore` provided.

## 3. Main features

* **Authentication & roles** — login/logout, session timeout, CSRF tokens, role + row-level access (an instructor can only touch *their own* courses), profile editing, change password, admin password reset, enable/disable accounts.
* **Admin** — dashboard KPIs; CRUD for students, instructors, courses, departments; enroll/unenroll students; see/modify any session; all reports; user accounts.
* **Instructor** — dashboard (today's sessions, pending attendance, at-risk students); own courses; create/edit/generate sessions; take/edit attendance; own students; reports limited to own courses.
* **Student** — dashboard with per-course rate, low-attendance warning, upcoming classes; full filterable attendance history; profile.
* **Attendance** — one-screen roll sheet: Present / Late / Absent / Excused + note, "mark everyone" shortcuts, live counters, upsert (re-saving edits instead of duplicating).
* **Schedules** — each course has a weekly slot; sessions can be generated automatically for a date range.
* **Reports** — filters (department, course, date range, at-risk only); CSV export; print view.

**Business rule (documented in the UI):** attendance rate = (present + late) ÷ (present + late + absent). Excused absences are excluded from the denominator. A student is "at risk" below **75 %** (`AT_RISK_THRESHOLD` in `config.py`).

## 4. System architecture

```
Browser ──► routes/ (Flask blueprints: HTTP, permissions, form handling)
               │
               ▼
           services/ (business logic + ALL SQL; framework-free, unit-testable)
               │
               ▼
           database/ (SQLite connection, schema.sql, seed.py)
templates/ + static/ (Jinja HTML, CSS, small JS)      utils/ (validators, decorators, CSV export, access helpers)
```
* **Python's role** (spec §2): everything except presentation — routing, authentication, validation, hashing, SQL aggregation, report logic, seeding, CSV export, tests, ERD generation.
* **Why Flask/web instead of Tkinter:** the spec allows any application type. The build environment had no Tkinter, so a desktop GUI could not have been run or tested. A web GUI was fully executed, tested and screenshotted. It also needs only one dependency (`Flask`).

## 5. Database design (SQLite)

| Table | Purpose | Key relationships |
|---|---|---|
| `departments` | Academic departments | parent of students, instructors, courses |
| `users` | Login accounts, role, hashed password | 1–1 with `students` / `instructors` |
| `instructors` | Staff profile | FK → users, departments |
| `students` | Student profile (code, level, status) | FK → users, departments |
| `courses` | Course + weekly slot | FK → departments, instructors |
| `enrollments` | Student ↔ Course (many-to-many) | FK → students, courses; UNIQUE pair |
| `class_sessions` | A dated meeting of a course | FK → courses; UNIQUE(course, date, start) |
| `attendance_records` | One mark per student per session | FK → class_sessions, students, users(marked_by); UNIQUE(session, student) |

No filler tables: each exists because the domain needs it (`enrollments` resolves a many-to-many; `departments` powers filters and reports). Foreign-key enforcement is on (`PRAGMA foreign_keys = ON`); deletes cascade where the child has no meaning without the parent (e.g. deleting a student removes their enrollments and marks) and are **restricted** where they would orphan data (a department with students, an instructor with courses).

## 6. Technologies

Python 3.10+ · Flask 3 (Jinja2, Werkzeug) · SQLite (`sqlite3` standard library) · HTML/CSS/vanilla JS (no CDN, works offline) · `unittest` · matplotlib *(only to regenerate the ERD image; not needed to run the app)*.

## 7. Implementation plan & status

| Step | Status |
|---|---|
| 1. Analyse spec, record gaps (this file) | Done |
| 2. Schema + seed data | Done |
| 3. Service layer (auth, students, instructors, courses, sessions, attendance, reports) | Done |
| 4. Routes, role checks, CSRF | Done |
| 5. Templates / styling / JS | Done |
| 6. Automated tests — **32 tests, all passing** | Done |
| 7. Visual check of every role in a real browser | Done |
| 8. ERD image | Done (`docs/ERD.png`) |
| 9. Documentation (Word) | Done — **team fields need filling in** |
| 10. 2–3 minute demo video | **Not possible for me to produce — team must record** |

## 8. Missing information, conflicts and limitations found

1. **Team details are unknown** — project title is set, but team member names, Edu IDs, section number, role split and the AI-usage specifics are **placeholders** in the documentation that the team must complete honestly (§10 requires them).
2. **Spec numbering jumps from §7 to §9** — there is no §8 in the PDF. Nothing appears to be missing from the content around it, but check with your instructor whether a section was dropped.
3. **Request text was cut off** — the Student Management bullet list ended at "Organize…". Implemented as: add/edit/delete/view, student ID management, academic details, search and filter. If something else was intended after "Organize", tell me.
4. **Demo video** (§10 item 4) cannot be generated here.
5. **Spec §6 (AI policy)** — every team member must be able to explain the code. The README section "Where to look" points to the key files to help.
6. **Security notes:** `SECRET_KEY` has a development default; set the `SECRET_KEY` environment variable for any real deployment. No login rate-limiting is implemented. The demo credentials are shown on the login page for evaluators; remove that box before real use.
