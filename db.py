import sqlite3
from contextlib import contextmanager
from .config import DB_PATH


@contextmanager
def connect():
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA busy_timeout=30000")
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db():
    with connect() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript('''
        CREATE TABLE IF NOT EXISTS users (
          id TEXT PRIMARY KEY, full_name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE,
          email TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS incidents (
          id TEXT PRIMARY KEY, incident_type TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
          latitude REAL, longitude REAL, created_at TEXT NOT NULL, description TEXT DEFAULT '',
          reporter_chat_id TEXT, reporter_user_id TEXT, clear_by TEXT,
          timer_started_at TEXT, timer_status TEXT DEFAULT 'not_started'
        );
        CREATE TABLE IF NOT EXISTS evidence (
          id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT NOT NULL,
          kind TEXT NOT NULL, filename TEXT NOT NULL, stored_path TEXT NOT NULL,
          note TEXT DEFAULT '', created_at TEXT NOT NULL, sha256 TEXT,
          FOREIGN KEY(incident_id) REFERENCES incidents(id)
        );
        CREATE TABLE IF NOT EXISTS participants (
          id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT NOT NULL,
          display_name TEXT NOT NULL, plate_number TEXT DEFAULT '',
          status TEXT NOT NULL DEFAULT 'participating', created_at TEXT NOT NULL,
          chat_id TEXT, latitude REAL, longitude REAL,
          FOREIGN KEY(incident_id) REFERENCES incidents(id)
        );
        CREATE TABLE IF NOT EXISTS warnings (
          id TEXT PRIMARY KEY, title TEXT NOT NULL, message TEXT NOT NULL,
          latitude REAL NOT NULL, longitude REAL NOT NULL,
          radius_km REAL NOT NULL DEFAULT 5, active INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL, expires_at TEXT
        );
        ''')
        migrations = {
            "evidence": {"sha256": "TEXT"},
            "incidents": {"clear_by": "TEXT", "timer_started_at": "TEXT", "timer_status": "TEXT DEFAULT 'not_started'",
                          "reporter_chat_id": "TEXT", "reporter_user_id": "TEXT"},
            "participants": {"chat_id": "TEXT", "latitude": "REAL", "longitude": "REAL"}
        }
        for table, columns in migrations.items():
            existing = {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}
            for name, definition in columns.items():
                if name not in existing:
                    con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
        con.execute("CREATE INDEX IF NOT EXISTS idx_incidents_owner ON incidents(reporter_user_id, created_at)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_incidents_active ON incidents(status, created_at)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_incidents_recent ON incidents(created_at)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_evidence_incident ON evidence(incident_id, kind)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_warnings_active ON warnings(active, created_at)")
