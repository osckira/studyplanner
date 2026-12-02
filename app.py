import calendar
import hashlib
import os
import re
import secrets
from datetime import date, datetime, timedelta
from urllib.parse import urljoin, urlparse

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf.csrf import CSRFError, CSRFProtect

from config import Config
from database import claim_legacy_data_for_first_user, init_db
from email_utils import is_smtp_configured, send_password_reset_email
from models import (
    ActivityLog,
    DailyTarget,
    LoginAttempt,
    PasswordReset,
    Schedule,
    StudySession,
    Task,
    User,
    db,
    utcnow_naive,
)

DAYS_OF_WEEK = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']
MONTH_NAMES_ID = [
    '', 'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
    'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'
]

EMAIL_REGEX = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def get_indonesian_day_name(d):
    return DAYS_OF_WEEK[d.weekday()]


def format_tanggal_id(d):
    return f"{d.day:02d} {MONTH_NAMES_ID[d.month]} {d.year}"


def normalize_phone(raw_phone):
    """Normalisasi nomor HP (hapus spasi/tanda hubung, ubah +62/62 menjadi 0)."""
    if not raw_phone:
        return None
    cleaned = re.sub(r'[\s\-\(\)]+', '', raw_phone.strip())
    if not cleaned:
        return None
    if cleaned.startswith('+62'):
        cleaned = '0' + cleaned[3:]
    elif cleaned.startswith('62') and len(cleaned) >= 10:
        cleaned = '0' + cleaned[2:]
    return cleaned


def is_valid_email(email):
    return bool(email and EMAIL_REGEX.match(email.strip()))


def is_valid_phone(phone):
    if not phone:
        return False
    return bool(re.match(r'^0\d{8,14}$', phone))


def validate_password_strength(password):
    """Validasi kekuatan password di sisi server."""
    if not password or len(password) < 8:
        return False, 'Password minimal 8 karakter.'
    if not re.search(r'[A-Za-z]', password):
        return False, 'Password harus mengandung huruf.'
    if not re.search(r'\d', password):
        return False, 'Password harus mengandung minimal 1 angka.'
    return True, ''


def is_safe_url(target):
    """Mencegah open redirect pada parameter ?next=."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ('http', 'https') and ref_url.netloc == test_url.netloc


def wants_json():
    return (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or request.is_json
        or 'application/json' in request.headers.get('Accept', '')
    )


def log_activity(user_id, aksi, detail=''):
    entry = ActivityLog(user_id=user_id, aksi=aksi, detail=detail)
    db.session.add(entry)
    db.session.commit()


def _hash_token(raw_token):
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def _get_client_ip():
    forwarded = request.headers.get('X-Forwarded-For', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.remote_addr or 'unknown'


def _attempt_keys(identifier):
    ip = _get_client_ip()
    ident = (identifier or '').strip().lower()
    keys = [f'ip:{ip}']
    if ident:
        keys.append(f'acct:{ident}')
    return keys


def _is_login_locked(identifier, max_attempts):
    now = utcnow_naive()
    for key in _attempt_keys(identifier):
        rec = LoginAttempt.query.filter_by(key=key).first()
        if rec and rec.locked_until:
            if rec.locked_until > now:
                remaining_sec = int((rec.locked_until - now).total_seconds())
                return True, max(1, (remaining_sec + 59) // 60)
            # Masa kunci selesai -> reset
            rec.attempts = 0
            rec.locked_until = None
            db.session.commit()
    return False, 0


def _record_failed_login(identifier, max_attempts, lockout_minutes):
    now = utcnow_naive()
    # Batas untuk akun lebih ketat (5x), batas per IP lebih longgar (15x) agar multi-user di 1 WiFi aman
    limits = {
        f'acct:{(identifier or "").strip().lower()}': max_attempts,
        f'ip:{_get_client_ip()}': max_attempts * 3,
    }
    locked_now = False
    for key in _attempt_keys(identifier):
        limit = limits.get(key, max_attempts)
        rec = LoginAttempt.query.filter_by(key=key).first()
        if not rec:
            rec = LoginAttempt(key=key, attempts=1, updated_at=now)
            db.session.add(rec)
        else:
            rec.attempts += 1
            rec.updated_at = now
        if rec.attempts >= limit:
            rec.locked_until = now + timedelta(minutes=lockout_minutes)
            locked_now = True
    db.session.commit()
    return locked_now


def _clear_failed_logins(identifier):
    for key in _attempt_keys(identifier):
        rec = LoginAttempt.query.filter_by(key=key).first()
        if rec:
            rec.attempts = 0
            rec.locked_until = None
    db.session.commit()


def _compute_dashboard_stats(user_id, today_str):
    all_tasks = Task.query.filter_by(user_id=user_id).all()
    today_goals = DailyTarget.query.filter_by(user_id=user_id, goal_date=today_str).all()

    total_tasks = len(all_tasks)
    completed_tasks = sum(1 for t in all_tasks if t.status == 'Selesai')
    task_progress = int((completed_tasks / total_tasks * 100)) if total_tasks > 0 else 0

    total_goals = len(today_goals)
    completed_goals = sum(1 for g in today_goals if g.status == 'Selesai')
    goal_progress = int((completed_goals / total_goals * 100)) if total_goals > 0 else 0

    return {
        'total_tasks': total_tasks,
        'completed_tasks': completed_tasks,
        'task_progress': task_progress,
        'total_goals': total_goals,
        'completed_goals': completed_goals,
        'goal_progress': goal_progress,
    }


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    csrf = CSRFProtect(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'login'
    login_manager.login_message = 'Silakan masuk terlebih dahulu untuk mengakses Study Planner.'
    login_manager.login_message_category = 'warning'

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return None

    @login_manager.unauthorized_handler
    def unauthorized():
        if wants_json():
            return jsonify({'ok': False, 'error': 'Sesi berakhir. Silakan masuk kembali.'}), 401
        flash('Silakan masuk terlebih dahulu untuk mengakses Study Planner.', 'warning')
        return redirect(url_for('login', next=request.full_path if request.query_string else request.path))

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        if wants_json():
            return jsonify({'ok': False, 'error': 'Token keamanan (CSRF) tidak valid atau kedaluwarsa. Muat ulang halaman.'}), 400
        flash('Sesi formulir kedaluwarsa. Silakan coba kirim ulang.', 'warning')
        return redirect(request.referrer or url_for('login'))

    @app.template_filter('format_wib')
    def format_wib_filter(dt):
        if not dt:
            return '-'
        wib = dt + timedelta(hours=7)
        return f"{wib.day:02d} {MONTH_NAMES_ID[wib.month][:3]} {wib.year} {wib.strftime('%H:%M')} WIB"

    @app.context_processor
    def inject_globals():
        today_str = date.today().strftime('%Y-%m-%d')
        return {'today_str': today_str}

    # Inisialisasi & migrasi DB otomatis saat aplikasi dibuat
    init_db(app)

    # ==========================================================
    # ROUTE AUTENTIKASI (LOGIN, DAFTAR, LUPA/RESET PASSWORD, BANTUAN)
    # ==========================================================
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('index'))

        next_url = request.args.get('next') or request.form.get('next') or ''
        identifier_val = ''

        if request.method == 'POST':
            identifier_val = (request.form.get('identifier') or '').strip()
            password = request.form.get('password') or ''
            remember = bool(request.form.get('remember'))

            # Cek lock percobaan login gagal
            max_attempts = app.config.get('MAX_LOGIN_ATTEMPTS', 5)
            lock_minutes = app.config.get('LOGIN_LOCKOUT_MINUTES', 5)
            locked, wait_min = _is_login_locked(identifier_val, max_attempts)
            if locked:
                flash(
                    f'Terlalu banyak percobaan login gagal. Silakan tunggu sekitar {wait_min} menit sebelum mencoba lagi.',
                    'error'
                )
                return render_template('login.html', identifier=identifier_val, next_url=next_url), 429

            if not identifier_val or not password:
                flash('Email/nomor HP dan password wajib diisi.', 'error')
                return render_template('login.html', identifier=identifier_val, next_url=next_url), 400

            # Cari user berdasarkan email atau nomor HP
            user = None
            if '@' in identifier_val:
                user = User.query.filter_by(email=identifier_val.lower()).first()
            else:
                norm_phone = normalize_phone(identifier_val)
                if norm_phone:
                    user = User.query.filter_by(phone=norm_phone).first()

            if user and user.check_password(password):
                _clear_failed_logins(identifier_val)
                user.last_login = utcnow_naive()
                db.session.commit()

                session.permanent = True
                login_user(user, remember=remember)
                log_activity(user.id, 'login', f'Masuk dari IP {_get_client_ip()}')

                flash(f'Selamat datang kembali, {user.nama}!', 'success')
                if next_url and is_safe_url(next_url):
                    return redirect(next_url)
                return redirect(url_for('index'))

            # Gagal login -> catat percobaan & log aktivitas jika akun memang ada (tanpa membocorkan ke user)
            locked_now = _record_failed_login(identifier_val, max_attempts, lock_minutes)
            if user:
                log_activity(user.id, 'login_gagal', f'Percobaan password salah dari IP {_get_client_ip()}')

            if locked_now:
                flash(
                    f'Terlalu banyak percobaan login gagal ({max_attempts}x). Silakan tunggu {lock_minutes} menit.',
                    'error'
                )
                return render_template('login.html', identifier=identifier_val, next_url=next_url), 429

            flash('Email/HP atau password salah.', 'error')
            return render_template('login.html', identifier=identifier_val, next_url=next_url), 401

        return render_template('login.html', identifier=identifier_val, next_url=next_url)

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for('index'))

        next_url = request.args.get('next') or request.form.get('next') or ''
        form_data = {'nama': '', 'email': '', 'phone': ''}

        if request.method == 'POST':
            nama = (request.form.get('nama') or '').strip()
            email = (request.form.get('email') or '').strip().lower()
            raw_phone = (request.form.get('phone') or '').strip()
            password = request.form.get('password') or ''
            confirm_password = request.form.get('confirm_password') or ''

            form_data = {'nama': nama, 'email': email, 'phone': raw_phone}
            errors = []

            if len(nama) < 2:
                errors.append('Nama lengkap minimal 2 karakter.')
            if not is_valid_email(email):
                errors.append('Format email tidak valid.')

            phone = None
            if raw_phone:
                phone = normalize_phone(raw_phone)
                if not is_valid_phone(phone):
                    errors.append('Format nomor HP tidak valid (contoh: 081234567890).')

            ok_pw, pw_msg = validate_password_strength(password)
            if not ok_pw:
                errors.append(pw_msg)
            elif password != confirm_password:
                errors.append('Konfirmasi password tidak cocok.')

            if not errors:
                if User.query.filter_by(email=email).first():
                    errors.append('Email ini sudah terdaftar. Silakan masuk atau gunakan email lain.')
                if phone and User.query.filter_by(phone=phone).first():
                    errors.append('Nomor HP ini sudah digunakan oleh akun lain.')

            if errors:
                for err in errors:
                    flash(err, 'error')
                return render_template('register.html', form_data=form_data, next_url=next_url), 400

            user = User(nama=nama, email=email, phone=phone)
            user.set_password(password)
            user.last_login = utcnow_naive()
            db.session.add(user)
            db.session.commit()

            log_activity(user.id, 'daftar', 'Registrasi akun baru berhasil.')
            migrated = claim_legacy_data_for_first_user(user)

            session.permanent = True
            login_user(user, remember=False)
            if migrated > 0:
                flash(
                    f'Akun berhasil dibuat! {migrated} data jadwal & tugas lama otomatis dipindahkan ke akunmu.',
                    'success'
                )
            else:
                flash(f'Selamat datang di Study Planner, {user.nama}! Akunmu sudah aktif.', 'success')

            if next_url and is_safe_url(next_url):
                return redirect(next_url)
            return redirect(url_for('index'))

        return render_template('register.html', form_data=form_data, next_url=next_url)

    @app.route('/logout', methods=['POST'])
    @login_required
    def logout():
        uid = current_user.id
        log_activity(uid, 'logout', 'Keluar dari akun.')
        logout_user()
        session.clear()
        flash('Kamu berhasil keluar dari akun.', 'info')
        return redirect(url_for('login'))

    @app.route('/forgot-password', methods=['GET', 'POST'])
    def forgot_password():
        if current_user.is_authenticated:
            return redirect(url_for('index'))

        fallback_reset_url = None
        smtp_ready = is_smtp_configured()

        if request.method == 'POST':
            email = (request.form.get('email') or '').strip().lower()
            if not is_valid_email(email):
                flash('Masukkan alamat email yang valid.', 'error')
                return render_template(
                    'forgot_password.html',
                    email=email,
                    smtp_ready=smtp_ready,
                    fallback_reset_url=None,
                ), 400

            user = User.query.filter_by(email=email).first()
            if user:
                # Nonaktifkan token lama yang belum terpakai
                PasswordReset.query.filter_by(user_id=user.id, used=False).update({'used': True})

                raw_token = secrets.token_urlsafe(32)
                token_hash = _hash_token(raw_token)
                expires_at = utcnow_naive() + timedelta(
                    minutes=app.config.get('RESET_TOKEN_EXPIRES_MINUTES', 30)
                )
                db.session.add(PasswordReset(
                    token=token_hash,
                    user_id=user.id,
                    expires_at=expires_at,
                    used=False,
                ))
                db.session.commit()

                reset_url = url_for('reset_password', token=raw_token, _external=True)
                sent, info = send_password_reset_email(user.email, user.nama, reset_url)

                if sent:
                    log_activity(user.id, 'lupa_password', 'Email tautan reset password dikirim.')
                    flash('Jika email terdaftar, tautan reset password telah dikirim ke inbox kamu.', 'success')
                else:
                    log_activity(user.id, 'lupa_password', f'Mode fallback reset password ({info}).')
                    if not smtp_ready:
                        fallback_reset_url = reset_url
                        flash(
                            'Pengiriman email SMTP belum dikonfigurasi. Gunakan tautan reset mode fallback di bawah ini.',
                            'warning'
                        )
                    else:
                        flash(
                            'Terjadi kendala saat mengirim email SMTP. Periksa pengaturan Gmail App Password.',
                            'error'
                        )
            else:
                # Pesan netral agar tidak membocorkan keberadaan email
                flash('Jika email tersebut terdaftar di sistem, instruksi reset password telah diproses.', 'info')

            return render_template(
                'forgot_password.html',
                email=email,
                smtp_ready=smtp_ready,
                fallback_reset_url=fallback_reset_url,
            )

        return render_template(
            'forgot_password.html',
            email='',
            smtp_ready=smtp_ready,
            fallback_reset_url=fallback_reset_url,
        )

    @app.route('/reset-password/<token>', methods=['GET', 'POST'])
    def reset_password(token):
        token_hash = _hash_token(token)
        now = utcnow_naive()
        reset_record = PasswordReset.query.filter_by(token=token_hash, used=False).first()

        if not reset_record or reset_record.expires_at < now:
            flash('Tautan reset password tidak valid atau sudah kedaluwarsa. Silakan ajukan ulang.', 'error')
            return redirect(url_for('forgot_password'))

        if request.method == 'POST':
            password = request.form.get('password') or ''
            confirm_password = request.form.get('confirm_password') or ''

            ok_pw, pw_msg = validate_password_strength(password)
            if not ok_pw:
                flash(pw_msg, 'error')
                return render_template('reset_password.html', token=token), 400
            if password != confirm_password:
                flash('Konfirmasi password tidak cocok.', 'error')
                return render_template('reset_password.html', token=token), 400

            user = db.session.get(User, reset_record.user_id)
            if not user:
                flash('Akun tidak ditemukan.', 'error')
                return redirect(url_for('forgot_password'))

            user.set_password(password)
            reset_record.used = True
            _clear_failed_logins(user.email)
            db.session.commit()

            log_activity(user.id, 'reset_password', 'Password berhasil diperbarui melalui tautan reset.')
            flash('Password berhasil diubah! Silakan masuk dengan password barumu.', 'success')
            return redirect(url_for('login'))

        return render_template('reset_password.html', token=token)

    @app.route('/help')
    def help_page():
        return render_template('help.html')

    # ==========================================================
    # ROUTE APLIKASI UTAMA (MULTI-USER, WAJIB LOGIN)
    # ==========================================================
    @app.route('/')
    @login_required
    def index():
        today = date.today()
        today_str = today.strftime('%Y-%m-%d')
        today_day_name = get_indonesian_day_name(today)

        # 1. Jadwal belajar hari ini milik user
        today_schedules = (
            Schedule.query
            .filter_by(user_id=current_user.id, day_of_week=today_day_name)
            .order_by(Schedule.start_time.asc())
            .all()
        )

        # 2. Target harian hari ini milik user
        today_goals = (
            DailyTarget.query
            .filter_by(user_id=current_user.id, goal_date=today_str)
            .order_by(DailyTarget.id.desc())
            .all()
        )

        # 3. Tugas milik user
        all_tasks = (
            Task.query
            .filter_by(user_id=current_user.id)
            .order_by(
                db.case((Task.status == 'Belum Selesai', 1), else_=2),
                Task.deadline.asc(),
            )
            .all()
        )

        stats = _compute_dashboard_stats(current_user.id, today_str)

        # 4. Pengingat mendekati deadline (hari ini atau besok)
        tomorrow_str = (today + timedelta(days=1)).strftime('%Y-%m-%d')
        urgent_tasks = (
            Task.query
            .filter(
                Task.user_id == current_user.id,
                Task.status == 'Belum Selesai',
                Task.deadline.in_([today_str, tomorrow_str]),
            )
            .order_by(Task.deadline.asc())
            .all()
        )

        # 5. Progress belajar mingguan (7 hari terakhir)
        start_week = today - timedelta(days=6)
        start_week_str = start_week.strftime('%Y-%m-%d')

        logs_rows = (
            db.session.query(
                StudySession.log_date,
                db.func.sum(StudySession.duration_minutes).label('total_min'),
            )
            .filter(
                StudySession.user_id == current_user.id,
                StudySession.log_date.between(start_week_str, today_str),
            )
            .group_by(StudySession.log_date)
            .all()
        )
        weekly_logs_map = {row.log_date: row.total_min for row in logs_rows}

        weekly_progress = []
        total_week_minutes = 0
        for i in range(7):
            cur_d = start_week + timedelta(days=i)
            cur_d_str = cur_d.strftime('%Y-%m-%d')
            mins = weekly_logs_map.get(cur_d_str, 0)
            total_week_minutes += mins
            weekly_progress.append({
                'date': cur_d_str,
                'day_name': get_indonesian_day_name(cur_d),
                'short_date': cur_d.strftime('%d/%m'),
                'minutes': mins,
                'hours': round(mins / 60.0, 1),
                'is_today': cur_d == today,
            })

        top_subjects = (
            db.session.query(
                StudySession.subject,
                db.func.sum(StudySession.duration_minutes).label('total_min'),
            )
            .filter(
                StudySession.user_id == current_user.id,
                StudySession.log_date.between(start_week_str, today_str),
            )
            .group_by(StudySession.subject)
            .order_by(db.desc('total_min'))
            .all()
        )

        return render_template(
            'index.html',
            today_str=today_str,
            today_day_name=today_day_name,
            today_formatted=format_tanggal_id(today),
            today_schedules=today_schedules,
            today_goals=today_goals,
            all_tasks=all_tasks,
            urgent_tasks=urgent_tasks,
            task_progress=stats['task_progress'],
            completed_tasks=stats['completed_tasks'],
            total_tasks=stats['total_tasks'],
            goal_progress=stats['goal_progress'],
            completed_goals=stats['completed_goals'],
            total_goals=stats['total_goals'],
            weekly_progress=weekly_progress,
            total_week_hours=round(total_week_minutes / 60.0, 1),
            top_subjects=top_subjects,
            days_of_week=DAYS_OF_WEEK,
        )

    # --- JADWAL BELAJAR ---
    @app.route('/schedules')
    @login_required
    def schedules():
        rows = (
            Schedule.query
            .filter_by(user_id=current_user.id)
            .order_by(Schedule.start_time.asc())
            .all()
        )
        schedules_by_day = {day: [] for day in DAYS_OF_WEEK}
        for row in rows:
            if row.day_of_week in schedules_by_day:
                schedules_by_day[row.day_of_week].append(row)

        return render_template(
            'schedules.html',
            schedules_by_day=schedules_by_day,
            days_of_week=DAYS_OF_WEEK,
        )

    @app.route('/schedules/add', methods=['POST'])
    @login_required
    def add_schedule():
        day_of_week = (request.form.get('day_of_week') or '').strip()
        start_time = (request.form.get('start_time') or '').strip()
        end_time = (request.form.get('end_time') or '').strip()
        subject = (request.form.get('subject') or '').strip()
        topic = (request.form.get('topic') or '').strip()
        notes = (request.form.get('notes') or '').strip()

        if day_of_week not in DAYS_OF_WEEK or not start_time or not end_time or not subject:
            msg = 'Mohon lengkapi data jadwal yang wajib diisi.'
            if wants_json():
                return jsonify({'ok': False, 'error': msg}), 400
            flash(msg, 'warning')
            return redirect(request.referrer or url_for('schedules'))

        item = Schedule(
            user_id=current_user.id,
            day_of_week=day_of_week,
            start_time=start_time,
            end_time=end_time,
            subject=subject,
            topic=topic,
            notes=notes,
        )
        db.session.add(item)
        db.session.commit()
        log_activity(current_user.id, 'tambah_jadwal', f'{day_of_week} {start_time}-{end_time}: {subject}')

        if wants_json():
            return jsonify({
                'ok': True,
                'message': 'Jadwal belajar berhasil ditambahkan!',
                'schedule': {
                    'id': item.id,
                    'day_of_week': item.day_of_week,
                    'start_time': item.start_time,
                    'end_time': item.end_time,
                    'subject': item.subject,
                    'topic': item.topic or '',
                    'notes': item.notes or '',
                    'delete_url': url_for('delete_schedule', schedule_id=item.id),
                },
            })

        flash('Jadwal belajar berhasil ditambahkan!', 'success')
        return redirect(request.referrer or url_for('schedules'))

    @app.route('/schedules/delete/<int:schedule_id>', methods=['POST'])
    @login_required
    def delete_schedule(schedule_id):
        item = Schedule.query.filter_by(id=schedule_id, user_id=current_user.id).first()
        if not item:
            if wants_json():
                return jsonify({'ok': False, 'error': 'Jadwal tidak ditemukan.'}), 404
            flash('Jadwal tidak ditemukan.', 'warning')
            return redirect(request.referrer or url_for('schedules'))

        detail = f'{item.day_of_week} {item.start_time}-{item.end_time}: {item.subject}'
        db.session.delete(item)
        db.session.commit()
        log_activity(current_user.id, 'hapus_jadwal', detail)

        if wants_json():
            return jsonify({'ok': True, 'message': 'Jadwal belajar berhasil dihapus.', 'id': schedule_id})

        flash('Jadwal belajar berhasil dihapus.', 'info')
        return redirect(request.referrer or url_for('schedules'))

    # --- TUGAS & DEADLINE ---
    @app.route('/tasks')
    @login_required
    def tasks():
        all_tasks = (
            Task.query
            .filter_by(user_id=current_user.id)
            .order_by(
                db.case((Task.status == 'Belum Selesai', 1), else_=2),
                Task.deadline.asc(),
            )
            .all()
        )
        return render_template(
            'tasks.html',
            tasks=all_tasks,
            today=date.today().strftime('%Y-%m-%d'),
        )

    @app.route('/tasks/add', methods=['POST'])
    @login_required
    def add_task():
        title = (request.form.get('title') or '').strip()
        subject = (request.form.get('subject') or '').strip()
        deadline = (request.form.get('deadline') or '').strip()
        priority = request.form.get('priority') or 'Sedang'
        if priority not in ('Rendah', 'Sedang', 'Tinggi'):
            priority = 'Sedang'

        if not title or not deadline:
            msg = 'Judul tugas dan batas waktu (deadline) wajib diisi.'
            if wants_json():
                return jsonify({'ok': False, 'error': msg}), 400
            flash(msg, 'warning')
            return redirect(request.referrer or url_for('tasks'))

        task = Task(
            user_id=current_user.id,
            title=title,
            subject=subject,
            deadline=deadline,
            priority=priority,
            status='Belum Selesai',
        )
        db.session.add(task)
        db.session.commit()
        log_activity(current_user.id, 'tambah_tugas', f'{title} (Deadline: {deadline})')

        if wants_json():
            today_str = date.today().strftime('%Y-%m-%d')
            stats = _compute_dashboard_stats(current_user.id, today_str)
            return jsonify({
                'ok': True,
                'message': 'Tugas baru berhasil disimpan!',
                'task': {
                    'id': task.id,
                    'title': task.title,
                    'subject': task.subject or '',
                    'deadline': task.deadline,
                    'priority': task.priority,
                    'status': task.status,
                    'today': today_str,
                    'toggle_url': url_for('toggle_task', task_id=task.id),
                    'edit_url': url_for('edit_task', task_id=task.id),
                    'delete_url': url_for('delete_task', task_id=task.id),
                },
                'stats': stats,
            })

        flash('Tugas baru berhasil disimpan!', 'success')
        return redirect(request.referrer or url_for('tasks'))

    @app.route('/tasks/edit/<int:task_id>', methods=['POST'])
    @login_required
    def edit_task(task_id):
        task = Task.query.filter_by(id=task_id, user_id=current_user.id).first()
        if not task:
            if wants_json():
                return jsonify({'ok': False, 'error': 'Tugas tidak ditemukan.'}), 404
            flash('Tugas tidak ditemukan.', 'warning')
            return redirect(request.referrer or url_for('tasks'))

        title = (request.form.get('title') or '').strip()
        subject = (request.form.get('subject') or '').strip()
        deadline = (request.form.get('deadline') or '').strip()
        priority = request.form.get('priority') or task.priority
        if priority not in ('Rendah', 'Sedang', 'Tinggi'):
            priority = 'Sedang'

        if not title or not deadline:
            msg = 'Judul dan deadline tugas wajib diisi.'
            if wants_json():
                return jsonify({'ok': False, 'error': msg}), 400
            flash(msg, 'warning')
            return redirect(request.referrer or url_for('tasks'))

        task.title = title
        task.subject = subject
        task.deadline = deadline
        task.priority = priority
        db.session.commit()
        log_activity(current_user.id, 'edit_tugas', f'{title} (Deadline: {deadline})')

        if wants_json():
            return jsonify({
                'ok': True,
                'message': 'Tugas berhasil diperbarui!',
                'task': {
                    'id': task.id,
                    'title': task.title,
                    'subject': task.subject or '',
                    'deadline': task.deadline,
                    'priority': task.priority,
                    'status': task.status,
                },
            })

        flash('Tugas berhasil diperbarui!', 'success')
        return redirect(request.referrer or url_for('tasks'))

    @app.route('/tasks/toggle/<int:task_id>', methods=['POST'])
    @login_required
    def toggle_task(task_id):
        task = Task.query.filter_by(id=task_id, user_id=current_user.id).first()
        if not task:
            if wants_json():
                return jsonify({'ok': False, 'error': 'Tugas tidak ditemukan.'}), 404
            flash('Tugas tidak ditemukan.', 'warning')
            return redirect(request.referrer or url_for('tasks'))

        new_status = 'Selesai' if task.status == 'Belum Selesai' else 'Belum Selesai'
        task.status = new_status
        task.completed_at = utcnow_naive() if new_status == 'Selesai' else None
        db.session.commit()

        aksi = 'selesai_tugas' if new_status == 'Selesai' else 'buka_tugas'
        log_activity(current_user.id, aksi, f'{task.title} -> {new_status}')

        if wants_json():
            today_str = date.today().strftime('%Y-%m-%d')
            stats = _compute_dashboard_stats(current_user.id, today_str)
            return jsonify({
                'ok': True,
                'id': task.id,
                'status': new_status,
                'message': f'Tugas "{task.title}" ditandai {new_status}.',
                'stats': stats,
            })

        return redirect(request.referrer or url_for('tasks'))

    @app.route('/tasks/delete/<int:task_id>', methods=['POST'])
    @login_required
    def delete_task(task_id):
        task = Task.query.filter_by(id=task_id, user_id=current_user.id).first()
        if not task:
            if wants_json():
                return jsonify({'ok': False, 'error': 'Tugas tidak ditemukan.'}), 404
            flash('Tugas tidak ditemukan.', 'warning')
            return redirect(request.referrer or url_for('tasks'))

        title = task.title
        db.session.delete(task)
        db.session.commit()
        log_activity(current_user.id, 'hapus_tugas', title)

        if wants_json():
            today_str = date.today().strftime('%Y-%m-%d')
            stats = _compute_dashboard_stats(current_user.id, today_str)
            return jsonify({
                'ok': True,
                'id': task_id,
                'message': 'Tugas telah dihapus.',
                'stats': stats,
            })

        flash('Tugas telah dihapus.', 'info')
        return redirect(request.referrer or url_for('tasks'))

    # --- TARGET HARIAN ---
    @app.route('/goals/add', methods=['POST'])
    @login_required
    def add_goal():
        title = (request.form.get('title') or '').strip()
        target_minutes = request.form.get('target_minutes', 60, type=int) or 60
        goal_date = (request.form.get('goal_date') or date.today().strftime('%Y-%m-%d')).strip()

        if not title:
            msg = 'Judul target tidak boleh kosong.'
            if wants_json():
                return jsonify({'ok': False, 'error': msg}), 400
            flash(msg, 'warning')
            return redirect(request.referrer or url_for('index'))

        goal = DailyTarget(
            user_id=current_user.id,
            goal_date=goal_date,
            title=title,
            target_minutes=max(5, target_minutes),
            status='Belum Selesai',
        )
        db.session.add(goal)
        db.session.commit()
        log_activity(current_user.id, 'tambah_target', f'{title} ({goal.target_minutes} mnt)')

        if wants_json():
            today_str = date.today().strftime('%Y-%m-%d')
            stats = _compute_dashboard_stats(current_user.id, today_str)
            return jsonify({
                'ok': True,
                'message': 'Target harian berhasil ditambahkan!',
                'goal': {
                    'id': goal.id,
                    'title': goal.title,
                    'target_minutes': goal.target_minutes,
                    'goal_date': goal.goal_date,
                    'status': goal.status,
                    'is_today': goal.goal_date == today_str,
                    'toggle_url': url_for('toggle_goal', goal_id=goal.id),
                    'delete_url': url_for('delete_goal', goal_id=goal.id),
                },
                'stats': stats,
            })

        flash('Target harian berhasil ditambahkan!', 'success')
        return redirect(request.referrer or url_for('index'))

    @app.route('/goals/toggle/<int:goal_id>', methods=['POST'])
    @login_required
    def toggle_goal(goal_id):
        goal = DailyTarget.query.filter_by(id=goal_id, user_id=current_user.id).first()
        if not goal:
            if wants_json():
                return jsonify({'ok': False, 'error': 'Target tidak ditemukan.'}), 404
            flash('Target tidak ditemukan.', 'warning')
            return redirect(request.referrer or url_for('index'))

        new_status = 'Selesai' if goal.status == 'Belum Selesai' else 'Belum Selesai'
        goal.status = new_status
        goal.completed_at = utcnow_naive() if new_status == 'Selesai' else None
        db.session.commit()

        aksi = 'selesai_target' if new_status == 'Selesai' else 'buka_target'
        log_activity(current_user.id, aksi, f'{goal.title} -> {new_status}')

        if wants_json():
            today_str = date.today().strftime('%Y-%m-%d')
            stats = _compute_dashboard_stats(current_user.id, today_str)
            return jsonify({
                'ok': True,
                'id': goal.id,
                'status': new_status,
                'message': f'Target "{goal.title}" ditandai {new_status}.',
                'stats': stats,
            })

        return redirect(request.referrer or url_for('index'))

    @app.route('/goals/delete/<int:goal_id>', methods=['POST'])
    @login_required
    def delete_goal(goal_id):
        goal = DailyTarget.query.filter_by(id=goal_id, user_id=current_user.id).first()
        if not goal:
            if wants_json():
                return jsonify({'ok': False, 'error': 'Target tidak ditemukan.'}), 404
            flash('Target tidak ditemukan.', 'warning')
            return redirect(request.referrer or url_for('index'))

        title = goal.title
        db.session.delete(goal)
        db.session.commit()
        log_activity(current_user.id, 'hapus_target', title)

        if wants_json():
            today_str = date.today().strftime('%Y-%m-%d')
            stats = _compute_dashboard_stats(current_user.id, today_str)
            return jsonify({
                'ok': True,
                'id': goal_id,
                'message': 'Target berhasil dihapus.',
                'stats': stats,
            })

        flash('Target berhasil dihapus.', 'info')
        return redirect(request.referrer or url_for('index'))

    # --- LOG PROGRESS / CATAT SESI BELAJAR ---
    @app.route('/logs/add', methods=['POST'])
    @login_required
    def add_log():
        log_date = (request.form.get('log_date') or date.today().strftime('%Y-%m-%d')).strip()
        subject = (request.form.get('subject') or '').strip()
        duration_minutes = request.form.get('duration_minutes', type=int)
        notes = (request.form.get('notes') or '').strip()

        if not subject or not duration_minutes or duration_minutes <= 0:
            msg = 'Subjek dan durasi belajar wajib diisi dengan benar.'
            if wants_json():
                return jsonify({'ok': False, 'error': msg}), 400
            flash(msg, 'warning')
            return redirect(request.referrer or url_for('index'))

        session_item = StudySession(
            user_id=current_user.id,
            log_date=log_date,
            subject=subject,
            duration_minutes=duration_minutes,
            notes=notes,
        )
        db.session.add(session_item)
        db.session.commit()
        log_activity(current_user.id, 'catat_sesi', f'{subject} selama {duration_minutes} menit ({log_date})')

        if wants_json():
            return jsonify({
                'ok': True,
                'message': f'Log belajar {duration_minutes} menit berhasil dicatat!',
            })

        flash(f'Log belajar {duration_minutes} menit berhasil dicatat!', 'success')
        return redirect(request.referrer or url_for('index'))

    # --- KALENDER & PENGINGAT ---
    @app.route('/calendar')
    @login_required
    def view_calendar():
        year = request.args.get('year', date.today().year, type=int)
        month = request.args.get('month', date.today().month, type=int)
        if month < 1 or month > 12:
            month = date.today().month

        first_day = date(year, month, 1)
        last_day_num = calendar.monthrange(year, month)[1]
        last_day = date(year, month, last_day_num)

        tasks_in_month = (
            Task.query
            .filter(
                Task.user_id == current_user.id,
                Task.deadline.between(first_day.strftime('%Y-%m-%d'), last_day.strftime('%Y-%m-%d')),
            )
            .order_by(Task.deadline.asc())
            .all()
        )

        tasks_by_date = {}
        for t in tasks_in_month:
            tasks_by_date.setdefault(t.deadline, []).append(t)

        all_schedules = (
            Schedule.query
            .filter_by(user_id=current_user.id)
            .order_by(Schedule.start_time.asc())
            .all()
        )
        schedules_by_day = {day: [] for day in DAYS_OF_WEEK}
        for s in all_schedules:
            if s.day_of_week in schedules_by_day:
                schedules_by_day[s.day_of_week].append(s)

        cal = calendar.Calendar(firstweekday=0)
        month_weeks = cal.monthdatescalendar(year, month)

        prev_month = month - 1 if month > 1 else 12
        prev_year = year if month > 1 else year - 1
        next_month = month + 1 if month < 12 else 1
        next_year = year if month < 12 else year + 1

        return render_template(
            'calendar.html',
            year=year,
            month=month,
            month_name=MONTH_NAMES_ID[month],
            month_weeks=month_weeks,
            today=date.today(),
            tasks_by_date=tasks_by_date,
            schedules_by_day=schedules_by_day,
            prev_month=prev_month,
            prev_year=prev_year,
            next_month=next_month,
            next_year=next_year,
            days_of_week=DAYS_OF_WEEK,
            get_indonesian_day_name=get_indonesian_day_name,
        )

    # --- RIWAYAT AKTIVITAS ---
    @app.route('/activity-logs')
    @login_required
    def activity_logs():
        filter_aksi = (request.args.get('aksi') or '').strip()
        query = ActivityLog.query.filter_by(user_id=current_user.id)
        if filter_aksi:
            query = query.filter_by(aksi=filter_aksi)
        logs = query.order_by(ActivityLog.timestamp.desc()).limit(100).all()

        available_actions = [
            row[0]
            for row in db.session.query(ActivityLog.aksi)
            .filter_by(user_id=current_user.id)
            .distinct()
            .order_by(ActivityLog.aksi.asc())
            .all()
        ]
        return render_template(
            'activity_logs.html',
            logs=logs,
            filter_aksi=filter_aksi,
            available_actions=available_actions,
        )

    return app


app = create_app()

if __name__ == '__main__':
    print('Menjalankan Study Planner (Multi-User)...')
    print('Akses lokal: http://127.0.0.1:5000')
    app.run(host='0.0.0.0', port=5000, debug=True)
