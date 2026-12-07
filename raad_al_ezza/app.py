import os
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

import data as db

# ═══════════════════════════════════════════════════════════════
app = Flask(__name__)
_sk = os.environ.get('SECRET_KEY') or os.urandom(32)
app.secret_key = _sk
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)

# ═══ مهم برای Gunicorn ═══
db.init_data()

LOGIN_ATTEMPTS = {}
MAX_ATTEMPTS = 5
LOCK_SECONDS = 300


def now():
    return datetime.now().isoformat(timespec='seconds')


# ═══════════════════════════════════════════════════════════════
# CSRF & decorators
# ═══════════════════════════════════════════════════════════════
def csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = os.urandom(24).hex()
    return session['csrf_token']


def verify_csrf():
    token = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
    if not token or token != session.get('csrf_token'):
        abort(400, "CSRF token invalid")


def president_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get('president_logged_in'):
            return redirect(url_for('president_login'))
        return f(*a, **kw)
    return wrapper


app.jinja_env.globals['csrf_token'] = csrf_token


# ═══════════════════════════════════════════════════════════════
# Public routes
# ═══════════════════════════════════════════════════════════════
@app.route('/')
def index():
    d = db.load()
    return render_template(
        'index.html',
        stats=d['stats'],
        settings=d['settings'],
        announcements=[a for a in d['announcements'] if a.get('status') == 'PUBLISHED'][:6],
        challenges=d['challenges'][:5],
        attacks=d.get('attacks', [])[:5],
        peaces=d['peaces'][:5],
        members=d['users'][:8],
        logs=d['activity_log'][:10],
        media=d['media'][:6],
    )


@app.route('/api/stats')
def api_stats():
    return jsonify(db.load()['stats'])


@app.route('/api/public')
def api_public():
    d = db.load()
    return jsonify({
        'stats': d['stats'],
        'settings': d['settings'],
        'announcements': [a for a in d['announcements'] if a.get('status') == 'PUBLISHED'][:10],
        'challenges': d['challenges'][:10],
        'attacks': d.get('attacks', [])[:10],
        'peaces': d['peaces'][:10],
        'logs': d['activity_log'][:20],
        'media': d['media'][:10],
    })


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

    d = db.load()
    if db.find_user(d, username):
        flash('این نام کاربری قبلاً ثبت شده است.', 'error')
        return redirect(url_for('index') + '#members')

    uid = db.next_id(d, 'user_id')
    d['users'].append({
        "id": uid,
        "username": username,
        "password_hash": generate_password_hash(password),
        "role": "MEMBER",
        "bio": "",
        "avatar": "",
        "joined_at": now()
    })
    db.log(d, 'MEMBER_REGISTER', f'عضو جدید: {username}', username)
    db.save(d)
    flash('ثبت‌نام موفق. اکنون وارد شوید.', 'success')
    return redirect(url_for('index') + '#members')


@app.route('/login', methods=['POST'])
def member_login():
    verify_csrf()
    username = (request.form.get('username') or '').strip()
    password = (request.form.get('password') or '').strip()

    d = db.load()
    user = db.find_user(d, username)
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
    d = db.load()
    if request.method == 'GET':
        return render_template('president.html', page='login', stats=d['stats'], settings=d['settings'])

    verify_csrf()
    ip = request.remote_addr or 'unknown'
    now_ts = datetime.now().timestamp()
    attempts = [t for t in LOGIN_ATTEMPTS.get(ip, []) if now_ts - t < LOCK_SECONDS]

    if len(attempts) >= MAX_ATTEMPTS:
        flash('تلاش بیش از حد. بعداً امتحان کنید.', 'error')
        return render_template('president.html', page='login', stats=d['stats'], settings=d['settings'])

    username = (request.form.get('username') or '').strip()
    password = (request.form.get('password') or '').strip()
    user = db.find_user(d, username)

    if user and user['role'] in ('PRESIDENT', 'FOUNDER', 'ADMIN') \
            and check_password_hash(user['password_hash'], password):
        session.permanent = True
        session['president_logged_in'] = True
        session['president_name'] = user['username']
        session['president_role'] = user['role']
        LOGIN_ATTEMPTS.pop(ip, None)
        db.log(d, 'PRESIDENT_LOGIN', 'ورود به پنل ریاست', username)
        db.save(d)
        return redirect(url_for('president_dashboard'))

    attempts.append(now_ts)
    LOGIN_ATTEMPTS[ip] = attempts
    flash('اطلاعات نامعتبر.', 'error')
    return render_template('president.html', page='login', stats=d['stats'], settings=d['settings'])


@app.route('/president/logout', methods=['POST'])
@president_required
def president_logout():
    verify_csrf()
    session.clear()
    return redirect(url_for('president_login'))


# ═══════════════════════════════════════════════════════════════
# President dashboard
# ═══════════════════════════════════════════════════════════════
@app.route('/president')
@president_required
def president_dashboard():
    d = db.load()
    return render_template(
        'president.html', page='dashboard',
        stats=d['stats'], settings=d['settings'],
        announcements=d['announcements'], challenges=d['challenges'],
        attacks=d.get('attacks', []),
        peaces=d['peaces'], members=d['users'],
        logs=d['activity_log'][:100], media=d['media'],
        json_raw=json_dump_for_display(d) if request.args.get('show') == 'json' else None
    )


def json_dump_for_display(d):
    import json
    clone = {
        k: v for k, v in d.items()
        if k not in ('users',)  # کاربران به‌صورت خلاصه نمایش داده می‌شوند
    }
    clone['users'] = [
        {**u, "password_hash": "***hidden***"} for u in d['users']
    ]
    return json.dumps(clone, ensure_ascii=False, indent=2)


# ═══════════════════════════════════════════════════════════════
# President — Statistics
# ═══════════════════════════════════════════════════════════════
@app.route('/president/stats/update', methods=['POST'])
@president_required
def update_stats():
    verify_csrf()
    key = request.form.get('key')
    if key not in ['wins', 'peaces', 'losses', 'members', 'challenges', 'announcements']:
        abort(400)
    try:
        val = max(0, int(request.form.get('value', '0')))
    except ValueError:
        flash('مقدار نامعتبر.', 'error')
        return redirect(url_for('president_dashboard'))

    d = db.load()
    old = d['stats'][key]['value']
    d['stats'][key] = {"value": val, "updated_at": now()}
    db.log(d, 'STAT_CHANGE', f"{key}: {old} → {val}", session.get('president_name', ''))
    db.save(d)
    flash('آمار به‌روزرسانی شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/status/update', methods=['POST'])
@president_required
def update_status():
    verify_csrf()
    d = db.load()
    d['settings']['union_status'] = request.form.get('union_status', 'ACTIVE')
    d['settings']['status_message'] = request.form.get('status_message', '')
    db.log(d, 'STATUS_CHANGE', f"وضعیت: {d['settings']['union_status']}", session.get('president_name', ''))
    db.save(d)
    flash('وضعیت به‌روزرسانی شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/settings/update', methods=['POST'])
@president_required
def update_settings():
    verify_csrf()
    d = db.load()
    for k in ['aparat_channel', 'president_name']:
        if k in request.form:
            d['settings'][k] = request.form[k]
    db.log(d, 'SETTINGS_CHANGE', 'تنظیمات به‌روزرسانی شد', session.get('president_name', ''))
    db.save(d)
    flash('تنظیمات ذخیره شد.', 'success')
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President — Announcements
# ═══════════════════════════════════════════════════════════════
@app.route('/president/announcement/create', methods=['POST'])
@president_required
def create_announcement():
    verify_csrf()
    d = db.load()
    aid = db.next_id(d, 'announcement_id')
    d['announcements'].insert(0, {
        "id": aid,
        "title": request.form['title'],
        "body": request.form['body'],
        "category": request.form.get('category', 'عمومی'),
        "status": request.form.get('status', 'PUBLISHED'),
        "important": 1 if request.form.get('important') else 0,
        "created_at": now()
    })
    db.log(d, 'ANNOUNCEMENT_CREATE', f"اطلاعیه: {request.form['title']}", session.get('president_name', ''))
    db.save(d)
    flash('اطلاعیه منتشر شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/announcement/delete/<int:aid>', methods=['POST'])
@president_required
def delete_announcement(aid):
    verify_csrf()
    d = db.load()
    d['announcements'] = [a for a in d['announcements'] if a['id'] != aid]
    db.log(d, 'ANNOUNCEMENT_DELETE', f"حذف اطلاعیه #{aid}", session.get('president_name', ''))
    db.save(d)
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President — Challenges
# ═══════════════════════════════════════════════════════════════
@app.route('/president/challenge/create', methods=['POST'])
@president_required
def create_challenge():
    verify_csrf()
    d = db.load()
    cid = db.next_id(d, 'challenge_id')
    d['challenges'].insert(0, {
        "id": cid,
        "title": request.form['title'],
        "subject": request.form.get('subject', ''),
        "description": request.form.get('description', ''),
        "reason": request.form.get('reason', ''),
        "start_date": request.form.get('start_date', ''),
        "end_date": request.form.get('end_date', ''),
        "status": request.form.get('status', 'ACTIVE'),
        "created_at": now()
    })
    db.log(d, 'CHALLENGE_CREATE', f"چالش: {request.form['title']}", session.get('president_name', ''))
    db.save(d)
    flash('چالش ثبت شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/challenge/status/<int:cid>', methods=['POST'])
@president_required
def update_challenge_status(cid):
    verify_csrf()
    d = db.load()
    for c in d['challenges']:
        if c['id'] == cid:
            c['status'] = request.form.get('status', 'COMPLETED')
            break
    db.log(d, 'CHALLENGE_UPDATE', f"چالش #{cid} → {request.form.get('status')}", session.get('president_name', ''))
    db.save(d)
    return redirect(url_for('president_dashboard'))


@app.route('/president/challenge/delete/<int:cid>', methods=['POST'])
@president_required
def delete_challenge(cid):
    verify_csrf()
    d = db.load()
    d['challenges'] = [c for c in d['challenges'] if c['id'] != cid]
    db.log(d, 'CHALLENGE_DELETE', f"حذف چالش #{cid}", session.get('president_name', ''))
    db.save(d)
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President — Attacks (حمله / چالش رسانه‌ای تهاجمی)
# ═══════════════════════════════════════════════════════════════
@app.route('/president/attack/create', methods=['POST'])
@president_required
def create_attack():
    verify_csrf()
    d = db.load()
    aid = db.next_id(d, 'attack_id')
    d['attacks'].insert(0, {
        "id": aid,
        "target": request.form.get('target', ''),
        "title": request.form['title'],
        "description": request.form.get('description', ''),
        "severity": request.form.get('severity', 'MEDIUM'),
        "status": request.form.get('status', 'ACTIVE'),
        "started_at": now(),
        "ended_at": ""
    })
    db.log(d, 'ATTACK_CREATE', f"حمله: {request.form['title']} → {request.form.get('target','')}", session.get('president_name', ''))
    db.save(d)
    flash('حمله ثبت شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/attack/status/<int:aid>', methods=['POST'])
@president_required
def update_attack_status(aid):
    verify_csrf()
    d = db.load()
    for a in d['attacks']:
        if a['id'] == aid:
            a['status'] = request.form.get('status', 'COMPLETED')
            a['ended_at'] = now()
            break
    db.log(d, 'ATTACK_UPDATE', f"حمله #{aid} → {request.form.get('status')}", session.get('president_name', ''))
    db.save(d)
    return redirect(url_for('president_dashboard'))


@app.route('/president/attack/delete/<int:aid>', methods=['POST'])
@president_required
def delete_attack(aid):
    verify_csrf()
    d = db.load()
    d['attacks'] = [a for a in d['attacks'] if a['id'] != aid]
    db.log(d, 'ATTACK_DELETE', f"حذف حمله #{aid}", session.get('president_name', ''))
    db.save(d)
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President — Peace Protocol
# ═══════════════════════════════════════════════════════════════
@app.route('/president/peace/create', methods=['POST'])
@president_required
def create_peace():
    verify_csrf()
    d = db.load()
    pid = db.next_id(d, 'peace_id')
    d['peaces'].insert(0, {
        "id": pid,
        "title": request.form['title'],
        "parties": request.form.get('parties', ''),
        "description": request.form.get('description', ''),
        "start_date": request.form.get('start_date', ''),
        "end_date": request.form.get('end_date', ''),
        "status": request.form.get('status', 'ACTIVE'),
        "created_at": now()
    })
    db.log(d, 'PEACE_CREATE', f"صلح: {request.form['title']}", session.get('president_name', ''))
    db.save(d)
    flash('صلح ثبت شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/peace/delete/<int:pid>', methods=['POST'])
@president_required
def delete_peace(pid):
    verify_csrf()
    d = db.load()
    d['peaces'] = [p for p in d['peaces'] if p['id'] != pid]
    db.log(d, 'PEACE_DELETE', f"حذف صلح #{pid}", session.get('president_name', ''))
    db.save(d)
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President — Media
# ═══════════════════════════════════════════════════════════════
@app.route('/president/media/create', methods=['POST'])
@president_required
def create_media():
    verify_csrf()
    d = db.load()
    mid = db.next_id(d, 'media_id')
    d['media'].insert(0, {
        "id": mid,
        "title": request.form['title'],
        "description": request.form.get('description', ''),
        "apriat_url": request.form.get('apriat_url', ''),
        "thumbnail": request.form.get('thumbnail', ''),
        "category": request.form.get('category', 'عمومی'),
        "featured": 1 if request.form.get('featured') else 0,
        "created_at": now()
    })
    db.log(d, 'MEDIA_CREATE', f"ویدئو: {request.form['title']}", session.get('president_name', ''))
    db.save(d)
    flash('ویدئو ثبت شد.', 'success')
    return redirect(url_for('president_dashboard'))


@app.route('/president/media/delete/<int:mid>', methods=['POST'])
@president_required
def delete_media(mid):
    verify_csrf()
    d = db.load()
    d['media'] = [m for m in d['media'] if m['id'] != mid]
    db.log(d, 'MEDIA_DELETE', f"حذف ویدئو #{mid}", session.get('president_name', ''))
    db.save(d)
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# President — Member role
# ═══════════════════════════════════════════════════════════════
@app.route('/president/member/role/<int:uid>', methods=['POST'])
@president_required
def update_member_role(uid):
    verify_csrf()
    role = request.form.get('role', 'MEMBER')
    if role not in ['FOUNDER', 'PRESIDENT', 'ADMIN', 'MEDIA_MANAGER', 'MEMBER']:
        abort(400)
    d = db.load()
    for u in d['users']:
        if u['id'] == uid:
            u['role'] = role
            break
    db.log(d, 'ROLE_CHANGE', f"کاربر #{uid} → {role}", session.get('president_name', ''))
    db.save(d)
    return redirect(url_for('president_dashboard'))


# ═══════════════════════════════════════════════════════════════
# Setup President (یک‌بارمصرف)
# ═══════════════════════════════════════════════════════════════
@app.route('/setup-president-<token>', methods=['GET', 'POST'])
def setup_president(token):
    if token != os.environ.get('SETUP_TOKEN', 'change-me-now'):
        abort(404)

    d = db.load()
    if any(u['role'] == 'PRESIDENT' for u in d['users']):
        return "<h2 style='color:#FF365D;font-family:sans-serif'>رئیس قبلاً ساخته شده</h2>", 403

    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = (request.form.get('password') or '').strip()
        if len(username) < 3 or len(password) < 8:
            return "نام کاربری ≥۳ و رمز ≥۸ کاراکتر.", 400

        uid = db.next_id(d, 'user_id')
        d['users'].append({
            "id": uid,
            "username": username,
            "password_hash": generate_password_hash(password),
            "role": "PRESIDENT",
            "bio": "",
            "avatar": "",
            "joined_at": now()
        })
        db.log(d, 'PRESIDENT_CREATED', f'رئیس {username} ساخته شد', 'system')
        db.save(d)
        return f"<h2 style='color:#00E6A0;font-family:sans-serif'>✓ رئیس {username} ساخته شد. این route را حذف کنید.</h2><a href='/president/login'>ورود</a>"

    return '''<!DOCTYPE html><html dir="rtl"><head><meta charset="utf-8"><title>Setup</title></head>
    <body style="font-family:sans-serif;background:#070910;color:#E8EEFF;display:grid;place-items:center;min-height:100vh;margin:0">
    <form method="post" style="padding:40px;background:#0B1020;border:1px solid #8B5CF6;border-radius:16px;max-width:400px;width:100%">
    <h2 style="color:#8B5CF6">⚡ ساخت رئیس</h2>
    <input name="username" placeholder="نام کاربری" required minlength="3" style="width:100%;padding:10px;margin:6px 0;background:#000;color:#fff;border:1px solid #8B5CF6;border-radius:6px;box-sizing:border-box">
    <input name="password" type="password" placeholder="رمز (≥۸)" required minlength="8" style="width:100%;padding:10px;margin:6px 0 16px;background:#000;color:#fff;border:1px solid #8B5CF6;border-radius:6px;box-sizing:border-box">
    <button style="width:100%;padding:12px;background:linear-gradient(120deg,#8B5CF6,#00A8FF);color:#fff;border:none;border-radius:8px;font-size:15px;cursor:pointer">ساخت</button>
    </form></body></html>'''


# ═══════════════════════════════════════════════════════════════
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
