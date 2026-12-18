"""Login / logout."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from database.db import get_db
from services import auth_service

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    from flask import g
    if g.user:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        user = auth_service.authenticate(
            get_db(), request.form.get("username", ""), request.form.get("password", "")
        )
        if user is None:
            flash("Invalid username or password, or the account is disabled.", "danger")
        else:
            csrf = session.get("_csrf")
            session.clear()
            if csrf:
                session["_csrf"] = csrf
            session["user_id"] = user["id"]
            session.permanent = True
            nxt = request.args.get("next", "")
            # Only follow local redirects (prevents open-redirect abuse)
            if nxt.startswith("/") and not nxt.startswith("//"):
                return redirect(nxt)
            return redirect(url_for("main.dashboard"))
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
