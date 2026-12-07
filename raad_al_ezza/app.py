import os
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db, init_db

# ═══════════════════════════════════════════════════════════════
# App initialization
# ═══════════════════════════════════════════════════════════════
app = Flask(__name__)

# SECRET_KEY — اگر تنظیم نشده بود، یک مقدار امن بساز
_sk = os.environ.get('SECRET_KEY')
if not _sk:
    _sk = os.urandom(32)
    print("[WARN] SECRET_KEY not set. Using random (sessions reset on restart).")
app.secret_key = _sk

app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)

# ═══════════════════════════════════════════════════════════════
# ✱✱✱ مهم: DB را در سطح ماژول init کن (Gunicorn اجرا می‌کند) ✱✱✱
# ═══════════════════════════════════════════════════════════════
try:
    init_db()
    print("[OK] Database initialized at startup.")
except Exception as e:
    print(f"[FATAL] Database init failed: {e}")
    raise

# ═══════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════
LOGIN_ATTEMPTS = {}
MAX_ATTEMPTS = 5
LOCK_SECONDS = 300


def now():
    return datetime.now().isoformat(timespec='seconds')


def log_event(event_type, description, actor='system'):
    conn = get_db()
    conn.execute(
        "INSERT INTO activity_log(event_type, description, actor, created_at) VALUES(?,?,?,?)",
        (event_type, description, actor, now())
    )
    conn.commit()
    conn.close()


def get_stats():
    conn = get_db()
    rows = conn.execute("SELECT key, value, updated_at FROM stats").fetchall()
    conn.close()
    return {r['key']: {'value': r['value'], 'updated_at': r['updated_at']} for r in rows}


def get_settings():
    conn = get_db()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    return {r['key']: r['value'] for r in rows}


def president_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get('president_logged_in'):
            return redirect(url_for('president_login'))
        return f(*a, **kw)
    return wrapper


def csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = os.urandom(24).hex()
    return session['csrf_token']


def verify_csrf():
    token = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
    if not token or token != session.get('csrf_token'):
        abort(400, "CSRF token invalid")


app.jinja_env.globals['csrf_token'] = csrf_token


# ═══════════════════════════════════════════════════════════════
# Public routes
# ═══════════════════════════════════════════════════════════════
@app.route('/')
def index():
    conn = get_db()
    announcements = conn.execute(
        "SELECT * FROM announcements WHERE status='PUBLISHED' ORDER BY important DESC, created_at DESC LIMIT 6"
    ).fetchall()
    challenges = conn.execute("SELECT * FROM challenges ORDER BY created_at DESC LIMIT 5").fetchall()
    peaces = conn.execute("SELECT * FROM peaces ORDER BY created_at DESC LIMIT 5").fetchall()
    members = conn.execute("SELECT * FROM users ORDER BY joined_at DESC LIMIT 8").fetchall()
    logs = conn.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT 10").fetchall()
    media = conn.execute("SELECT * FROM media ORDER BY featured DESC, created_at DESC LIMIT 6").fetchall()
    conn.close()
    return render_template(
        'index.html',
        stats=get_stats(),
        settings=get_settings(),
        announcements=announcements,
        challenges=challenges,
        peaces=peaces,
        members=members,
        logs=logs,
        media=media
    )


@app.route('/api/stats')
def api_stats():
    return jsonify(get_stats())


@app.route('/api/public')
def api_public():
    conn = get_db()
    data = {
        'stats': get_stats(),
        'settings': get_settings(),
        'announcements': [dict(r) for r in conn.execute(
            "SELECT * FROM announcements WHERE status='PUBLISHED' ORDER BY created_at DESC LIMIT 10"
        ).fetchall()],
        'challenges': [dict(r) for r in conn.execute(
            "SELECT * FROM challenges ORDER BY created_at DESC LIMIT 10"
        ).fetchall()],
        'peaces': [dict(r) for r in conn.execute(
            "SELECT * FROM peaces ORDER BY created_at DESC LIMIT 10"
        ).fetchall()],
        'logs': [dict(r) for r in conn.execute(
            "SELECT * FROM activity_log ORDER BY id DESC LIMIT 20"
        ).fetchall()],
        'media': [dict(r) for r in conn.execute(
            "SELECT * FROM media ORDER BY created_at DESC LIMIT 10"
        ).fetchall()],
    }
    conn.close()
    return jsonify(data)


# ═══════════════════════════════════════════════════════════════
# Member auth
# ═══════════════════════════════════════════════════════════════
@app.route('/register', methods=['POST'])
def register():
    verify_csrf()
    username = (request.form.get('username') or '').strip()
    password = (request.form.get('password') or '').strip()

    if len(username) < 3 or len(password) < 6:
        flash('نام کاربری حداقل ۳ و رمز حداقل ۶ کاراکتر باشد.', 'error')
        return redirect(url_for('index') + '#members')

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users(username, password_hash, role, joined_at) VALUES(?,?,?,?)",
            (username, generate_password_hash(password), 'MEMBER', now())
        )
        conn.commit()
        log_event('MEMBER_REGISTER', f'عضو جدید: {username}', username)
        flash('ثبت‌نام موفق. اکنون وارد شوید.', 'success')
    except Exception:
        flash('این نام کاربری قبلاً ثبت شده است.', 'error')
    finally:
        conn.close()
    return redirect(url_for('index') + '#members')


@app.route('/login', methods=['POST'])
def member_login():
    verify_csrf()
    username = (request.form.get('username') or '').strip()
    password = (request.form.get('password') or '').strip()

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()

    if user and check_password_hash(user['password_hash'], password):
        session['member_id'] = user['id']
        session['member_name'] = user['username']
        flash('ورود موفق.', 'success')
    else:
        flash('نام کاربری یا رمز اشتباه است.', 'error')
    return redirect(url_for('index'))


@app.route('/logout', methods=['POST'])
def member_logout():
    verify_csrf()
    session.pop('member_id', None)
    session.pop('member_name', None)
    return redirect(url_for('index'))


# ═══════════════════════════════════════════════════════════════
# President auth
# ═══════════════════════════════════════════════════════════════
@app.route('/president/login', methods=['GET', 'POST'])
def president_login():
    if request.method == 'GET':
        return render_template(
            'president.html', page='login',
            stats=get_stats(), settings=get_settings()
        )

    verify_csrf()
    ip = request.remote_addr or 'unknown'
    now_ts = datetime.now().timestamp()
    attempts = LOGIN_ATTEMPTS.get(ip, [])
    attempts = [t for t in attempts if now_ts - t < LOCK_SECONDS]

    if len(attempts) >= MAX_ATTEMPTS:
        flash('تعداد تلاش بیش از حد. لطفاً بعداً تلاش کنید.', 'error')
        return render_template(
            'president.html', page='login',
            stats=get_stats(), settings=get_settings()
        )

    username = (request.form.get('username') or '').strip()
    password = (request.form.get('password') or '').strip()

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE username=? AND role IN ('PRESIDENT','FOUNDER','ADMIN')",
        (username,)
    ).fetchone()
    conn.close()

    if user and check_password_hash(user['password_hash'], password):
        session.permanent = True
        session['president_logged_in'] = True
        session['president_name'] = user['username']
        session['president_role'] = user['role']
        LOGIN_ATTEMPTS.pop(ip, None)
        log_event('PRESIDENT_LOGIN', 'ورود به پنل ریاست', username)
        return redirect(url_for('president_dashboard'))

    attempts.append(now_ts)
    LOGIN_ATTEMPTS[ip] = attempts
    flash('اطلاعات ورود نامعتبر است.', 'error')
    return render_template(
        'president.html', page='login',
        stats=get_stats(), settings=get_settings()
    )


@app.route('/president/logout', methods=['POST'])
@president_required
def president_logout():
    verify_csrf()
    session.pop('president_logged_in', None)
    session.pop('president_name', None)
    return redirect(url_for('president_login'))


# ═══════════════════════════════════════════════════════════════
# President dashboard
# ═══════════════════════════════════════════════════════════════
@app.route('/president')
@president_required
def president_dashboard():
    conn = get_db()
    announcements = conn.execute("SELECT * FROM announcements ORDER BY created_at DESC").fetchall()
    challenges = conn.execute("SELECT * FROM challenges ORDER BY created_at DESC").fetchall()
    peaces = conn.execute("SELECT * FROM peaces ORDER BY created_at DESC").fetchall()
    members = conn.execute("SELECT * FROM users ORDER BY joined_at DESC").fetchall()
    logs = conn.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT 100").fetchall()
    media = conn.execute("SELECT * FROM media ORDER BY created_at DESC").fetchall()
    conn.close()
    return render_template(
        'president.html',
        page='dashboard',
        stats=get_stats(),
        settings=get_settings(),
        announcements=announcements,
        challenges=challenges,
        peaces=peaces,
        members=members,
        logs=logs,
        media=media
    )


# ═══════════════════════════════════════════════════════════════
# President actions — Statistics
# ═══════════════════════════════════════════════════════════════
@app.route('/president/stats/update', methods=['POST'])
@president_required
def update_stats():
    verify_csrf()
    key = request.form.get('key')
    if key not in ['wins', 'peaces', 'losses', 'members', 'challenges', 'announcements']:
        abort(400)
    try:
        val = int(request.form.get('value', '0'))
        assert val >= 0
    except Exception:
        flash('مقدار نامعتبر.', 'error')
        return redirect(url_for('president_dashboard'))

    conn = get_db()
    old = conn.execute("SELECT value FROM stats WHERE key=?", (key,)).fetchone()
    conn.execute("UPDATE stats SET value=?, updated_at=? WHERE key=?", (val, now(), key))
    conn.commit()
    conn.close()
    log_event(
        'STAT_CHANGE',
        f"{key}: {old['value'] if old else 0} → {val}",
        session.get('president_name', '')
    )
    flash('آمار به‌روزرسانی شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/status/update', methods=['POST'])
@president_required
def update_status():
    verify_csrf()
    status = request.form.get('union_status', 'ACTIVE')
    message = request.form.get('status_message', '')

    conn = get_db()
    conn.execute("UPDATE settings SET value=? WHERE key='union_status'", (status,))
    conn.execute("UPDATE settings SET value=? WHERE key='status_message'", (message,))
    conn.commit()
    conn.close()

    log_event('STATUS_CHANGE', f"وضعیت: {status}", session.get('president_name', ''))
    flash('وضعیت اتحادیه به‌روزرسانی شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/settings/update', methods=['POST'])
@president_required
def update_settings():
    verify_csrf()
    conn = get_db()
    for k in ['aparat_channel', 'president_name']:
        if k in request.form:
            conn.execute("UPDATE settings SET value=? WHERE key=?", (request.form[k], k))
    conn.commit()
    conn.close()

    log_event('SETTINGS_CHANGE', 'تنظیمات به‌روزرسانی شد', session.get('president_name', ''))
    flash('تنظیمات ذخیره شد.', 'success')
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President actions — Announcements
# ═══════════════════════════════════════════════════════════════
@app.route('/president/announcement/create', methods=['POST'])
@president_required
def create_announcement():
    verify_csrf()
    conn = get_db()
    conn.execute(
        "INSERT INTO announcements(title, body, category, status, important, created_at) VALUES(?,?,?,?,?,?)",
        (
            request.form['title'],
            request.form['body'],
            request.form.get('category', 'عمومی'),
            request.form.get('status', 'PUBLISHED'),
            1 if request.form.get('important') else 0,
            now()
        )
    )
    conn.commit()
    conn.close()

    log_event(
        'ANNOUNCEMENT_CREATE',
        f"اطلاعیه: {request.form['title']}",
        session.get('president_name', '')
    )
    flash('اطلاعیه منتشر شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/announcement/delete/<int:aid>', methods=['POST'])
@president_required
def delete_announcement(aid):
    verify_csrf()
    conn = get_db()
    conn.execute("DELETE FROM announcements WHERE id=?", (aid,))
    conn.commit()
    conn.close()

    log_event('ANNOUNCEMENT_DELETE', f"حذف اطلاعیه #{aid}", session.get('president_name', ''))
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President actions — Challenges
# ═══════════════════════════════════════════════════════════════
@app.route('/president/challenge/create', methods=['POST'])
@president_required
def create_challenge():
    verify_csrf()
    conn = get_db()
    conn.execute(
        """INSERT INTO challenges(title, subject, description, reason, start_date, end_date, status, created_at)
           VALUES(?,?,?,?,?,?,?,?)""",
        (
            request.form['title'],
            request.form.get('subject', ''),
            request.form.get('description', ''),
            request.form.get('reason', ''),
            request.form.get('start_date', ''),
            request.form.get('end_date', ''),
            request.form.get('status', 'ACTIVE'),
            now()
        )
    )
    conn.commit()
    conn.close()

    log_event('CHALLENGE_CREATE', f"چالش: {request.form['title']}", session.get('president_name', ''))
    flash('چالش رسانه‌ای ثبت شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/challenge/status/<int:cid>', methods=['POST'])
@president_required
def update_challenge_status(cid):
    verify_csrf()
    status = request.form.get('status', 'COMPLETED')
    conn = get_db()
    conn.execute("UPDATE challenges SET status=? WHERE id=?", (status, cid))
    conn.commit()
    conn.close()

    log_event('CHALLENGE_UPDATE', f"چالش #{cid} → {status}", session.get('president_name', ''))
    return redirect(url_for('president_dashboard'))


@app.route('/president/challenge/delete/<int:cid>', methods=['POST'])
@president_required
def delete_challenge(cid):
    verify_csrf()
    conn = get_db()
    conn.execute("DELETE FROM challenges WHERE id=?", (cid,))
    conn.commit()
    conn.close()

    log_event('CHALLENGE_DELETE', f"حذف چالش #{cid}", session.get('president_name', ''))
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President actions — Peace Protocol
# ═══════════════════════════════════════════════════════════════
@app.route('/president/peace/create', methods=['POST'])
@president_required
def create_peace():
    verify_csrf()
    conn = get_db()
    conn.execute(
        """INSERT INTO peaces(title, parties, description, start_date, end_date, status, created_at)
           VALUES(?,?,?,?,?,?,?)""",
        (
            request.form['title'],
            request.form.get('parties', ''),
            request.form.get('description', ''),
            request.form.get('start_date', ''),
            request.form.get('end_date', ''),
            request.form.get('status', 'ACTIVE'),
            now()
        )
    )
    conn.commit()
    conn.close()

    log_event('PEACE_CREATE', f"صلح: {request.form['title']}", session.get('president_name', ''))
    flash('توافق صلح ثبت شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/peace/delete/<int:pid>', methods=['POST'])
@president_required
def delete_peace(pid):
    verify_csrf()
    conn = get_db()
    conn.execute("DELETE FROM peaces WHERE id=?", (pid,))
    conn.commit()
    conn.close()

    log_event('PEACE_DELETE', f"حذف صلح #{pid}", session.get('president_name', ''))
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President actions — Media
# ═══════════════════════════════════════════════════════════════
@app.route('/president/media/create', methods=['POST'])
@president_required
def create_media():
    verify_csrf()
    conn = get_db()
    conn.execute(
        """INSERT INTO media(title, description, apriat_url, thumbnail, category, featured, created_at)
           VALUES(?,?,?,?,?,?,?)""",
        (
            request.form['title'],
            request.form.get('description', ''),
            request.form.get('apriat_url', ''),
            request.form.get('thumbnail', ''),
            request.form.get('category', 'عمومی'),
            1 if request.form.get('featured') else 0,
            now()
        )
    )
    conn.commit()
    conn.close()

    log_event('MEDIA_CREATE', f"ویدئو: {request.form['title']}", session.get('president_name', ''))
    flash('ویدئو ثبت شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/media/delete/<int:mid>', methods=['POST'])
@president_required
def delete_media(mid):
    verify_csrf()
    conn = get_db()
    conn.execute("DELETE FROM media WHERE id=?", (mid,))
    conn.commit()
    conn.close()

    log_event('MEDIA_DELETE', f"حذف ویدئو #{mid}", session.get('president_name', ''))
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President actions — Member role
# ═══════════════════════════════════════════════════════════════
@app.route('/president/member/role/<int:uid>', methods=['POST'])
@president_required
def update_member_role(uid):
    verify_csrf()
    role = request.form.get('role', 'MEMBER')
    if role not in ['FOUNDER', 'PRESIDENT', 'ADMIN', 'MEDIA_MANAGER', 'MEMBER']:
        abort(400)

    conn = get_db()
    conn.execute("UPDATE users SET role=? WHERE id=?", (role, uid))
    conn.commit()
    conn.close()

    log_event('ROLE_CHANGE', f"کاربر #{uid} → {role}", session.get('president_name', ''))
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# Setup President (one-time, token-protected)
# ═══════════════════════════════════════════════════════════════
@app.route('/setup-president-<token>', methods=['GET', 'POST'])
def setup_president(token):
    if token != os.environ.get('SETUP_TOKEN', 'change-me-now'):
        abort(404)

    conn = get_db()
    exists = conn.execute("SELECT id FROM users WHERE role='PRESIDENT' LIMIT 1").fetchone()
    conn.close()

    if exists:
        return (
            "<div style='font-family:sans-serif;max-width:500px;margin:80px auto;padding:30px;"
            "background:#0B1020;color:#E8EEFF;border-radius:12px;text-align:center'>"
            "<h2>✓ رئیس قبلاً ساخته شده است</h2>"
            "<p>این صفحه را از app.py حذف کنید.</p>"
            "<a href='/' style='color:#00A8FF'>بازگشت به سایت</a></div>"
        ), 403

    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = (request.form.get('password') or '').strip()
        if len(username) < 3 or len(password) < 8:
            return "نام کاربری حداقل ۳ و رمز حداقل ۸ کاراکتر.", 400

        conn = get_db()
        conn.execute(
            "INSERT INTO users(username, password_hash, role, joined_at) VALUES(?,?,?,?)",
            (username, generate_password_hash(password), 'PRESIDENT', now())
        )
        conn.commit()
        conn.close()

        log_event('PRESIDENT_CREATED', f'رئیس {username} ساخته شد', 'system')
        return (
            "<div style='font-family:sans-serif;max-width:500px;margin:80px auto;padding:30px;"
            "background:#0B1020;color:#E8EEFF;border-radius:12px;text-align:center'>"
            f"<h2>✓ رئیس {username} ساخته شد</h2>"
            "<p style='color:#FF365D'>⚠️ این route را از app.py حذف کنید و دوباره deploy بزنید.</p>"
            "<a href='/president/login' style='display:inline-block;margin-top:16px;padding:10px 20px;"
            "background:#8B5CF6;color:#fff;border-radius:6px;text-decoration:none'>ورود به پنل ریاست</a></div>"
        )

    return '''
    <!DOCTYPE html><html dir="rtl" lang="fa"><head><meta charset="utf-8">
    <title>Setup President</title></head>
    <body style="font-family:Vazirmatn,Tahoma,sans-serif;background:#070910;color:#E8EEFF;
                 min-height:100vh;display:grid;place-items:center;margin:0">
      <form method="post" style="width:100%;max-width:400px;padding:40px;background:#0B1020;
            border:1px solid #8B5CF6;border-radius:16px;box-shadow:0 20px 60px rgba(0,0,0,.5)">
        <h2 style="margin-top:0;color:#8B5CF6">⚡ ساخت حساب رئیس</h2>
        <p style="color:#b9c4e0;font-size:13px">این صفحه یک‌بارمصرف است. بعد از ساخت، حذفش کنید.</p>
        <label style="font-size:12px;color:#00A8FF">نام کاربری</label>
        <input name="username" required minlength="3"
               style="width:100%;padding:10px;margin:6px 0 14px;background:#000;color:#fff;
                      border:1px solid #8B5CF6;border-radius:6px;box-sizing:border-box">
        <label style="font-size:12px;color:#00A8FF">رمز عبور (حداقل ۸ کاراکتر)</label>
        <input name="password" type="password" required minlength="8"
               style="width:100%;padding:10px;margin:6px 0 18px;background:#000;color:#fff;
                      border:1px solid #8B5CF6;border-radius:6px;box-sizing:border-box">
        <button style="width:100%;padding:12px;background:linear-gradient(120deg,#8B5CF6,#00A8FF);
                       color:#fff;border:none;border-radius:8px;font-size:15px;cursor:pointer">
          ساخت رئیس
        </button>
      </form>
    </body></html>
    '''


# ═══════════════════════════════════════════════════════════════
# CLI commands
# ═══════════════════════════════════════════════════════════════
@app.cli.command('init-db')
def init_db_cmd():
    init_db()
    print("✓ Database initialized.")


@app.cli.command('create-president')
def create_president():
    import getpass
    init_db()
    username = input("President username: ").strip()
    password = getpass.getpass("Password: ")
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users(username, password_hash, role, joined_at) VALUES(?,?,?,?)",
            (username, generate_password_hash(password), 'PRESIDENT', now())
        )
        conn.commit()
        print(f"✓ President '{username}' created.")
    except Exception as e:
        print("✗ Error:", e)
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# Entrypoint (local dev only — Gunicorn uses `app:app`)
# ═══════════════════════════════════════════════════════════════
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
