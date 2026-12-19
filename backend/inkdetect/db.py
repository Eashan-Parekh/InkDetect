"""SQLite storage. One file, write-ahead logging, secure delete."""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from .config import DEFAULT_RETENTION_DAYS, data_dir

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS assignments (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, student TEXT NOT NULL DEFAULT '', prompt TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL,
  originals_due_at REAL, originals_deleted_at REAL,
  transcript_version INTEGER NOT NULL DEFAULT 1, confirmed_version INTEGER, confirmed_at REAL
);
CREATE TABLE IF NOT EXISTS files (
  id TEXT PRIMARY KEY, assignment_id TEXT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  position INTEGER NOT NULL, stored_name TEXT NOT NULL, display_name TEXT NOT NULL, kind TEXT NOT NULL, bytes INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pages (
  id TEXT PRIMARY KEY, assignment_id TEXT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  position INTEGER NOT NULL, file_id TEXT, file_page INTEGER NOT NULL DEFAULT 0, method TEXT NOT NULL DEFAULT 'pending',
  image_name TEXT, width INTEGER, height INTEGER, text TEXT NOT NULL DEFAULT '', read_text TEXT NOT NULL DEFAULT '',
  reading TEXT, error TEXT, checked TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, assignment_id TEXT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE, kind TEXT NOT NULL,
  status TEXT NOT NULL, stage TEXT NOT NULL DEFAULT '', progress REAL NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
  cancel INTEGER NOT NULL DEFAULT 0, error TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
  id TEXT PRIMARY KEY, assignment_id TEXT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  transcript_version INTEGER NOT NULL, created_at REAL NOT NULL, versions TEXT NOT NULL,
  transcription TEXT NOT NULL, ai_state TEXT NOT NULL, ai TEXT NOT NULL, similarity TEXT NOT NULL, writing TEXT NOT NULL, text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sources (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL, words INTEGER NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS vectors (owner_id TEXT PRIMARY KEY, text_hash TEXT NOT NULL, spans TEXT NOT NULL, data BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS pages_by_assignment ON pages(assignment_id, position);
CREATE INDEX IF NOT EXISTS jobs_by_status ON jobs(status, created_at);
CREATE INDEX IF NOT EXISTS reports_by_assignment ON reports(assignment_id, created_at);
"""


def new_id() -> str:
    return uuid.uuid4().hex


def files_dir() -> Path:
    return data_dir() / "originals"


def connect() -> sqlite3.Connection:
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    files_dir().mkdir(exist_ok=True, mode=0o700)
    db = sqlite3.connect(folder / "inkdetect.db", timeout=20, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA journal_mode = WAL")
    db.execute("PRAGMA secure_delete = ON")
    db.execute("PRAGMA synchronous = NORMAL")
    return db


def init() -> None:
    with session() as db:
        db.executescript(SCHEMA)


@contextmanager
def session():
    db = connect()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def transaction(db: sqlite3.Connection):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def purge_freed_space(db: sqlite3.Connection) -> None:
    """Fold the write-ahead log back in so deleted text does not linger in it."""
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def get_setting(db, key: str, default=None):
    row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def set_setting(db, key: str, value) -> None:
    db.execute("INSERT INTO settings VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, json.dumps(value)))


def retention_days(db) -> int:
    return int(get_setting(db, "retention_days", DEFAULT_RETENTION_DAYS))


def now() -> float:
    return time.time()
