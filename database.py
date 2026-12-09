from datetime import datetime
from sqlalchemy import inspect, text
from models import ActivityLog, DailyTarget, Schedule, StudySession, Task, User, db, utcnow_naive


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


def migrate_legacy_data():
    """Memindahkan data tabel versi lama ke skema baru tanpa menghapus data."""
    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())

    # Tabel tasks lama belum punya user_id, tambahkan kolomnya dulu sebelum create_all
    if 'tasks' in existing_tables:
        task_cols = {col['name'] for col in inspector.get_columns('tasks')}
        if 'user_id' not in task_cols:
            with db.engine.begin() as conn:
                conn.execute(text('ALTER TABLE tasks ADD COLUMN user_id INTEGER'))

    db.create_all()

    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())

    first_user = User.query.order_by(User.id.asc()).first()
    owner_id = first_user.id if first_user else None
    tables_to_rename = []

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

    # Rename dilakukan setelah session commit agar SQLite tidak lock
    if tables_to_rename:
        with db.engine.begin() as conn:
            for old_name, new_name in tables_to_rename:
                if new_name not in existing_tables:
                    conn.execute(text(f'ALTER TABLE {old_name} RENAME TO {new_name}'))


def claim_legacy_data(user):
    """Memindahkan data lama (user_id NULL) ke akun pertama yang mendaftar."""
    if User.query.count() != 1:
        return 0

    count = 0
    for model in (Schedule, Task, DailyTarget, StudySession):
        orphans = model.query.filter(model.user_id.is_(None)).all()
        for item in orphans:
            item.user_id = user.id
            count += 1

    if count > 0:
        db.session.add(ActivityLog(
            user_id=user.id,
            aksi='migrasi_data',
            detail=f'{count} data jadwal, tugas, target, dan sesi belajar lama dipindahkan ke akun ini.',
        ))
        db.session.commit()
    return count


def init_db(app=None):
    """Inisialisasi tabel database dan migrasi data lama."""
    if app is not None:
        with app.app_context():
            migrate_legacy_data()
    else:
        migrate_legacy_data()
