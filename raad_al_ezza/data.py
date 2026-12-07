"""مدیریت تمام داده‌ها در یک فایل JSON — RAAD AL-EZZA"""
import json
import os
import threading
from datetime import datetime

DATA_DIR = os.environ.get('DATA_DIR') or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'data'
)
DATA_FILE = os.path.join(DATA_DIR, 'raad_data.json')

_lock = threading.Lock()


def _now():
    return datetime.now().isoformat(timespec='seconds')


def _default_structure():
    return {
        "meta": {
            "created_at": _now(),
            "version": 1,
            "brand": "RAAD AL-EZZA",
            "powered_by": "SHANZI"
        },
        "settings": {
            "union_status": "ACTIVE",
            "status_message": "اتحادیه در وضعیت آماده‌باش کامل قرار دارد.",
            "aparat_channel": "",
            "president_name": "رئیس اتحادیه"
        },
        "stats": {
            "wins":         {"value": 0, "updated_at": _now()},
            "peaces":       {"value": 0, "updated_at": _now()},
            "losses":       {"value": 0, "updated_at": _now()},
            "members":      {"value": 0, "updated_at": _now()},
            "challenges":   {"value": 0, "updated_at": _now()},
            "announcements": {"value": 0, "updated_at": _now()}
        },
        "users": [],
        "announcements": [],
        "challenges": [],
        "attacks": [],
        "peaces": [],
        "media": [],
        "activity_log": [],
        "counters": {
            "user_id": 0,
            "announcement_id": 0,
            "challenge_id": 0,
            "attack_id": 0,
            "peace_id": 0,
            "media_id": 0,
            "log_id": 0
        }
    }


def init_data():
    """ساخت فایل JSON اگر وجود ندارد."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except (PermissionError, OSError) as e:
        print(f"[WARN] Cannot create data dir: {e}")
    if not os.path.exists(DATA_FILE):
        save(_default_structure())
        print(f"[OK] Created data file at {DATA_FILE}")
    else:
        print(f"[OK] Using existing data file at {DATA_FILE}")


def load():
    with _lock:
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"[WARN] Reload default structure: {e}")
            data = _default_structure()
            with open(DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return data


def save(data):
    with _lock:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = DATA_FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, DATA_FILE)


def next_id(data, key):
    data['counters'][key] = data['counters'].get(key, 0) + 1
    return data['counters'][key]


def log(data, event_type, description, actor='system'):
    entry = {
        "id": next_id(data, 'log_id'),
        "event_type": event_type,
        "description": description,
        "actor": actor,
        "created_at": _now()
    }
    data['activity_log'].insert(0, entry)
    # فقط ۲۰۰ رویداد آخر را نگه دار
    data['activity_log'] = data['activity_log'][:200]
    return entry


def find_user(data, username):
    for u in data['users']:
        if u['username'] == username:
            return u
    return None


def find_user_by_id(data, uid):
    for u in data['users']:
        if u['id'] == uid:
            return u
    return None
