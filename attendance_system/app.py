"""Student Attendance Management System - application entry point.

Run:  python app.py        (then open http://127.0.0.1:5000)
"""
import secrets
from datetime import date

from flask import Flask, abort, g, render_template, request, session

from config import Config
from database import db as database
from services import instructor_service, student_service
from utils.validators import STATUSES


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    database.init_app(app)

    # ---- per-request user loading + CSRF check -------------------------------------------
    @app.before_request
    def load_user():
        g.user = g.instructor = g.student = None
        user_id = session.get("user_id")
        if user_id:
            user = database.get_db().execute(
                "SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)
            ).fetchone()
            if user is None:
                session.clear()
            else:
                g.user = user
                db = database.get_db()
                if user["role"] == "instructor":
                    g.instructor = instructor_service.get_by_user(db, user["id"])
                elif user["role"] == "student":
                    g.student = student_service.get_by_user(db, user["id"])

    @app.before_request
    def csrf_protect():
        if request.method == "POST" and not app.config.get("TESTING_DISABLE_CSRF"):
            token = session.get("_csrf")
            if not token or token != request.form.get("_csrf"):
                abort(400, "Invalid or missing security token. Reload the page and try again.")

    def csrf_token():
        if "_csrf" not in session:
            session["_csrf"] = secrets.token_hex(16)
        return session["_csrf"]

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": csrf_token,
            "statuses": STATUSES,
            "today": date.today().isoformat(),
            "at_risk_threshold": app.config["AT_RISK_THRESHOLD"],
        }

    @app.template_filter("pct")
    def pct(value):
        return "-" if value is None else f"{value:.1f}%"

    @app.template_filter("rate_class")
    def rate_class(value):
        if value is None:
            return "muted"
        if value < app.config["AT_RISK_THRESHOLD"]:
            return "bad"
        return "warn" if value < 85 else "good"

    # ---- blueprints ------------------------------------------------------------------------
    from routes import admin, auth, courses, instructors, main, portal, reports, sessions, students
    for module in (auth, main, students, instructors, courses, sessions, reports, portal, admin):
        app.register_blueprint(module.bp)

    # ---- error pages -----------------------------------------------------------------------
    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="The page you requested was not found."), 404

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("error.html", code=400, message=getattr(e, "description", "Bad request.")), 400

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Cache-Control", "no-store" if g.get("user") else "no-cache")
        return resp

    return app


if __name__ == "__main__":
    create_app().run(debug=False)
