from datetime import datetime
from sqlalchemy import inspect, text
from models import db, utcnow_naive, User, Schedule, Task, DailyTarget, StudySession, ActivityLog


def _parse_dt(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.strptime(str(val), fmt)
        except ValueError:
            continue
    return None


def _ensure_legacy_schema_and_migrate():
    """
    Memeriksa tabel lama (study_schedules, tasks, daily_goals, study_logs)
    dan memigrasikannya secara aman ke skema baru tanpa menghapus data yang ada.
    """
    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())

    # 1. Jika tabel 'tasks' lama sudah ada tetapi belum punya kolom 'user_id', tambahkan kolomnya
    if 'tasks' in existing_tables:
        task_cols = {col['name'] for col in inspector.get_columns('tasks')}
        if 'user_id' not in task_cols:
            with db.engine.begin() as conn:
                conn.execute(text('ALTER TABLE tasks ADD COLUMN user_id INTEGER'))

    # Pastikan semua tabel baru terbuat
    db.create_all()

    # Refresh daftar tabel
    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())

    first_user = User.query.order_by(User.id.asc()).first()
    owner_id = first_user.id if first_user else None

    tables_to_rename = []

    # 2. Migrasi data tabel lama -> tabel baru jika tabel baru masih kosong
    if 'study_schedules' in existing_tables and Schedule.query.count() == 0:
        with db.engine.connect() as conn:
            rows = conn.execute(text(
                'SELECT day_of_week, start_time, end_time, subject, topic, notes FROM study_schedules'
            )).mappings().all()
        for r in rows:
            db.session.add(Schedule(
                user_id=owner_id,
                day_of_week=r['day_of_week'],
                start_time=r['start_time'],
                end_time=r['end_time'],
                subject=r['subject'],
                topic=r['topic'],
                notes=r['notes'],
            ))
        tables_to_rename.append(('study_schedules', '_migrated_study_schedules'))

    if 'daily_goals' in existing_tables and DailyTarget.query.count() == 0:
        with db.engine.connect() as conn:
            rows = conn.execute(text(
                'SELECT goal_date, title, target_minutes, status, completed_at FROM daily_goals'
            )).mappings().all()
        for r in rows:
            db.session.add(DailyTarget(
                user_id=owner_id,
                goal_date=str(r['goal_date']),
                title=r['title'],
                target_minutes=r['target_minutes'] or 60,
                status=r['status'] or 'Belum Selesai',
                completed_at=_parse_dt(r['completed_at']),
            ))
        tables_to_rename.append(('daily_goals', '_migrated_daily_goals'))

    if 'study_logs' in existing_tables and StudySession.query.count() == 0:
        with db.engine.connect() as conn:
            rows = conn.execute(text(
                'SELECT log_date, subject, duration_minutes, notes, created_at FROM study_logs'
            )).mappings().all()
        for r in rows:
            db.session.add(StudySession(
                user_id=owner_id,
                log_date=str(r['log_date']),
                subject=r['subject'],
                duration_minutes=r['duration_minutes'],
                notes=r['notes'],
                created_at=_parse_dt(r['created_at']) or utcnow_naive(),
            ))
        tables_to_rename.append(('study_logs', '_migrated_study_logs'))

    db.session.commit()
    db.session.close()

    if tables_to_rename:
        with db.engine.begin() as conn:
            for old_name, new_name in tables_to_rename:
                if new_name not in existing_tables:
                    conn.execute(text(f'ALTER TABLE {old_name} RENAME TO {new_name}'))


def claim_legacy_data_for_first_user(user):
    """
    Saat akun pertama terdaftar, seluruh data lama (user_id IS NULL)
    otomatis dipindahkan menjadi milik akun pertama tersebut.
    """
    if User.query.count() != 1:
        return 0

    migrated_count = 0
    for model in (Schedule, Task, DailyTarget, StudySession):
        orphans = model.query.filter(model.user_id.is_(None)).all()
        for item in orphans:
            item.user_id = user.id
            migrated_count += 1

    if migrated_count > 0:
        db.session.add(ActivityLog(
            user_id=user.id,
            aksi='migrasi_data',
            detail=f'{migrated_count} data jadwal, tugas, target, dan sesi belajar lama dimigrasikan ke akun ini.'
        ))
        db.session.commit()
    return migrated_count


def init_db(app=None):
    """Inisialisasi database SQLAlchemy dan jalankan migrasi data lama."""
    if app is not None:
        with app.app_context():
            _ensure_legacy_schema_and_migrate()
    else:
        _ensure_legacy_schema_and_migrate()
