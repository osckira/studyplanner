import calendar
from datetime import date, timedelta

from flask import flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import ActivityLog, DailyTarget, Schedule, StudySession, Task, db, utcnow_naive
from utils import (
    DAYS_OF_WEEK,
    MONTH_NAMES_ID,
    format_date_id,
    get_day_name_id,
    get_user_stats,
    log_activity,
    wants_json,
)


def _json_or_redirect(ok, message, fallback_endpoint, status=200, extra=None):
    if wants_json():
        payload = {'ok': ok}
        payload['message' if ok else 'error'] = message
        if extra:
            payload.update(extra)
        return jsonify(payload), status
    if message:
        flash(message, 'success' if ok else 'warning')
    return redirect(request.referrer or url_for(fallback_endpoint))


def register_planner_routes(app):
    """Mendaftarkan seluruh route Study Planner (wajib login dan terfilter per user)."""

    @app.route('/')
    @login_required
    def index():
        today = date.today()
        today_str = today.strftime('%Y-%m-%d')
        today_name = get_day_name_id(today)

        today_schedules = (
            Schedule.query
            .filter_by(user_id=current_user.id, day_of_week=today_name)
            .order_by(Schedule.start_time.asc())
            .all()
        )
        today_goals = (
            DailyTarget.query
            .filter_by(user_id=current_user.id, goal_date=today_str)
            .order_by(DailyTarget.id.desc())
            .all()
        )
        all_tasks = (
            Task.query
            .filter_by(user_id=current_user.id)
            .order_by(db.case((Task.status == 'Belum Selesai', 1), else_=2), Task.deadline.asc())
            .all()
        )

        stats = get_user_stats(current_user.id, today_str)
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
        logs_map = {row.log_date: row.total_min for row in logs_rows}

        weekly_progress = []
        total_week_min = 0
        for i in range(7):
            d = start_week + timedelta(days=i)
            d_str = d.strftime('%Y-%m-%d')
            mins = logs_map.get(d_str, 0)
            total_week_min += mins
            weekly_progress.append({
                'date': d_str,
                'day_name': get_day_name_id(d),
                'short_date': d.strftime('%d/%m'),
                'minutes': mins,
                'hours': round(mins / 60.0, 1),
                'is_today': d == today,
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
            today_day_name=today_name,
            today_formatted=format_date_id(today),
            today_schedules=today_schedules,
            today_goals=today_goals,
            all_tasks=all_tasks,
            urgent_tasks=urgent_tasks,
            weekly_progress=weekly_progress,
            total_week_hours=round(total_week_min / 60.0, 1),
            top_subjects=top_subjects,
            days_of_week=DAYS_OF_WEEK,
            **stats,
        )

    @app.route('/schedules')
    @login_required
    def schedules():
        rows = (
            Schedule.query
            .filter_by(user_id=current_user.id)
            .order_by(Schedule.start_time.asc())
            .all()
        )
        by_day = {day: [] for day in DAYS_OF_WEEK}
        for row in rows:
            if row.day_of_week in by_day:
                by_day[row.day_of_week].append(row)

        return render_template('schedules.html', schedules_by_day=by_day, days_of_week=DAYS_OF_WEEK)

    @app.route('/schedules/add', methods=['POST'])
    @login_required
    def add_schedule():
        day = (request.form.get('day_of_week') or '').strip()
        start = (request.form.get('start_time') or '').strip()
        end = (request.form.get('end_time') or '').strip()
        subject = (request.form.get('subject') or '').strip()
        topic = (request.form.get('topic') or '').strip()
        notes = (request.form.get('notes') or '').strip()

        if day not in DAYS_OF_WEEK or not start or not end or not subject:
            return _json_or_redirect(False, 'Lengkapi hari, jam, dan mata pelajaran.', 'schedules', 400)

        item = Schedule(
            user_id=current_user.id,
            day_of_week=day,
            start_time=start,
            end_time=end,
            subject=subject,
            topic=topic,
            notes=notes,
        )
        db.session.add(item)
        db.session.commit()
        log_activity(current_user.id, 'tambah_jadwal', f'{day} {start}-{end}: {subject}')

        return _json_or_redirect(
            True,
            'Jadwal belajar berhasil ditambahkan!',
            'schedules',
            extra={
                'schedule': {
                    'id': item.id,
                    'day_of_week': item.day_of_week,
                    'start_time': item.start_time,
                    'end_time': item.end_time,
                    'subject': item.subject,
                    'topic': item.topic or '',
                    'notes': item.notes or '',
                    'delete_url': url_for('delete_schedule', schedule_id=item.id),
                }
            },
        )

    @app.route('/schedules/delete/<int:schedule_id>', methods=['POST'])
    @login_required
    def delete_schedule(schedule_id):
        item = Schedule.query.filter_by(id=schedule_id, user_id=current_user.id).first()
        if not item:
            return _json_or_redirect(False, 'Jadwal tidak ditemukan.', 'schedules', 404)

        detail = f'{item.day_of_week} {item.start_time}-{item.end_time}: {item.subject}'
        db.session.delete(item)
        db.session.commit()
        log_activity(current_user.id, 'hapus_jadwal', detail)

        return _json_or_redirect(True, 'Jadwal belajar dihapus.', 'schedules', extra={'id': schedule_id})

    @app.route('/tasks')
    @login_required
    def tasks():
        all_tasks = (
            Task.query
            .filter_by(user_id=current_user.id)
            .order_by(db.case((Task.status == 'Belum Selesai', 1), else_=2), Task.deadline.asc())
            .all()
        )
        return render_template('tasks.html', tasks=all_tasks, today=date.today().strftime('%Y-%m-%d'))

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
            return _json_or_redirect(False, 'Judul tugas dan deadline wajib diisi.', 'tasks', 400)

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

        today_str = date.today().strftime('%Y-%m-%d')
        return _json_or_redirect(
            True,
            'Tugas baru berhasil disimpan!',
            'tasks',
            extra={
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
                'stats': get_user_stats(current_user.id, today_str),
            },
        )

    @app.route('/tasks/edit/<int:task_id>', methods=['POST'])
    @login_required
    def edit_task(task_id):
        task = Task.query.filter_by(id=task_id, user_id=current_user.id).first()
        if not task:
            return _json_or_redirect(False, 'Tugas tidak ditemukan.', 'tasks', 404)

        title = (request.form.get('title') or '').strip()
        subject = (request.form.get('subject') or '').strip()
        deadline = (request.form.get('deadline') or '').strip()
        priority = request.form.get('priority') or task.priority
        if priority not in ('Rendah', 'Sedang', 'Tinggi'):
            priority = 'Sedang'

        if not title or not deadline:
            return _json_or_redirect(False, 'Judul dan deadline tugas wajib diisi.', 'tasks', 400)

        task.title = title
        task.subject = subject
        task.deadline = deadline
        task.priority = priority
        db.session.commit()
        log_activity(current_user.id, 'edit_tugas', f'{title} (Deadline: {deadline})')

        return _json_or_redirect(
            True,
            'Tugas berhasil diperbarui!',
            'tasks',
            extra={
                'task': {
                    'id': task.id,
                    'title': task.title,
                    'subject': task.subject or '',
                    'deadline': task.deadline,
                    'priority': task.priority,
                    'status': task.status,
                }
            },
        )

    @app.route('/tasks/toggle/<int:task_id>', methods=['POST'])
    @login_required
    def toggle_task(task_id):
        task = Task.query.filter_by(id=task_id, user_id=current_user.id).first()
        if not task:
            return _json_or_redirect(False, 'Tugas tidak ditemukan.', 'tasks', 404)

        new_status = 'Selesai' if task.status == 'Belum Selesai' else 'Belum Selesai'
        task.status = new_status
        task.completed_at = utcnow_naive() if new_status == 'Selesai' else None
        db.session.commit()

        aksi = 'selesai_tugas' if new_status == 'Selesai' else 'buka_tugas'
        log_activity(current_user.id, aksi, f'{task.title} -> {new_status}')

        if wants_json():
            today_str = date.today().strftime('%Y-%m-%d')
            return jsonify({
                'ok': True,
                'id': task.id,
                'status': new_status,
                'message': f'Tugas "{task.title}" ditandai {new_status}.',
                'stats': get_user_stats(current_user.id, today_str),
            })
        return redirect(request.referrer or url_for('tasks'))

    @app.route('/tasks/delete/<int:task_id>', methods=['POST'])
    @login_required
    def delete_task(task_id):
        task = Task.query.filter_by(id=task_id, user_id=current_user.id).first()
        if not task:
            return _json_or_redirect(False, 'Tugas tidak ditemukan.', 'tasks', 404)

        title = task.title
        db.session.delete(task)
        db.session.commit()
        log_activity(current_user.id, 'hapus_tugas', title)

        today_str = date.today().strftime('%Y-%m-%d')
        return _json_or_redirect(
            True,
            'Tugas telah dihapus.',
            'tasks',
            extra={'id': task_id, 'stats': get_user_stats(current_user.id, today_str)},
        )

    @app.route('/goals/add', methods=['POST'])
    @login_required
    def add_goal():
        title = (request.form.get('title') or '').strip()
        minutes = request.form.get('target_minutes', 60, type=int) or 60
        goal_date = (request.form.get('goal_date') or date.today().strftime('%Y-%m-%d')).strip()

        if not title:
            return _json_or_redirect(False, 'Judul target tidak boleh kosong.', 'index', 400)

        goal = DailyTarget(
            user_id=current_user.id,
            goal_date=goal_date,
            title=title,
            target_minutes=max(5, minutes),
            status='Belum Selesai',
        )
        db.session.add(goal)
        db.session.commit()
        log_activity(current_user.id, 'tambah_target', f'{title} ({goal.target_minutes} mnt)')

        today_str = date.today().strftime('%Y-%m-%d')
        return _json_or_redirect(
            True,
            'Target harian berhasil ditambahkan!',
            'index',
            extra={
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
                'stats': get_user_stats(current_user.id, today_str),
            },
        )

    @app.route('/goals/toggle/<int:goal_id>', methods=['POST'])
    @login_required
    def toggle_goal(goal_id):
        goal = DailyTarget.query.filter_by(id=goal_id, user_id=current_user.id).first()
        if not goal:
            return _json_or_redirect(False, 'Target tidak ditemukan.', 'index', 404)

        new_status = 'Selesai' if goal.status == 'Belum Selesai' else 'Belum Selesai'
        goal.status = new_status
        goal.completed_at = utcnow_naive() if new_status == 'Selesai' else None
        db.session.commit()

        aksi = 'selesai_target' if new_status == 'Selesai' else 'buka_target'
        log_activity(current_user.id, aksi, f'{goal.title} -> {new_status}')

        if wants_json():
            today_str = date.today().strftime('%Y-%m-%d')
            return jsonify({
                'ok': True,
                'id': goal.id,
                'status': new_status,
                'message': f'Target "{goal.title}" ditandai {new_status}.',
                'stats': get_user_stats(current_user.id, today_str),
            })
        return redirect(request.referrer or url_for('index'))

    @app.route('/goals/delete/<int:goal_id>', methods=['POST'])
    @login_required
    def delete_goal(goal_id):
        goal = DailyTarget.query.filter_by(id=goal_id, user_id=current_user.id).first()
        if not goal:
            return _json_or_redirect(False, 'Target tidak ditemukan.', 'index', 404)

        title = goal.title
        db.session.delete(goal)
        db.session.commit()
        log_activity(current_user.id, 'hapus_target', title)

        today_str = date.today().strftime('%Y-%m-%d')
        return _json_or_redirect(
            True,
            'Target dihapus.',
            'index',
            extra={'id': goal_id, 'stats': get_user_stats(current_user.id, today_str)},
        )

    @app.route('/logs/add', methods=['POST'])
    @login_required
    def add_log():
        log_date = (request.form.get('log_date') or date.today().strftime('%Y-%m-%d')).strip()
        subject = (request.form.get('subject') or '').strip()
        minutes = request.form.get('duration_minutes', type=int)
        notes = (request.form.get('notes') or '').strip()

        if not subject or not minutes or minutes <= 0:
            return _json_or_redirect(False, 'Subjek dan durasi belajar wajib diisi.', 'index', 400)

        entry = StudySession(
            user_id=current_user.id,
            log_date=log_date,
            subject=subject,
            duration_minutes=minutes,
            notes=notes,
        )
        db.session.add(entry)
        db.session.commit()
        log_activity(current_user.id, 'catat_sesi', f'{subject} selama {minutes} menit ({log_date})')

        return _json_or_redirect(True, f'Log belajar {minutes} menit dicatat!', 'index')

    @app.route('/calendar')
    @login_required
    def view_calendar():
        year = request.args.get('year', date.today().year, type=int)
        month = request.args.get('month', date.today().month, type=int)
        if month < 1 or month > 12:
            month = date.today().month

        first_day = date(year, month, 1)
        last_day = date(year, month, calendar.monthrange(year, month)[1])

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

        schedules_list = (
            Schedule.query
            .filter_by(user_id=current_user.id)
            .order_by(Schedule.start_time.asc())
            .all()
        )
        schedules_by_day = {day: [] for day in DAYS_OF_WEEK}
        for s in schedules_list:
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
            get_indonesian_day_name=get_day_name_id,
        )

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
