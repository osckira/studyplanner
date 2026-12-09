from datetime import date, timedelta

from flask import Flask, flash, jsonify, redirect, request, url_for
from flask_login import LoginManager
from flask_wtf.csrf import CSRFError, CSRFProtect

from config import Config
from database import init_db
from models import User, db
from routes import register_auth_routes, register_planner_routes
from utils import MONTH_NAMES_ID, wants_json


def create_app(config_class=Config):
    """Membuat dan mengonfigurasi instance aplikasi Flask."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    CSRFProtect(app)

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
        next_path = request.full_path if request.query_string else request.path
        return redirect(url_for('login', next=next_path))

    @app.errorhandler(CSRFError)
    def handle_csrf_error(_err):
        if wants_json():
            return jsonify({'ok': False, 'error': 'Token keamanan tidak valid. Muat ulang halaman.'}), 400
        flash('Sesi formulir kedaluwarsa. Silakan coba kirim ulang.', 'warning')
        return redirect(request.referrer or url_for('login'))

    @app.template_filter('format_wib')
    def format_wib(dt):
        if not dt:
            return '-'
        wib = dt + timedelta(hours=7)
        return f"{wib.day:02d} {MONTH_NAMES_ID[wib.month][:3]} {wib.year} {wib.strftime('%H:%M')} WIB"

    @app.context_processor
    def inject_globals():
        return {'today_str': date.today().strftime('%Y-%m-%d')}

    init_db(app)
    register_auth_routes(app)
    register_planner_routes(app)

    return app


app = create_app()

if __name__ == '__main__':
    print('Menjalankan Study Planner di http://127.0.0.1:5000')
    app.run(host='0.0.0.0', port=5000, debug=True)
