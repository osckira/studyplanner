import secrets
from datetime import timedelta

from flask import flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from database import claim_legacy_data
from models import LoginAttempt, PasswordReset, User, db, utcnow_naive
from utils import (
    check_password_strength,
    get_client_ip,
    hash_token,
    is_safe_url,
    is_smtp_configured,
    is_valid_email,
    is_valid_phone,
    log_activity,
    normalize_phone,
    send_reset_email,
)


def _attempt_keys(identifier):
    ip = get_client_ip()
    ident = (identifier or '').strip().lower()
    keys = [f'ip:{ip}']
    if ident:
        keys.append(f'acct:{ident}')
    return keys


def _is_locked(identifier):
    now = utcnow_naive()
    for key in _attempt_keys(identifier):
        rec = LoginAttempt.query.filter_by(key=key).first()
        if rec and rec.locked_until:
            if rec.locked_until > now:
                wait_sec = int((rec.locked_until - now).total_seconds())
                return True, max(1, (wait_sec + 59) // 60)
            rec.attempts = 0
            rec.locked_until = None
            db.session.commit()
    return False, 0


def _record_fail(identifier, max_attempts, lock_minutes):
    now = utcnow_naive()
    # Batas per akun lebih ketat daripada per IP agar satu jaringan Wi-Fi tetap aman
    limits = {
        f'acct:{(identifier or "").strip().lower()}': max_attempts,
        f'ip:{get_client_ip()}': max_attempts * 3,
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
            rec.locked_until = now + timedelta(minutes=lock_minutes)
            locked_now = True
    db.session.commit()
    return locked_now


def _clear_fails(identifier):
    for key in _attempt_keys(identifier):
        rec = LoginAttempt.query.filter_by(key=key).first()
        if rec:
            rec.attempts = 0
            rec.locked_until = None
    db.session.commit()


def register_auth_routes(app):
    """Mendaftarkan seluruh route autentikasi ke aplikasi Flask."""

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('index'))

        next_url = request.args.get('next') or request.form.get('next') or ''
        identifier = ''

        if request.method == 'POST':
            identifier = (request.form.get('identifier') or '').strip()
            password = request.form.get('password') or ''
            remember = bool(request.form.get('remember'))

            max_attempts = app.config.get('MAX_LOGIN_ATTEMPTS', 5)
            lock_minutes = app.config.get('LOGIN_LOCKOUT_MINUTES', 5)

            locked, wait_min = _is_locked(identifier)
            if locked:
                flash(f'Terlalu banyak percobaan login gagal. Coba lagi dalam {wait_min} menit.', 'error')
                return render_template('login.html', identifier=identifier, next_url=next_url), 429

            if not identifier or not password:
                flash('Email atau nomor HP dan password wajib diisi.', 'error')
                return render_template('login.html', identifier=identifier, next_url=next_url), 400

            user = None
            if '@' in identifier:
                user = User.query.filter_by(email=identifier.lower()).first()
            else:
                phone = normalize_phone(identifier)
                if phone:
                    user = User.query.filter_by(phone=phone).first()

            if user and user.check_password(password):
                _clear_fails(identifier)
                user.last_login = utcnow_naive()
                db.session.commit()

                session.permanent = True
                login_user(user, remember=remember)
                log_activity(user.id, 'login', f'Masuk dari IP {get_client_ip()}')

                flash(f'Selamat datang kembali, {user.nama}!', 'success')
                if next_url and is_safe_url(next_url):
                    return redirect(next_url)
                return redirect(url_for('index'))

            locked_now = _record_fail(identifier, max_attempts, lock_minutes)
            if user:
                log_activity(user.id, 'login_gagal', f'Password salah dari IP {get_client_ip()}')

            if locked_now:
                flash(f'Terlalu banyak percobaan gagal ({max_attempts}x). Tunggu {lock_minutes} menit.', 'error')
                return render_template('login.html', identifier=identifier, next_url=next_url), 429

            flash('Email/HP atau password salah.', 'error')
            return render_template('login.html', identifier=identifier, next_url=next_url), 401

        return render_template('login.html', identifier=identifier, next_url=next_url)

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
            confirm = request.form.get('confirm_password') or ''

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

            ok_pw, pw_msg = check_password_strength(password)
            if not ok_pw:
                errors.append(pw_msg)
            elif password != confirm:
                errors.append('Konfirmasi password tidak cocok.')

            if not errors:
                if User.query.filter_by(email=email).first():
                    errors.append('Email ini sudah terdaftar. Silakan masuk atau pakai email lain.')
                if phone and User.query.filter_by(phone=phone).first():
                    errors.append('Nomor HP ini sudah dipakai akun lain.')

            if errors:
                for err in errors:
                    flash(err, 'error')
                return render_template('register.html', form_data=form_data, next_url=next_url), 400

            user = User(nama=nama, email=email, phone=phone)
            user.set_password(password)
            user.last_login = utcnow_naive()
            db.session.add(user)
            db.session.commit()

            log_activity(user.id, 'daftar', 'Pendaftaran akun baru berhasil.')
            migrated = claim_legacy_data(user)

            session.permanent = True
            login_user(user, remember=False)
            if migrated > 0:
                flash(f'Akun berhasil dibuat! {migrated} data lama otomatis masuk ke akunmu.', 'success')
            else:
                flash(f'Selamat datang di Study Planner, {user.nama}!', 'success')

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

        fallback_url = None
        smtp_ready = is_smtp_configured()

        if request.method == 'POST':
            email = (request.form.get('email') or '').strip().lower()
            if not is_valid_email(email):
                flash('Masukkan alamat email yang valid.', 'error')
                return render_template(
                    'forgot_password.html', email=email, smtp_ready=smtp_ready, fallback_reset_url=None
                ), 400

            user = User.query.filter_by(email=email).first()
            if user:
                PasswordReset.query.filter_by(user_id=user.id, used=False).update({'used': True})

                raw_token = secrets.token_urlsafe(32)
                expires_at = utcnow_naive() + timedelta(minutes=app.config.get('RESET_TOKEN_EXPIRES_MINUTES', 30))
                db.session.add(PasswordReset(
                    token=hash_token(raw_token),
                    user_id=user.id,
                    expires_at=expires_at,
                    used=False,
                ))
                db.session.commit()

                reset_url = url_for('reset_password', token=raw_token, _external=True)
                sent, info = send_reset_email(user.email, user.nama, reset_url)

                if sent:
                    log_activity(user.id, 'lupa_password', 'Tautan reset password dikirim lewat email.')
                    flash('Jika email terdaftar, tautan reset password sudah dikirim ke inbox kamu.', 'success')
                else:
                    log_activity(user.id, 'lupa_password', f'Mode fallback reset ({info}).')
                    if not smtp_ready:
                        fallback_url = reset_url
                        flash('SMTP email belum diatur. Pakai tautan mode fallback di bawah ini.', 'warning')
                    else:
                        flash('Gagal mengirim email SMTP. Cek pengaturan Gmail App Password.', 'error')
            else:
                flash('Jika email terdaftar, instruksi reset password sudah diproses.', 'info')

            return render_template(
                'forgot_password.html', email=email, smtp_ready=smtp_ready, fallback_reset_url=fallback_url
            )

        return render_template(
            'forgot_password.html', email='', smtp_ready=smtp_ready, fallback_reset_url=fallback_url
        )

    @app.route('/reset-password/<token>', methods=['GET', 'POST'])
    def reset_password(token):
        record = PasswordReset.query.filter_by(token=hash_token(token), used=False).first()
        if not record or record.expires_at < utcnow_naive():
            flash('Tautan reset password tidak valid atau sudah kedaluwarsa.', 'error')
            return redirect(url_for('forgot_password'))

        if request.method == 'POST':
            password = request.form.get('password') or ''
            confirm = request.form.get('confirm_password') or ''

            ok_pw, pw_msg = check_password_strength(password)
            if not ok_pw:
                flash(pw_msg, 'error')
                return render_template('reset_password.html', token=token), 400
            if password != confirm:
                flash('Konfirmasi password tidak cocok.', 'error')
                return render_template('reset_password.html', token=token), 400

            user = db.session.get(User, record.user_id)
            if not user:
                flash('Akun tidak ditemukan.', 'error')
                return redirect(url_for('forgot_password'))

            user.set_password(password)
            record.used = True
            _clear_fails(user.email)
            if user.phone:
                _clear_fails(user.phone)
            db.session.commit()

            log_activity(user.id, 'reset_password', 'Password diperbarui lewat tautan reset.')
            flash('Password berhasil diubah! Silakan masuk dengan password barumu.', 'success')
            return redirect(url_for('login'))

        return render_template('reset_password.html', token=token)

    @app.route('/help')
    def help_page():
        return render_template('help.html')
