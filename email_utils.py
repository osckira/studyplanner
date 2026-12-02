import smtplib
from email.message import EmailMessage
from flask import current_app


def is_smtp_configured():
    """Cek apakah kredensial SMTP sudah diisi di environment variable."""
    username = current_app.config.get('MAIL_USERNAME', '').strip()
    password = current_app.config.get('MAIL_PASSWORD', '').strip()
    return bool(username and password)


def send_password_reset_email(recipient_email, recipient_name, reset_url):
    """
    Mengirim email reset password melalui SMTP.
    Mengembalikan tuple (sent: bool, info: str).
    Jika SMTP belum diatur, mengembalikan (False, 'SMTP_NOT_CONFIGURED').
    """
    if not is_smtp_configured():
        return False, 'SMTP_NOT_CONFIGURED'

    server_host = current_app.config.get('MAIL_SERVER', 'smtp.gmail.com')
    server_port = current_app.config.get('MAIL_PORT', 587)
    use_tls = current_app.config.get('MAIL_USE_TLS', True)
    username = current_app.config.get('MAIL_USERNAME')
    password = current_app.config.get('MAIL_PASSWORD')
    sender = current_app.config.get('MAIL_DEFAULT_SENDER') or username
    expires_min = current_app.config.get('RESET_TOKEN_EXPIRES_MINUTES', 30)

    msg = EmailMessage()
    msg['Subject'] = 'Reset Password Akun Study Planner'
    msg['From'] = sender
    msg['To'] = recipient_email

    body = (
        f"Halo {recipient_name},\n\n"
        f"Kami menerima permintaan untuk mereset password akun Study Planner kamu.\n"
        f"Silakan buka tautan berikut dalam {expires_min} menit untuk membuat password baru:\n\n"
        f"{reset_url}\n\n"
        f"Jika kamu tidak merasa meminta reset password, abaikan saja email ini.\n\n"
        f"Salam,\nTim Study Planner"
    )
    msg.set_content(body)

    try:
        with smtplib.SMTP(server_host, server_port, timeout=15) as smtp:
            if use_tls:
                smtp.starttls()
            smtp.login(username, password)
            smtp.send_message(msg)
        return True, 'OK'
    except Exception as exc:
        current_app.logger.warning('Gagal mengirim email SMTP: %s', exc)
        return False, str(exc)
