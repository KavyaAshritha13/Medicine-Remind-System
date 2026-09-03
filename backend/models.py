from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    time_format = db.Column(db.String(3), nullable=False, default="12h")  # "12h" or "24h"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    medicines = db.relationship(
        "Medicine", backref="user", cascade="all, delete-orphan", lazy=True
    )


class Medicine(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    strength = db.Column(db.String(60))
    food_instruction = db.Column(db.String(10), nullable=False, default="any")  # before / any / after
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    reminder_times = db.relationship(
        "ReminderTime",
        backref="medicine",
        cascade="all, delete-orphan",
        order_by="ReminderTime.time",
        lazy=True,
    )
    dose_logs = db.relationship(
        "DoseLog", backref="medicine", cascade="all, delete-orphan", lazy=True
    )


class ReminderTime(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicine.id"), nullable=False, index=True)
    time = db.Column(db.String(5), nullable=False)  # "HH:MM", 24-hour stored


class DoseLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicine.id"), nullable=False, index=True)
    reminder_time = db.Column(db.String(5), nullable=False)
    log_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    status = db.Column(db.String(10), nullable=False)  # "taken" or "skipped"
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("medicine_id", "reminder_time", "log_date", name="uix_dose_slot"),
    )
