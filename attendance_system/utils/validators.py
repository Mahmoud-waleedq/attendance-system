"""Input validation helpers. Field validators add messages to an `errors` dict."""
import re
from datetime import datetime

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,30}$")
DAYS = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]
STATUSES = ["present", "late", "absent", "excused"]


class ValidationError(Exception):
    """Raised by services with a dict of field -> message."""

    def __init__(self, errors):
        super().__init__("Validation failed")
        self.errors = errors if isinstance(errors, dict) else {"_": str(errors)}


def clean(form, key):
    return (form.get(key) or "").strip()


def required(form, key, label, errors, max_len=120):
    value = clean(form, key)
    if not value:
        errors[key] = f"{label} is required."
    elif len(value) > max_len:
        errors[key] = f"{label} must be at most {max_len} characters."
    return value


def optional_email(form, key, errors):
    value = clean(form, key)
    if value and not EMAIL_RE.match(value):
        errors[key] = "Enter a valid email address."
    return value.lower() or None


def optional_phone(form, key, errors):
    value = clean(form, key)
    if value and not PHONE_RE.match(value):
        errors[key] = "Enter a valid phone number (digits, +, -, spaces)."
    return value or None


def username(form, key, errors):
    value = clean(form, key)
    if not USERNAME_RE.match(value):
        errors[key] = "Username must be 3-30 letters, digits, '_' or '.'."
    return value


def integer_in_range(form, key, label, lo, hi, errors):
    raw = clean(form, key)
    try:
        value = int(raw)
    except ValueError:
        errors[key] = f"{label} must be a whole number."
        return None
    if not lo <= value <= hi:
        errors[key] = f"{label} must be between {lo} and {hi}."
    return value


def choice(form, key, label, allowed, errors):
    value = clean(form, key)
    if value not in allowed:
        errors[key] = f"Choose a valid {label}."
    return value


def parse_date(value, key, label, errors, is_required=True):
    value = (value or "").strip()
    if not value:
        if is_required:
            errors[key] = f"{label} is required."
        return None
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        errors[key] = f"{label} must be a valid date (YYYY-MM-DD)."
        return None
    return value


def parse_time(value, key, label, errors, is_required=True):
    value = (value or "").strip()
    if not value:
        if is_required:
            errors[key] = f"{label} is required."
        return None
    try:
        datetime.strptime(value, "%H:%M")
    except ValueError:
        errors[key] = f"{label} must be a valid time (HH:MM)."
        return None
    return value


def int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
