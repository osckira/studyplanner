from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def utcnow_naive():
    """Mengembalikan waktu UTC naive agar konsisten disimpan di SQLite."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(30), unique=True, nullable=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    last_login = db.Column(db.DateTime, nullable=True)

    schedules = db.relationship('Schedule', backref='owner', lazy=True, cascade='all, delete-orphan')
    tasks = db.relationship('Task', backref='owner', lazy=True, cascade='all, delete-orphan')
    daily_targets = db.relationship('DailyTarget', backref='owner', lazy=True, cascade='all, delete-orphan')
    study_sessions = db.relationship('StudySession', backref='owner', lazy=True, cascade='all, delete-orphan')
    activity_logs = db.relationship('ActivityLog', backref='owner', lazy=True, cascade='all, delete-orphan')
    password_resets = db.relationship('PasswordReset', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, raw_password):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, raw_password)


class Schedule(db.Model):
    __tablename__ = 'schedules'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    day_of_week = db.Column(db.String(20), nullable=False)
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)
    subject = db.Column(db.String(120), nullable=False)
    topic = db.Column(db.String(200), nullable=True)
    notes = db.Column(db.Text, nullable=True)


class Task(db.Model):
    __tablename__ = 'tasks'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    title = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(120), nullable=True)
    deadline = db.Column(db.String(10), nullable=False)  # Format YYYY-MM-DD
    priority = db.Column(db.String(20), default='Sedang', nullable=False)
    status = db.Column(db.String(20), default='Belum Selesai', nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)


class DailyTarget(db.Model):
    __tablename__ = 'daily_targets'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    goal_date = db.Column(db.String(10), nullable=False)  # Format YYYY-MM-DD
    title = db.Column(db.String(200), nullable=False)
    target_minutes = db.Column(db.Integer, default=60, nullable=False)
    status = db.Column(db.String(20), default='Belum Selesai', nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)


class StudySession(db.Model):
    __tablename__ = 'study_sessions'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    log_date = db.Column(db.String(10), nullable=False)  # Format YYYY-MM-DD
    subject = db.Column(db.String(120), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)


class ActivityLog(db.Model):
    __tablename__ = 'activity_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    aksi = db.Column(db.String(80), nullable=False)
    detail = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=utcnow_naive, nullable=False, index=True)


class PasswordReset(db.Model):
    __tablename__ = 'password_resets'

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(128), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False, nullable=False)


class LoginAttempt(db.Model):
    __tablename__ = 'login_attempts'

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(180), unique=True, nullable=False, index=True)
    attempts = db.Column(db.Integer, default=0, nullable=False)
    locked_until = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
