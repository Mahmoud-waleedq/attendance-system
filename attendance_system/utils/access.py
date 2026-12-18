"""Row-level access helpers: instructors may only touch their own courses and sessions."""
from flask import abort, g


def instructor_scope():
    """Instructor id for instructor accounts, None for admins (no restriction)."""
    return g.instructor["id"] if g.user["role"] == "instructor" else None


def require_course_access(course):
    """404 if missing; 403 if an instructor tries to use another instructor's course."""
    if course is None:
        abort(404)
    scope = instructor_scope()
    if scope and course["instructor_id"] != scope:
        abort(403)
    return course
