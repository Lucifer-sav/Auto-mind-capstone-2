"""SQLite persistence for garage, service history and maintenance reminders."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from app.config import DATABASE_PATH

Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)

@contextmanager
def connect():
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        yield db
        db.commit()
    finally:
        db.close()

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS vehicles (
          id INTEGER PRIMARY KEY AUTOINCREMENT, nickname TEXT NOT NULL,
          make TEXT NOT NULL, model TEXT NOT NULL, year INTEGER NOT NULL,
          fuel TEXT DEFAULT '', transmission TEXT DEFAULT '', mileage INTEGER DEFAULT 0,
          market TEXT DEFAULT 'India', registration TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS service_records (
          id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id INTEGER NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
          service_date TEXT NOT NULL, odometer INTEGER NOT NULL, category TEXT NOT NULL,
          description TEXT NOT NULL, cost REAL DEFAULT 0, workshop TEXT DEFAULT '', next_due_date TEXT DEFAULT '', next_due_km INTEGER DEFAULT 0,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS reminders (
          id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id INTEGER NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
          title TEXT NOT NULL, due_date TEXT DEFAULT '', due_km INTEGER DEFAULT 0, notes TEXT DEFAULT '',
          completed INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS chat_history (
          id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id INTEGER, question TEXT NOT NULL,
          answer TEXT NOT NULL, sources TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_service_vehicle ON service_records(vehicle_id);
        CREATE INDEX IF NOT EXISTS idx_reminder_vehicle ON reminders(vehicle_id);
        """)

def rowdict(row):
    return dict(row) if row else None
