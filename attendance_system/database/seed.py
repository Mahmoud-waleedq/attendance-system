"""Populate the database with realistic sample data.

Usage:  python -m database.seed          (adds data only if the database is empty)
        python -m database.seed --reset  (deletes the database file and rebuilds it)

Sample data is generated relative to today's date so the reports always show recent activity.
A fixed random seed makes the data reproducible.
"""
import os
import random
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config
from database.db import connect, init_schema
from services.auth_service import hash_password

ADMIN_PASSWORD = "Admin@123"
INSTRUCTOR_PASSWORD = "Instructor@123"
STUDENT_PASSWORD = "Student@123"

DEPARTMENTS = [
    ("CS", "Computer Science"),
    ("IS", "Information Systems"),
    ("BA", "Business Administration"),
    ("EE", "Electrical Engineering"),
]

# (full name, department code, title, office)
INSTRUCTORS = [
    ("Dr. Hossam Fathy", "CS", "Professor", "B-201"),
    ("Dr. Mona Abdelrahman", "CS", "Associate Professor", "B-205"),
    ("Dr. Karim Nasser", "IS", "Assistant Professor", "C-110"),
    ("Dr. Laila Mansour", "IS", "Lecturer", "C-114"),
    ("Dr. Tarek Salem", "BA", "Professor", "A-310"),
    ("Dr. Sara El-Sayed", "BA", "Lecturer", "A-312"),
    ("Dr. Omar Gaber", "EE", "Associate Professor", "D-020"),
    ("Dr. Heba Youssef", "EE", "Assistant Professor", "D-024"),
]

# (code, name, dept, instructor index, credits, day, start, end, room)
COURSES = [
    ("CS101", "Introduction to Programming", "CS", 0, 3, "Sun", "09:00", "10:30", "Lab 1"),
    ("CS201", "Data Structures", "CS", 1, 3, "Mon", "11:00", "12:30", "Hall B2"),
    ("CS305", "Database Systems", "CS", 1, 3, "Wed", "09:00", "10:30", "Lab 3"),
    ("IS210", "Systems Analysis & Design", "IS", 2, 3, "Tue", "10:00", "11:30", "Hall C1"),
    ("IS320", "Business Intelligence", "IS", 3, 3, "Thu", "12:00", "13:30", "Lab 2"),
    ("IS101", "Introduction to Information Systems", "IS", 2, 2, "Sat", "09:00", "10:30", "Hall C3"),
    ("BA110", "Principles of Management", "BA", 4, 3, "Sun", "12:00", "13:30", "Hall A1"),
    ("BA230", "Marketing Fundamentals", "BA", 5, 3, "Tue", "13:00", "14:30", "Hall A2"),
    ("BA310", "Financial Accounting", "BA", 4, 3, "Thu", "09:00", "10:30", "Hall A1"),
    ("EE120", "Circuit Analysis", "EE", 6, 4, "Mon", "09:00", "11:00", "Hall D1"),
    ("EE240", "Digital Logic Design", "EE", 7, 3, "Wed", "11:00", "12:30", "Lab 5"),
    ("MA101", "Calculus I", "CS", 0, 3, "Sat", "11:00", "12:30", "Hall B1"),
]

FIRST = ["Ahmed", "Mohamed", "Mahmoud", "Youssef", "Omar", "Ali", "Hassan", "Khaled", "Mostafa", "Ibrahim",
         "Nour", "Mariam", "Salma", "Fatma", "Aya", "Yasmin", "Rana", "Dina", "Hana", "Jana"]
LAST = ["Hassan", "Ibrahim", "Mahmoud", "Saleh", "Farouk", "Adel", "Zaki", "Ramadan", "Nabil", "Soliman",
        "Hamdy", "Anwar", "Fouad", "Shaker", "Lotfy"]

DAY_INDEX = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
TOPICS = ["Introduction and overview", "Core concepts", "Worked examples", "Lab session", "Case study",
          "Problem solving", "Revision", "Quiz and discussion", "Advanced topics", "Group activity"]


def seed(conn, rng=None):
    rng = rng or random.Random(2627)
    today = date.today()

    # --- departments
    dept_id = {}
    for code, name in DEPARTMENTS:
        cur = conn.execute("INSERT INTO departments (code, name) VALUES (?, ?)", (code, name))
        dept_id[code] = cur.lastrowid

    # --- admin
    conn.execute(
        "INSERT INTO users (username, password_hash, role, full_name, email) VALUES (?, ?, 'admin', ?, ?)",
        ("admin", hash_password(ADMIN_PASSWORD), "System Administrator", "admin@university.edu"),
    )

    # --- instructors (usernames instructor1..N)
    instr_ids = []
    for n, (name, dept, title, office) in enumerate(INSTRUCTORS, start=1):
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, full_name, email, phone) VALUES (?, ?, 'instructor', ?, ?, ?)",
            (f"instructor{n}", hash_password(INSTRUCTOR_PASSWORD), name,
             f"instructor{n}@university.edu", f"010{rng.randint(10000000, 99999999)}"),
        )
        cur2 = conn.execute(
            "INSERT INTO instructors (user_id, department_id, title, office) VALUES (?, ?, ?, ?)",
            (cur.lastrowid, dept_id[dept], title, office),
        )
        instr_ids.append(cur2.lastrowid)

    # --- courses
    course_rows = []
    for code, name, dept, instr, credits, day, start, end, room in COURSES:
        cur = conn.execute(
            "INSERT INTO courses (code, name, department_id, instructor_id, credit_hours, semester, "
            "schedule_day, start_time, end_time, room) VALUES (?, ?, ?, ?, ?, 'Fall 2026', ?, ?, ?, ?)",
            (code, name, dept_id[dept], instr_ids[instr], credits, day, start, end, room),
        )
        course_rows.append({"id": cur.lastrowid, "dept": dept, "day": day, "start": start, "end": end, "room": room})

    # --- students (usernames student1..60)
    students = []
    used_names = set()
    dept_codes = [c for c, _ in DEPARTMENTS]
    for n in range(1, 61):
        while True:
            name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            if name not in used_names:
                used_names.add(name)
                break
        dept = dept_codes[(n - 1) % len(dept_codes)]
        level = rng.choice([1, 1, 2, 2, 3, 3, 4])
        code = str(20260000 + n)
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, full_name, email, phone) VALUES (?, ?, 'student', ?, ?, ?)",
            (f"student{n}", hash_password(STUDENT_PASSWORD), name,
             f"{code}@student.university.edu", f"011{rng.randint(10000000, 99999999)}"),
        )
        enroll = (today - timedelta(days=rng.randint(120, 900))).isoformat()
        status = "suspended" if n in (17, 44) else "active"
        cur2 = conn.execute(
            "INSERT INTO students (user_id, student_code, department_id, level, status, enrollment_date) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (cur.lastrowid, code, dept_id[dept], level, status, enroll),
        )
        # Attendance habit: most students attend ~90%, a handful are chronic absentees.
        habit = rng.choice([0.55, 0.65, 0.70]) if n % 9 == 0 else rng.uniform(0.82, 0.98)
        students.append({"id": cur2.lastrowid, "dept": dept, "status": status, "habit": habit})

    # --- enrollments: own-department courses + a couple of others (active students only)
    for s in students:
        if s["status"] != "active":
            continue
        own = [c for c in course_rows if c["dept"] == s["dept"]]
        others = [c for c in course_rows if c["dept"] != s["dept"]]
        chosen = rng.sample(own, min(len(own), rng.randint(2, 3))) + rng.sample(others, 2)
        s["courses"] = {c["id"] for c in chosen}
        for c in chosen:
            conn.execute("INSERT OR IGNORE INTO enrollments (student_id, course_id) VALUES (?, ?)",
                         (s["id"], c["id"]))

    # --- sessions: weekly from 10 weeks ago to 2 weeks ahead; mark attendance for past sessions
    start_date, end_date = today - timedelta(weeks=10), today + timedelta(weeks=2)
    unmarked_courses = {course_rows[3]["id"], course_rows[8]["id"]}  # leave latest session "pending"
    for n_course, c in enumerate(course_rows):
        current, week = start_date, 0
        sessions = []
        while current <= end_date:
            if current.weekday() == DAY_INDEX[c["day"]]:
                topic = TOPICS[week % len(TOPICS)] if current <= today else None
                cur = conn.execute(
                    "INSERT INTO class_sessions (course_id, session_date, start_time, end_time, room, topic) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (c["id"], current.isoformat(), c["start"], c["end"], c["room"], topic),
                )
                sessions.append((cur.lastrowid, current))
                week += 1
            current += timedelta(days=1)
        past = [s for s in sessions if s[1] <= today]
        if c["id"] in unmarked_courses and past:
            past = past[:-1]  # last past session stays unmarked
        enrolled = [s for s in students if c["id"] in s.get("courses", ())]
        for session_id, session_day in past:
            for s in enrolled:
                roll = rng.random()
                if roll < s["habit"]:
                    status = "late" if rng.random() < 0.08 else "present"
                else:
                    status = "excused" if rng.random() < 0.25 else "absent"
                conn.execute(
                    "INSERT INTO attendance_records (session_id, student_id, status, marked_by, marked_at) "
                    "VALUES (?, ?, ?, (SELECT u.id FROM courses cc JOIN instructors i ON i.id = cc.instructor_id "
                    "JOIN users u ON u.id = i.user_id WHERE cc.id = ?), ?)",
                    (session_id, s["id"], status, c["id"],
                     datetime.combine(session_day, datetime.min.time()).replace(hour=12).strftime("%Y-%m-%d %H:%M:%S")),
                )
    conn.commit()


def main():
    reset = "--reset" in sys.argv
    path = Config.DATABASE
    if reset and os.path.exists(path):
        os.remove(path)
    conn = connect(path)
    init_schema(conn)
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        print("Database already contains data. Use --reset to rebuild it.")
        return
    seed(conn)
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in
              ("departments", "users", "instructors", "students", "courses", "enrollments",
               "class_sessions", "attendance_records")}
    print("Seeded:", counts)
    conn.close()


if __name__ == "__main__":
    main()
