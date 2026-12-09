import hashlib
import re
import smtplib
from email.message import EmailMessage
from urllib.parse import urljoin, urlparse

from flask import current_app, request

from models import ActivityLog, DailyTarget, Task, db

DAYS_OF_WEEK = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']
MONTH_NAMES_ID = [
    '', 'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
    'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember',
]
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def get_day_name_id(d):
    return DAYS_OF_WEEK[d.weekday()]


def format_date_id(d):
    return f"{d.day:02d} {MONTH_NAMES_ID[d.month]} {d.year}"


def normalize_phone(raw):
    """Ubah format +62/62 dan hapus spasi/tanda hubung agar konsisten."""
    if not raw:
        return None
    cleaned = re.sub(r'[\s\-\(\)]+', '', raw.strip())
    if not cleaned:
        return None
    if cleaned.startswith('+62'):
        return '0' + cleaned[3:]
    if cleaned.startswith('62') and len(cleaned) >= 10:
        return '0' + cleaned[2:]
    return cleaned


def is_valid_email(email):
    return bool(email and EMAIL_RE.match(email.strip()))


def is_valid_phone(phone):
    return bool(phone and re.match(r'^0\d{8,14}$', phone))


def check_password_strength(password):
    if not password or len(password) < 8:
        return False, 'Password minimal 8 karakter.'
    if not re.search(r'[A-Za-z]', password):
        return False, 'Password harus mengandung huruf.'
    if not re.search(r'\d', password):
        return False, 'Password harus mengandung minimal 1 angka.'
    return True, ''


def is_safe_url(target):
    """Pastikan URL redirect tetap di domain yang sama."""
    if not target:
        return False
    ref = urlparse(request.host_url)
    test = urlparse(urljoin(request.host_url, target))
    return test.scheme in ('http', 'https') and ref.netloc == test.netloc


def wants_json():
    return (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or request.is_json
        or 'application/json' in request.headers.get('Accept', '')
    )


def hash_token(raw_token):
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def get_client_ip():
    forwarded = request.headers.get('X-Forwarded-For', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.remote_addr or 'unknown'


def log_activity(user_id, aksi, detail=''):
    db.session.add(ActivityLog(user_id=user_id, aksi=aksi, detail=detail))
    db.session.commit()


def get_user_stats(user_id, today_str):
    tasks = Task.query.filter_by(user_id=user_id).all()
    goals = DailyTarget.query.filter_by(user_id=user_id, goal_date=today_str).all()

    total_tasks = len(tasks)
    done_tasks = sum(1 for t in tasks if t.status == 'Selesai')
    task_pct = int((done_tasks / total_tasks * 100)) if total_tasks else 0

    total_goals = len(goals)
    done_goals = sum(1 for g in goals if g.status == 'Selesai')
    goal_pct = int((done_goals / total_goals * 100)) if total_goals else 0

    return {
        'total_tasks': total_tasks,
        'completed_tasks': done_tasks,
        'task_progress': task_pct,
        'total_goals': total_goals,
        'completed_goals': done_goals,
        'goal_progress': goal_pct,
    }


def is_smtp_configured():
    user = current_app.config.get('MAIL_USERNAME', '').strip()
    pwd = current_app.config.get('MAIL_PASSWORD', '').strip()
    return bool(user and pwd)


def send_reset_email(recipient_email, recipient_name, reset_url):
    """Kirim email reset password lewat SMTP; kembalikan status dan pesan."""
    if not is_smtp_configured():
        return False, 'SMTP_NOT_CONFIGURED'

    host = current_app.config.get('MAIL_SERVER', 'smtp.gmail.com')
    port = current_app.config.get('MAIL_PORT', 587)
    use_tls = current_app.config.get('MAIL_USE_TLS', True)
    username = current_app.config.get('MAIL_USERNAME')
    password = current_app.config.get('MAIL_PASSWORD')
    sender = current_app.config.get('MAIL_DEFAULT_SENDER') or username
    expires = current_app.config.get('RESET_TOKEN_EXPIRES_MINUTES', 30)

    msg = EmailMessage()
    msg['Subject'] = 'Reset Password Akun Study Planner'
    msg['From'] = sender
    msg['To'] = recipient_email
    msg.set_content(
        f"Halo {recipient_name},\n\n"
        f"Kami menerima permintaan reset password akun Study Planner kamu.\n"
        f"Buka tautan berikut dalam {expires} menit untuk membuat password baru:\n\n"
        f"{reset_url}\n\n"
        f"Abaikan email ini jika kamu tidak merasa memintanya.\n\n"
        f"Salam,\nStudy Planner"
    )

    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            if use_tls:
                smtp.starttls()
            smtp.login(username, password)
            smtp.send_message(msg)
        return True, 'OK'
    except Exception as exc:
        current_app.logger.warning('Gagal kirim email SMTP: %s', exc)
        return False, str(exc)
