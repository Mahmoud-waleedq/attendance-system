-- Student Attendance Management System - relational schema (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS departments (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    code    TEXT NOT NULL UNIQUE,
    name    TEXT NOT NULL UNIQUE
);

-- Every person who can log in. Role decides which screens/actions are available.
CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    role           TEXT NOT NULL CHECK (role IN ('admin', 'instructor', 'student')),
    full_name      TEXT NOT NULL,
    email          TEXT UNIQUE,
    phone          TEXT,
    is_active      INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    last_login     TEXT
);

CREATE TABLE IF NOT EXISTS instructors (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    department_id  INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    title          TEXT NOT NULL DEFAULT 'Lecturer',
    office         TEXT
);

CREATE TABLE IF NOT EXISTS students (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    student_code     TEXT NOT NULL UNIQUE,
    department_id    INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    level            INTEGER NOT NULL DEFAULT 1 CHECK (level BETWEEN 1 AND 6),
    status           TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'graduated')),
    enrollment_date  TEXT NOT NULL DEFAULT (date('now'))
);

CREATE TABLE IF NOT EXISTS courses (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    code           TEXT NOT NULL UNIQUE,
    name           TEXT NOT NULL,
    department_id  INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    instructor_id  INTEGER REFERENCES instructors(id) ON DELETE SET NULL,
    credit_hours   INTEGER NOT NULL DEFAULT 3 CHECK (credit_hours BETWEEN 1 AND 6),
    semester       TEXT NOT NULL,
    -- Weekly timetable slot (used to generate class sessions)
    schedule_day   TEXT CHECK (schedule_day IN ('Mon','Tue','Wed','Thu','Fri','Sat','Sun')),
    start_time     TEXT,
    end_time       TEXT,
    room           TEXT
);

-- Many-to-many link: which students take which courses
CREATE TABLE IF NOT EXISTS enrollments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id   INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    course_id    INTEGER NOT NULL REFERENCES courses(id)  ON DELETE CASCADE,
    enrolled_on  TEXT NOT NULL DEFAULT (date('now')),
    UNIQUE (student_id, course_id)
);

-- One concrete meeting of a course on a given date
CREATE TABLE IF NOT EXISTS class_sessions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id     INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    session_date  TEXT NOT NULL,
    start_time    TEXT NOT NULL,
    end_time      TEXT NOT NULL,
    room          TEXT,
    topic         TEXT,
    UNIQUE (course_id, session_date, start_time)
);

-- One row per (session, student): the attendance mark
CREATE TABLE IF NOT EXISTS attendance_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES class_sessions(id) ON DELETE CASCADE,
    student_id  INTEGER NOT NULL REFERENCES students(id)       ON DELETE CASCADE,
    status      TEXT NOT NULL CHECK (status IN ('present', 'late', 'absent', 'excused')),
    note        TEXT,
    marked_by   INTEGER REFERENCES users(id) ON DELETE SET NULL,
    marked_at   TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (session_id, student_id)
);

CREATE INDEX IF NOT EXISTS idx_students_dept       ON students(department_id);
CREATE INDEX IF NOT EXISTS idx_courses_instructor  ON courses(instructor_id);
CREATE INDEX IF NOT EXISTS idx_enroll_course       ON enrollments(course_id);
CREATE INDEX IF NOT EXISTS idx_sessions_course     ON class_sessions(course_id, session_date);
CREATE INDEX IF NOT EXISTS idx_att_student         ON attendance_records(student_id);
