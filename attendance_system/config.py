"""Application configuration."""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Secret key signs the session cookie. Override with the SECRET_KEY env var in production.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me-attendance-2627")
    DATABASE = os.environ.get("ATTENDANCE_DB", os.path.join(BASE_DIR, "attendance.db"))

    # Business rules
    AT_RISK_THRESHOLD = 75.0       # attendance rate (%) below which a student is flagged
    MIN_PASSWORD_LENGTH = 8
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 hours
