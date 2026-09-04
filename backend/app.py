import os
from datetime import datetime, date, timedelta

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash

from backend.models import db, User, Medicine, ReminderTime, DoseLog

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend")

app = Flask(
    __name__,
    template_folder=os.path.join(FRONTEND_DIR, "templates"),
    static_folder=os.path.join(FRONTEND_DIR, "static"),
)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")

# --- Database -----------------------------------------------------------
# Defaults to a local SQLite file so the app runs with zero setup.
# To use MySQL instead, set the DATABASE_URL environment variable, e.g.
#   mysql+pymysql://user:password@localhost/mediremind
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "mediremind.db")
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


FOOD_LABELS = {"before": "Before food", "any": "Any time", "after": "After food"}


# --- Helpers --------------------------------------------------------------

def fmt_time(hhmm, time_format):
    """Format 'HH:MM' (24h) according to the user's preferred display format."""
    dt = datetime.strptime(hhmm, "%H:%M")
    if time_format == "24h":
        return dt.strftime("%H:%M")
    return dt.strftime("%I:%M %p").lstrip("0")


def get_today_schedule(user, today):
    """Build today's dose list, deriving a live status for slots with no log yet."""
    now_str = datetime.now().strftime("%H:%M")
    slots = []
    for med in user.medicines:
        for rt in med.reminder_times:
            log = DoseLog.query.filter_by(
                medicine_id=med.id, reminder_time=rt.time, log_date=today
            ).first()
            if log:
                status = log.status
            else:
                status = "missed" if rt.time < now_str else "upcoming"
            slots.append({"medicine": med, "time": rt.time, "status": status})
    slots.sort(key=lambda s: s["time"])
    return slots


def compute_stats(user, today):
    slots = get_today_schedule(user, today)
    taken_today = sum(1 for s in slots if s["status"] == "taken")
    upcoming = sum(1 for s in slots if s["status"] == "upcoming")
    missed = sum(1 for s in slots if s["status"] == "missed")

    now_str = datetime.now().strftime("%H:%M")
    start = today - timedelta(days=6)
    total_due = 0
    total_taken = 0
    d = start
    while d <= today:
        for med in user.medicines:
            if med.created_at.date() > d:
                continue
            for rt in med.reminder_times:
                due = d < today or (d == today and rt.time <= now_str)
                if not due:
                    continue
                total_due += 1
                log = DoseLog.query.filter_by(
                    medicine_id=med.id, reminder_time=rt.time, log_date=d
                ).first()
                if log and log.status == "taken":
                    total_taken += 1
        d += timedelta(days=1)

    adherence = round((total_taken / total_due) * 100) if total_due > 0 else 100
    return {
        "adherence": adherence,
        "taken_today": taken_today,
        "upcoming": upcoming,
        "missed": missed,
        "total_due": total_due,
        "total_taken": total_taken,
    }


# --- Public pages -----------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        error = None
        if not full_name or not email or not password:
            error = "Please fill in every field."
        elif password != confirm:
            error = "Passwords don't match."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        elif User.query.filter_by(email=email).first():
            error = "An account with that email already exists."

        if error:
            flash(error, "error")
            return render_template("register.html", full_name=full_name, email=email)

        user = User(full_name=full_name, email=email, password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("dashboard"))

        flash("Incorrect email or password.", "error")
        return render_template("login.html", email=email)

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))


# --- Authenticated app -------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    today = date.today()
    slots = get_today_schedule(current_user, today)
    for s in slots:
        s["time_display"] = fmt_time(s["time"], current_user.time_format)
        s["food_label"] = FOOD_LABELS.get(s["medicine"].food_instruction, "Any time")
    stats = compute_stats(current_user, today)
    return render_template(
        "dashboard.html",
        today=today,
        slots=slots,
        stats=stats,
    )


@app.route("/dose/action", methods=["POST"])
@login_required
def dose_action():
    medicine_id = request.form.get("medicine_id", type=int)
    time_str = request.form.get("time")
    action = request.form.get("action")

    medicine = Medicine.query.filter_by(id=medicine_id, user_id=current_user.id).first()
    if not medicine or action not in ("taken", "skip"):
        flash("Couldn't update that dose.", "error")
        return redirect(url_for("dashboard"))

    today = date.today()
    log = DoseLog.query.filter_by(medicine_id=medicine.id, reminder_time=time_str, log_date=today).first()
    status = "taken" if action == "taken" else "skipped"
    if log:
        log.status = status
    else:
        log = DoseLog(medicine_id=medicine.id, reminder_time=time_str, log_date=today, status=status)
        db.session.add(log)
    db.session.commit()
    return redirect(url_for("dashboard"))


@app.route("/medicines")
@login_required
def medicines():
    query = request.args.get("q", "").strip()
    meds = Medicine.query.filter_by(user_id=current_user.id)
    if query:
        meds = meds.filter(Medicine.name.ilike(f"%{query}%"))
    meds = meds.order_by(Medicine.created_at.desc()).all()
    for m in meds:
        m.food_label = FOOD_LABELS.get(m.food_instruction, "Any time")
        m.times_display = ", ".join(fmt_time(rt.time, current_user.time_format) for rt in m.reminder_times) or "—"
    return render_template("medicines.html", medicines=meds, query=query)


@app.route("/medicines/add", methods=["POST"])
@login_required
def add_medicine():
    name = request.form.get("name", "").strip()
    strength = request.form.get("strength", "").strip()
    food_instruction = request.form.get("food_instruction", "any")
    notes = request.form.get("notes", "").strip()
    times = [t for t in request.form.getlist("reminder_times[]") if t]

    if not name or not times:
        flash("Medicine name and at least one reminder time are required.", "error")
        return redirect(url_for("medicines"))

    med = Medicine(
        user_id=current_user.id,
        name=name,
        strength=strength,
        food_instruction=food_instruction if food_instruction in FOOD_LABELS else "any",
        notes=notes,
    )
    db.session.add(med)
    db.session.flush()
    for t in times:
        db.session.add(ReminderTime(medicine_id=med.id, time=t))
    db.session.commit()
    return redirect(url_for("medicines"))


@app.route("/medicines/<int:medicine_id>/edit", methods=["POST"])
@login_required
def edit_medicine(medicine_id):
    med = Medicine.query.filter_by(id=medicine_id, user_id=current_user.id).first_or_404()

    name = request.form.get("name", "").strip()
    strength = request.form.get("strength", "").strip()
    food_instruction = request.form.get("food_instruction", "any")
    notes = request.form.get("notes", "").strip()
    times = [t for t in request.form.getlist("reminder_times[]") if t]

    if not name or not times:
        flash("Medicine name and at least one reminder time are required.", "error")
        return redirect(url_for("medicines"))

    med.name = name
    med.strength = strength
    med.food_instruction = food_instruction if food_instruction in FOOD_LABELS else "any"
    med.notes = notes

    ReminderTime.query.filter_by(medicine_id=med.id).delete()
    for t in times:
        db.session.add(ReminderTime(medicine_id=med.id, time=t))
    db.session.commit()
    return redirect(url_for("medicines"))


@app.route("/medicines/<int:medicine_id>/delete", methods=["POST"])
@login_required
def delete_medicine(medicine_id):
    med = Medicine.query.filter_by(id=medicine_id, user_id=current_user.id).first_or_404()
    db.session.delete(med)
    db.session.commit()
    return redirect(url_for("medicines"))


@app.route("/history")
@login_required
def history():
    logs = (
        DoseLog.query.join(Medicine)
        .filter(Medicine.user_id == current_user.id)
        .order_by(DoseLog.log_date.desc(), DoseLog.reminder_time.desc())
        .limit(100)
        .all()
    )
    rows = []
    for log in logs:
        rows.append({
            "date": log.log_date,
            "medicine_name": log.medicine.name,
            "time_display": fmt_time(log.reminder_time, current_user.time_format),
            "status": log.status,
        })
    return render_template("history.html", rows=rows)


@app.route("/settings")
@login_required
def settings():
    return render_template("settings.html")


@app.route("/settings/time-format", methods=["POST"])
@login_required
def update_time_format():
    fmt = request.form.get("format")
    if fmt in ("12h", "24h"):
        current_user.time_format = fmt
        db.session.commit()
    return redirect(url_for("settings"))


@app.route("/settings/reset", methods=["POST"])
@login_required
def reset_data():

    medicines = Medicine.query.filter_by(
        user_id=current_user.id
    ).all()

    for medicine in medicines:
        ReminderTime.query.filter_by(
            medicine_id=medicine.id
        ).delete()

        DoseLog.query.filter_by(
            medicine_id=medicine.id
        ).delete()

        db.session.delete(medicine)

    db.session.commit()

    flash(
        "All medicines and dose history have been deleted.",
        "success"
    )

    return redirect(url_for("settings"))

with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True, port=5000)
