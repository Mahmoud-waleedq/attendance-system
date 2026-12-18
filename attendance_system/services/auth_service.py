"""Authentication, password hashing and user-account helpers."""
import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash

from utils.validators import ValidationError


def hash_password(password):
    # Werkzeug uses salted scrypt by default - plain text is never stored.
    return generate_password_hash(password)


def check_password_strength(password, min_length=8):
    """Return an error message, or None if the password is acceptable."""
    if len(password) < min_length:
        return f"Password must be at least {min_length} characters."
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return "Password must contain at least one letter and one digit."
    return None


def authenticate(db, username, password):
    """Return the user row if credentials are valid and the account is active, else None."""
    user = db.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
    if user is None or not user["is_active"]:
        # Still hash-check against a dummy value so timing doesn't reveal valid usernames.
        check_password_hash(generate_password_hash("dummy"), password)
        return None
    if not check_password_hash(user["password_hash"], password):
        return None
    db.execute("UPDATE users SET last_login = datetime('now') WHERE id = ?", (user["id"],))
    db.commit()
    return user


def get_user(db, user_id):
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def create_user(db, username, password, role, full_name, email=None, phone=None):
    """Insert a users row (no commit - callers wrap this in their own transaction)."""
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash, role, full_name, email, phone) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (username, hash_password(password), role, full_name, email, phone),
        )
    except sqlite3.IntegrityError as exc:
        msg = str(exc)
        if "users.username" in msg:
            raise ValidationError({"username": "This username is already taken."})
        if "users.email" in msg:
            raise ValidationError({"email": "This email is already used by another account."})
        raise
    return cur.lastrowid


def update_profile(db, user_id, full_name, email, phone):
    try:
        db.execute(
            "UPDATE users SET full_name = ?, email = ?, phone = ? WHERE id = ?",
            (full_name, email, phone, user_id),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValidationError({"email": "This email is already used by another account."})


def change_password(db, user_id, current_password, new_password, confirm, min_length=8):
    errors = {}
    user = get_user(db, user_id)
    if not check_password_hash(user["password_hash"], current_password):
        errors["current_password"] = "Current password is incorrect."
    problem = check_password_strength(new_password, min_length)
    if problem:
        errors["new_password"] = problem
    if new_password != confirm:
        errors["confirm"] = "Passwords do not match."
    if errors:
        raise ValidationError(errors)
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), user_id))
    db.commit()


def admin_reset_password(db, user_id, new_password, min_length=8):
    problem = check_password_strength(new_password, min_length)
    if problem:
        raise ValidationError({"new_password": problem})
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), user_id))
    db.commit()


def list_users(db, q="", role=""):
    sql = "SELECT * FROM users WHERE 1=1"
    params = []
    if q:
        sql += " AND (username LIKE ? OR full_name LIKE ? OR email LIKE ?)"
        params += [f"%{q}%"] * 3
    if role:
        sql += " AND role = ?"
        params.append(role)
    return db.execute(sql + " ORDER BY role, full_name", params).fetchall()


def set_active(db, user_id, active):
    db.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if active else 0, user_id))
    db.commit()


def count_active_admins(db):
    return db.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND is_active=1").fetchone()[0]
