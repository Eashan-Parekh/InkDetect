"""Persistent background work. Jobs live in SQLite, so they survive a restart."""

from __future__ import annotations

from . import db as store
from .states import AssignmentStatus, JobStatus

MAX_ATTEMPTS = 2


def enqueue(db, assignment_id: str, kind: str) -> str:
    """Queue work, unless the same work is already waiting."""
    row = db.execute("SELECT id FROM jobs WHERE assignment_id = ? AND kind = ? AND status = 'queued'", (assignment_id, kind)).fetchone()
    if row:
        return row["id"]
    job_id, at = store.new_id(), store.now()
    db.execute("INSERT INTO jobs (id, assignment_id, kind, status, created_at, updated_at) VALUES (?, ?, ?, 'queued', ?, ?)", (job_id, assignment_id, kind, at, at))
    status = AssignmentStatus.READING if kind == "read" else AssignmentStatus.ANALYSING
    db.execute("UPDATE assignments SET status = ?, updated_at = ? WHERE id = ?", (status, at, assignment_id))
    return job_id


def claim(db):
    with store.transaction(db):
        row = db.execute("SELECT * FROM jobs WHERE status = 'queued' ORDER BY created_at LIMIT 1").fetchone()
        if row:
            db.execute("UPDATE jobs SET status = 'running', attempts = attempts + 1, stage = '', progress = 0, updated_at = ? WHERE id = ?", (store.now(), row["id"]))
    return row


def progress(db, job_id: str, value: float, stage: str) -> None:
    db.execute("UPDATE jobs SET progress = ?, stage = ?, updated_at = ? WHERE id = ?", (value, stage, store.now(), job_id))


def cancelled(db, job_id: str) -> bool:
    row = db.execute("SELECT cancel FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return row is None or bool(row["cancel"])  # a missing row means the assignment was deleted


def finish(db, job_id: str, status: JobStatus, error: str | None = None) -> None:
    db.execute("UPDATE jobs SET status = ?, error = ?, progress = CASE WHEN ? = 'done' THEN 1 ELSE progress END, updated_at = ? WHERE id = ?", (status, error, status, store.now(), job_id))


def recover(db) -> int:
    """After a crash or restart: requeue interrupted jobs, but not endlessly."""
    with store.transaction(db):
        rows = db.execute("SELECT * FROM jobs WHERE status = 'running'").fetchall()
        for row in rows:
            if row["cancel"]:
                finish(db, row["id"], JobStatus.CANCELLED)
                settle(db, row["assignment_id"])
            elif row["attempts"] >= MAX_ATTEMPTS:
                finish(db, row["id"], JobStatus.FAILED, "This step stopped unexpectedly twice. Try again, or upload a smaller or clearer file.")
                settle(db, row["assignment_id"])
            else:
                db.execute("UPDATE jobs SET status = 'queued', updated_at = ? WHERE id = ?", (store.now(), row["id"]))
    return len(rows)


def settle(db, assignment_id: str) -> None:
    """Give an assignment the right status once no work is pending."""
    if db.execute("SELECT 1 FROM jobs WHERE assignment_id = ? AND status IN ('queued','running')", (assignment_id,)).fetchone():
        return
    if db.execute("SELECT 1 FROM reports WHERE assignment_id = ?", (assignment_id,)).fetchone():
        status = AssignmentStatus.READY
    elif db.execute("SELECT 1 FROM pages WHERE assignment_id = ? AND method NOT IN ('pending','failed')", (assignment_id,)).fetchone():
        status = AssignmentStatus.REVIEW
    else:
        status = AssignmentStatus.FAILED
    db.execute("UPDATE assignments SET status = ?, updated_at = ? WHERE id = ?", (status, store.now(), assignment_id))
