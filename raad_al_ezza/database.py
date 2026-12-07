import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'raad.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );
    CREATE TABLE IF NOT EXISTS stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT UNIQUE NOT NULL,
        value INTEGER DEFAULT 0,
        updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'MEMBER',
        bio TEXT,
        avatar TEXT,
        joined_at TEXT
    );
    CREATE TABLE IF NOT EXISTS announcements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        category TEXT,
        status TEXT DEFAULT 'PUBLISHED',
        important INTEGER DEFAULT 0,
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS challenges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        subject TEXT,
        description TEXT,
        reason TEXT,
        start_date TEXT,
        end_date TEXT,
        status TEXT DEFAULT 'ACTIVE',
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS peaces (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        parties TEXT,
        description TEXT,
        start_date TEXT,
        end_date TEXT,
        status TEXT DEFAULT 'ACTIVE',
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS media (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        apriat_url TEXT,
        thumbnail TEXT,
        category TEXT,
        featured INTEGER DEFAULT 0,
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS activity_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type TEXT NOT NULL,
        description TEXT,
        actor TEXT,
        created_at TEXT
    );
    """)
    # Default stats
    for k in ['wins','peaces','losses','members','challenges','announcements']:
        cur.execute("INSERT OR IGNORE INTO stats(key,value,updated_at) VALUES(?,0,?)",
                    (k, datetime.now().isoformat()))
    # Default settings
    defaults = {
        'union_status': 'ACTIVE',
        'status_message': 'اتحادیه در وضعیت آماده‌باش کامل قرار دارد.',
        'aparat_channel': '',
        'president_name': 'رئیس اتحادیه'
    }
    for k,v in defaults.items():
        cur.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)",(k,v))
    conn.commit()
    conn.close()

if __name__ == '__main__':
    init_db()
    print("Database initialized.")