"""Builds a complete report from a transcript."""

from __future__ import annotations

import hashlib
import json
import logging
from difflib import SequenceMatcher

import numpy as np

from . import db as store
from .config import APP_VERSION, PIPELINE_VERSION
from .detection import assess as detection
from .ocr.textmetrics import loose
from .similarity import embed as embedding
from .similarity import engine as similarity
from .writing import stats as writing

log = logging.getLogger("inkdetect.analysis")


def basis(prompt: str) -> str:
    """Identifies the assignment question a report was made with."""
    return hashlib.sha256(prompt.encode()).hexdigest()[:16]


def transcript(pages) -> str:
    return "\n\n".join(p["text"].strip() for p in pages if p["text"].strip())


def unresolved(text: str, reading: dict, checked: set[int]) -> tuple[int, float, list[int]]:
    """What is still open after the teacher's review: marked words that were neither changed nor checked,
    the number of words expected to be wrong, and the lengths of stretches that may be missing."""
    words, now = reading["words"], text.split()
    same = SequenceMatcher(None, [w["t"] for w in words], now, autojunk=False).get_matching_blocks()
    left = [k for block in same for k in range(block.a, block.a + block.size) if k not in checked]
    kept = {k for block in same for k in range(block.b, block.b + block.size)}
    typed = {loose(w) for k, w in enumerate(now) if k not in kept}
    gaps = []
    for k, gap in enumerate(reading.get("missing") or []):
        lost = gap["t"].split()
        # Settled when the teacher dealt with it, or typed most of the words in without using its button.
        if len(words) + k not in checked and sum(loose(w) in typed for w in lost) < len(lost) / 2:
            gaps.append(len(lost))
    return sum(words[k]["u"] for k in left), sum(words[k]["risk"] for k in left), gaps


def transcription_summary(assignment, pages) -> dict:
    readings = [(p, json.loads(p["reading"])) for p in pages if p["reading"]]
    total = sum(len(r["words"]) for _, r in readings)
    uncertain = sum(r["quality"]["uncertain"] for _, r in readings)
    second = sum(r["quality"]["from_second"] for _, r in readings)
    open_items = [unresolved(p["text"], r, set(json.loads(p["checked"]))) for p, r in readings]
    lost = sum(sum(gaps) for _, _, gaps in open_items)
    scanned = any(p["method"] == "ocr" for p in pages)
    per_page = []
    for p in pages:
        q = json.loads(p["reading"])["quality"] if p["reading"] else None
        per_page.append({"position": p["position"], "method": p["method"], "error": p["error"], "quality": q, "edited": p["text"] != p["read_text"]})
    return {
        "method": "ocr" if scanned else "typed" if any(p["method"] == "typed" for p in pages) else "embedded",
        "confirmed": assignment["confirmed_version"] == assignment["transcript_version"],
        "words_read": total, "uncertain": uncertain, "unchecked": sum(n for n, _, _ in open_items), "gaps": sum(len(gaps) for _, _, gaps in open_items),
        # Words that may be missing count as wrong, so a page that was only partly read is not assessed.
        "expected_wrong_share": round((sum(risk for _, risk, _ in open_items) + lost) / (total + lost), 4) if total else 0.0,
        "from_second": second, "failed_pages": sum(p["method"] in ("failed", "pending") for p in pages), "pages": per_page,
        "one_reader": sum(p["method"] == "ocr" and r["quality"]["readers"] == "one reader" for p, r in readings),
        "edited": any(x["edited"] for x in per_page),
    }


def sources_for(db, assignment_id: str) -> list[similarity.Source]:
    found = [similarity.Source(r["id"], r["title"], "reference", r["text"]) for r in db.execute("SELECT * FROM sources")]
    for a in db.execute("SELECT id, title, student FROM assignments WHERE id != ? AND status IN ('review','ready','analysing')", (assignment_id,)).fetchall():
        text = transcript(db.execute("SELECT text FROM pages WHERE assignment_id = ? ORDER BY position", (a["id"],)).fetchall())
        if text:
            found.append(similarity.Source(a["id"], f"{a['title']} ({a['student']})" if a["student"] else a["title"], "assignment", text))
    return found


def stored_vectors(db, embed):
    """Sentence vectors are slow to make and only change with the text, so keep them."""
    def vectors(source: similarity.Source):
        digest = hashlib.sha256(f"{embedding.NAME}:{source.text}".encode()).hexdigest()
        row = db.execute("SELECT * FROM vectors WHERE owner_id = ? AND text_hash = ?", (source.id, digest)).fetchone()
        if row:
            spans = [tuple(x) for x in json.loads(row["spans"])]
            return spans, np.frombuffer(row["data"], np.float32).reshape(len(spans), -1)
        spans, matrix = similarity.sentence_vectors(source.text, embed)
        if spans:
            # Only keep vectors for a document that still exists.
            db.execute(
                "INSERT OR REPLACE INTO vectors SELECT ?, ?, ?, ? WHERE EXISTS (SELECT 1 FROM sources WHERE id = ? UNION SELECT 1 FROM assignments WHERE id = ?)",
                (source.id, digest, json.dumps(spans), matrix.astype(np.float32).tobytes(), source.id, source.id),
            )
        return spans, matrix

    return vectors


def build_report(db, assignment_id: str, progress=lambda value, stage: None) -> str:
    assignment = db.execute("SELECT * FROM assignments WHERE id = ?", (assignment_id,)).fetchone()
    pages = db.execute("SELECT * FROM pages WHERE assignment_id = ? ORDER BY position", (assignment_id,)).fetchall()
    text = transcript(pages)
    summary = transcription_summary(assignment, pages)
    version = assignment["transcript_version"]

    progress(0.05, "Measuring sentences and vocabulary")
    try:
        described = writing.analyse(text)
    except Exception as error:
        log.warning("writing analysis failed: %s", type(error).__name__)
        described = {"error": "Writing analysis could not run on this text.", "items": [], "hidden": []}

    progress(0.25, "Comparing with documents on this Mac")
    sources = sources_for(db, assignment_id)
    note = None
    try:
        embed = embedding.embed if embedding.available() else None
        try:
            compared = similarity.compare(text, sources, assignment["prompt"], embed, stored_vectors(db, embed) if embed else None)
        except Exception:
            if embed is None:
                raise
            # Keep the stronger methods if only the meaning search breaks.
            compared = similarity.compare(text, sources, assignment["prompt"], None)
            note = "The search for similar meaning could not run."
        if embed is None:
            note = "The model for similar meaning is not installed, so only wording was compared."
        matched = compared.as_dict()
    except Exception as error:
        log.warning("similarity failed: %s", type(error).__name__)
        matched = {"error": "The similarity comparison could not run on this text.", "matches": [], "searched": {"reference": 0, "assignment": 0, "internet": False}, "matched_words": 0, "total_words": 0}
    if note:
        matched["note"] = note
    embedding.unload()

    progress(0.6, "Checking for AI-writing indicators")
    result = detection.assess(text, detection.Transcription(summary["method"], summary["confirmed"], summary["expected_wrong_share"], summary["failed_pages"]))
    ai = result.as_dict()

    versions = {
        "app": APP_VERSION, "pipeline": PIPELINE_VERSION, "similarity": similarity.VERSION, "writing": writing.VERSION,
        "detector": detection.calibration().get("detector"), "calibration": detection.calibration().get("version"), "question": basis(assignment["prompt"]),
    }
    progress(0.95, "Saving the report")
    report_id = store.new_id()
    with store.transaction(db):
        if not db.execute("SELECT 1 FROM assignments WHERE id = ?", (assignment_id,)).fetchone():
            raise LookupError("assignment deleted")
        # A source may have been deleted while this ran; do not bring its text back.
        live = {r[0] for r in db.execute("SELECT id FROM sources UNION SELECT id FROM assignments")}
        matched["matches"] = [m for m in matched["matches"] if m["source_id"] in live]
        db.execute("DELETE FROM reports WHERE assignment_id = ?", (assignment_id,))
        db.execute(
            "INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (report_id, assignment_id, version, store.now(), json.dumps(versions), json.dumps(summary), str(result.state), json.dumps(ai), json.dumps(matched), json.dumps(described), text),
        )
    return report_id
