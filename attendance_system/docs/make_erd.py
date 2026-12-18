"""Generate docs/ERD.png (requires matplotlib).  Run:  python docs/make_erd.py
Layout is in inches so that the picture stays readable when placed on an A4 page."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

W, ROW, HEAD = 2.4, 0.25, 0.36
C0, C1, C2 = 0.0, 2.95, 5.9
# name: (x, y_top, [(key, column)])
T = {
 "users": (C1, 0.0, [("PK","id"),("UQ","username"),("","password_hash"),("","role"),("","full_name"),("UQ","email"),("","phone"),("","is_active"),("","created_at"),("","last_login")]),
 "instructors": (C0, 3.5, [("PK","id"),("FK","user_id"),("FK","department_id"),("","title"),("","office")]),
 "departments": (C1, 3.5, [("PK","id"),("UQ","code"),("UQ","name")]),
 "students": (C2, 3.5, [("PK","id"),("FK","user_id"),("UQ","student_code"),("FK","department_id"),("","level"),("","status"),("","enrollment_date")]),
 "courses": (C1, 5.6, [("PK","id"),("UQ","code"),("","name"),("FK","department_id"),("FK","instructor_id"),("","credit_hours"),("","semester"),("","schedule_day"),("","start_time"),("","end_time"),("","room")]),
 "enrollments": (C2, 6.3, [("PK","id"),("FK","student_id"),("FK","course_id"),("","enrolled_on")]),
 "class_sessions": (C1, 9.5, [("PK","id"),("FK","course_id"),("","session_date"),("","start_time"),("","end_time"),("","room"),("","topic")]),
 "attendance_records": (C2, 9.5, [("PK","id"),("FK","session_id"),("FK","student_id"),("","status"),("","note"),("FK","marked_by"),("","marked_at")]),
}
COL = {"PK": "#b45309", "FK": "#1d4ed8", "UQ": "#6d28d9", "": "#374151"}
HDR = {"users": "#4338ca", "departments": "#0f766e"}

fig = plt.figure(figsize=(9.9, 12.8))
ax = fig.add_axes([0, 0, 1, 1])
box = {}
for name, (x, y, cols) in T.items():
    h = HEAD + ROW * len(cols)
    box[name] = (x, y, W, h)
    ax.add_patch(FancyBboxPatch((x, y), W, h, boxstyle="round,pad=0,rounding_size=0.08", fc="white", ec="#475569", lw=1.3, zorder=3))
    ax.add_patch(FancyBboxPatch((x, y), W, HEAD, boxstyle="round,pad=0,rounding_size=0.08", fc=HDR.get(name, "#1e293b"), ec="#475569", lw=1.3, zorder=4))
    ax.text(x + W / 2, y + HEAD / 2, name, ha="center", va="center", color="white", fontsize=12.5, fontweight="bold", zorder=5)
    for i, (key, col) in enumerate(cols):
        cy = y + HEAD + ROW * (i + 0.5)
        ax.text(x + 0.1, cy, key, fontsize=9.5, fontweight="bold", color=COL[key], va="center", zorder=5)
        ax.text(x + 0.5, cy, col, fontsize=11, va="center", zorder=5, fontweight="bold" if key == "PK" else "normal")

def line(points, a_lbl, b_lbl, dashed=False):
    xs, ys = zip(*points)
    ax.plot(xs, ys, color="#334155", lw=1.7, ls="--" if dashed else "-", zorder=2)
    for (px, py), (qx, qy), lbl in ((points[0], points[1], a_lbl), (points[-1], points[-2], b_lbl)):
        dx, dy = qx - px, qy - py
        n = max((dx ** 2 + dy ** 2) ** 0.5, 1e-6)
        ox, oy = dx / n * 0.2, dy / n * 0.2
        if abs(dy) > abs(dx): ox += 0.14      # vertical segment: shift label sideways
        else: oy -= 0.14                      # horizontal segment: shift label above/below
        ax.text(px + ox, py + oy, lbl, fontsize=13, fontweight="bold", color="#be123c", ha="center", va="center", zorder=6,
                bbox=dict(fc="white", ec="none", pad=0.5))

def edge(n, side, frac=0.5):
    x, y, w, h = box[n]
    return {"l": (x, y + h * frac), "r": (x + w, y + h * frac), "t": (x + w * frac, y), "b": (x + w * frac, y + h)}[side]

line([(C1, 1.0), (C0 + W / 2, 1.0), (C0 + W / 2, 3.5)], "1", "1")                     # users - instructors
line([(C1 + W, 1.0), (C2 + W / 2, 1.0), (C2 + W / 2, 3.5)], "1", "1")                 # users - students
line([(C1, 4.0), (C0 + W, 4.0)], "1", "N")                                            # departments - instructors
line([(C1 + W, 4.0), (C2, 4.0)], "1", "N")                                            # departments - students
line([(C1 + W / 2, 4.61), (C1 + W / 2, 5.6)], "1", "N")                               # departments - courses
line([(C0 + W / 2, 5.11), (C0 + W / 2, 6.4), (C1, 6.4)], "1", "N")                    # instructors - courses
line([(C2 + W / 2, 5.61), (C2 + W / 2, 6.3)], "1", "N")                               # students - enrollments
line([(C1 + W, 6.9), (C2, 6.9)], "1", "N")                                            # courses - enrollments
line([(C1 + W / 2, 8.71), (C1 + W / 2, 9.5)], "1", "N")                               # courses - class_sessions
line([(C1 + W, 10.5), (C2, 10.5)], "1", "N")                                          # class_sessions - attendance
line([(C2 + W, 4.3), (8.75, 4.3), (8.75, 11.0), (C2 + W, 11.0)], "1", "N")            # students - attendance
line([(C1 + W, 2.2), (9.15, 2.2), (9.15, 10.2), (C2 + W, 10.2)], "1", "N", dashed=True)  # users - attendance (marked_by)
ax.text(9.25, 6.0, "marked_by", fontsize=10, color="#475569", rotation=90, va="center")

ax.text(0.0, 8.0, "Legend", fontsize=13, fontweight="bold")
for i, (k, d) in enumerate([("PK", "Primary key"), ("FK", "Foreign key"), ("UQ", "Unique value")]):
    ax.text(0.0, 8.45 + i * 0.38, k, fontsize=11, fontweight="bold", color=COL[k]); ax.text(0.55, 8.45 + i * 0.38, d, fontsize=11)
ax.text(0.0, 9.75, "1 — N : one record on the left\ncan relate to many on the right\n\nenrollments turns the many-to-many\nstudents ↔ courses link into two\none-to-many links", fontsize=10.5, color="#334155", va="top", linespacing=1.4)
ax.text(4.7, -0.55, "Student Attendance Management System — Entity Relationship Diagram", fontsize=14, fontweight="bold", ha="center")
ax.set_xlim(-0.3, 9.6); ax.set_ylim(11.9, -0.9); ax.axis("off")
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ERD.png")
fig.savefig(out, dpi=200, facecolor="white")
print("wrote", out)
