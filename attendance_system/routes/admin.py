"""Admin-only: user accounts and departments."""
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for

from database.db import get_db
from services import auth_service, department_service
from utils.decorators import role_required
from utils.validators import ValidationError

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/users")
@role_required("admin")
def users():
    q, role = request.args.get("q", "").strip(), request.args.get("role", "")
    return render_template("admin/users.html", users=auth_service.list_users(get_db(), q, role),
                           filters={"q": q, "role": role}, errors={})


@bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_user(user_id):
    db = get_db()
    user = auth_service.get_user(db, user_id)
    if user is None:
        flash("User not found.", "danger")
    elif user["id"] == g.user["id"]:
        flash("You cannot disable your own account.", "danger")
    elif user["role"] == "admin" and user["is_active"] and auth_service.count_active_admins(db) <= 1:
        flash("At least one active administrator is required.", "danger")
    else:
        auth_service.set_active(db, user_id, not user["is_active"])
        flash(f"Account {'enabled' if not user['is_active'] else 'disabled'}.", "success")
    return redirect(request.referrer or url_for("admin.users"))


@bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@role_required("admin")
def reset_password(user_id):
    try:
        auth_service.admin_reset_password(get_db(), user_id, request.form.get("new_password", ""),
                                          current_app.config["MIN_PASSWORD_LENGTH"])
        flash("Password reset. Share the new password with the user securely.", "success")
    except ValidationError as exc:
        flash(exc.errors["new_password"], "danger")
    return redirect(url_for("admin.users"))


@bp.route("/departments", methods=["GET", "POST"])
@role_required("admin")
def departments():
    db, errors = get_db(), {}
    if request.method == "POST":
        try:
            department_service.create_department(db, request.form)
            flash("Department added.", "success")
            return redirect(url_for("admin.departments"))
        except ValidationError as exc:
            errors = exc.errors
    return render_template("admin/departments.html", departments=department_service.list_departments(db),
                           errors=errors, form=request.form)


@bp.route("/departments/<int:dept_id>/delete", methods=["POST"])
@role_required("admin")
def delete_department(dept_id):
    try:
        department_service.delete_department(get_db(), dept_id)
        flash("Department deleted.", "info")
    except ValidationError as exc:
        flash(exc.errors["_"], "danger")
    return redirect(url_for("admin.departments"))
