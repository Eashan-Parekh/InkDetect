"""Deletes originals on schedule, and everything else on request."""

from __future__ import annotations

import json
import logging
import shutil

from . import db as store

log = logging.getLogger("inkdetect.retention")
DAY = 86400.0


def assignment_dir(assignment_id: str):
    if not assignment_id.isalnum():
        raise ValueError("bad id")
    return store.files_dir() / assignment_id


def due_at(created: float, days: int) -> float | None:
    """`days` of 0 means keep until deleted by hand."""
    return created + days * DAY if days > 0 else None


def sweep(db, at: float | None = None) -> int:
    """Delete originals that are due. Runs at startup and every few minutes."""
    at = store.now() if at is None else at
    rows = db.execute(
        "SELECT id FROM assignments WHERE originals_deleted_at IS NULL AND originals_due_at IS NOT NULL AND originals_due_at <= ?", (at,)
    ).fetchall()
    for row in rows:
        delete_originals(db, row["id"], at)
    _remove_orphans(db)
    store.purge_freed_space(db)  # again, in case the database was busy when something was deleted
    if rows:
        log.info("retention removed originals for %d assignments", len(rows))
    return len(rows)


def delete_originals(db, assignment_id: str, at: float | None = None) -> None:
    """Remove uploads, page renders and every other image of the work."""
    at = store.now() if at is None else at
    busy = db.execute("SELECT 1 FROM jobs WHERE assignment_id = ? AND kind = 'read' AND status IN ('queued','running')", (assignment_id,)).fetchone()
    with store.transaction(db):
        if busy:
            db.execute("UPDATE jobs SET cancel = 1 WHERE assignment_id = ? AND kind = 'read' AND status = 'running'", (assignment_id,))
            db.execute("UPDATE jobs SET status = 'cancelled', updated_at = ? WHERE assignment_id = ? AND kind = 'read' AND status = 'queued'", (at, assignment_id))
        db.execute("UPDATE assignments SET originals_deleted_at = ?, updated_at = ? WHERE id = ?", (at, at, assignment_id))
        db.execute("UPDATE pages SET image_name = NULL WHERE assignment_id = ?", (assignment_id,))
        db.execute("DELETE FROM files WHERE assignment_id = ?", (assignment_id,))
    shutil.rmtree(assignment_dir(assignment_id), ignore_errors=True)


def delete_assignment(db, assignment_id: str) -> None:
    """Remove an assignment and every trace of it, including excerpts of it kept
    in other assignments' similarity results."""
    with store.transaction(db):
        _scrub(db, assignment_id)
        db.execute("DELETE FROM assignments WHERE id = ?", (assignment_id,))
    shutil.rmtree(assignment_dir(assignment_id), ignore_errors=True)
    store.purge_freed_space(db)


def delete_source(db, source_id: str) -> None:
    with store.transaction(db):
        _scrub(db, source_id)
        db.execute("DELETE FROM sources WHERE id = ?", (source_id,))
    store.purge_freed_space(db)


def _scrub(db, source_id: str) -> None:
    db.execute("DELETE FROM vectors WHERE owner_id = ?", (source_id,))
    for row in db.execute("SELECT id, similarity FROM reports WHERE similarity LIKE ?", (f"%{source_id}%",)).fetchall():
        result = json.loads(row["similarity"])
        kept = [m for m in result.get("matches", []) if m["source_id"] != source_id]
        result["removed_sources"] = result.get("removed_sources", 0) + (len(kept) != len(result.get("matches", [])))
        result["matches"] = kept
        result["matched_words"] = matched_words(kept)
        db.execute("UPDATE reports SET similarity = ? WHERE id = ?", (json.dumps(result), row["id"]))


def matched_words(matches: list[dict]) -> int:
    """Words covered by counted matches, without counting overlaps twice."""
    from .text import tokens

    seen: set[int] = set()
    for m in matches:
        if m["type"] != "meaning" and not m["discounted"]:
            seen.update(m["start"] + t.start for t in tokens(m["excerpt"]))
    return len(seen)


def traces(db, needle: str) -> list[str]:
    """Where an id or phrase still appears. Used after deletion to prove it is gone."""
    found = []
    for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        columns = [c["name"] for c in db.execute(f"PRAGMA table_info({table})")]
        for column in columns:
            if db.execute(f"SELECT 1 FROM {table} WHERE CAST({column} AS TEXT) LIKE ? LIMIT 1", (f"%{needle}%",)).fetchone():
                found.append(f"{table}.{column}")
    return found


def _remove_orphans(db) -> None:
    """Clear folders left behind if the app stopped between two steps of a deletion."""
    folder = store.files_dir()
    if not folder.exists():
        return
    live = {r["id"] for r in db.execute("SELECT id FROM assignments WHERE originals_deleted_at IS NULL")}
    for child in folder.iterdir():
        if child.is_dir() and child.name not in live and store.now() - child.stat().st_mtime > 600:
            shutil.rmtree(child, ignore_errors=True)


def storage_used(db) -> dict:
    def size(path):
        return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.exists() else 0

    from .config import MODELS, data_dir

    database = sum(p.stat().st_size for p in data_dir().glob("inkdetect.db*"))
    return {"originals": size(store.files_dir()), "database": database, "models": sum(size(MODELS / m[0]) for m in APP_MODELS)}


APP_MODELS = (
    ("paddleocr-vl", "PaddleOCR-VL 1.8", "Reads the page a second time and supplies the words", "Apache-2.0"),
    ("desklib", "Desklib AI text detector 1.01", "Looks for AI-writing indicators", "MIT"),
    ("bge-small", "BGE small 1.5", "Finds passages with a similar meaning", "MIT"),
)


def installed_models() -> list[dict]:
    from .config import MODELS

    out = [{"name": "Apple Vision", "purpose": "Finds the words on the page and reads them once", "license": "Part of macOS", "installed": True, "bytes": 0}]
    for folder, name, purpose, license_name in APP_MODELS:
        weights = list((MODELS / folder).glob("*.safetensors"))
        out.append({"name": name, "purpose": purpose, "license": license_name, "installed": bool(weights), "bytes": sum(p.stat().st_size for p in weights)})
    return out
