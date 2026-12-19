"""Local web server. Listens on this Mac only and answers only its own pages."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import db as store
from . import analysis, ingest, jobs, retention
from .config import APP_VERSION, LIMITS, MB, ROOT, data_dir
from .report import wording
from .states import LABEL, AIState, AssignmentStatus
from .text import word_count

log = logging.getLogger("inkdetect.server")
DIST = ROOT / "frontend" / "dist"
LOCAL_NAMES = {"127.0.0.1", "localhost", "[::1]"}
SWEEP_SECONDS = 300


class Supervisor:
    """Keeps the worker process alive."""

    def __init__(self) -> None:
        self.process: subprocess.Popen | None = None
        self.failures = 0
        self.started = 0.0

    def start(self) -> None:
        log_path = data_dir() / "worker.log"
        if log_path.exists() and log_path.stat().st_size > 2 * MB:
            log_path.unlink()
        self.started = time.monotonic()
        with open(log_path, "ab") as out:
            self.process = subprocess.Popen([sys.executable, "-m", "inkdetect.worker", str(os.getpid())], cwd=ROOT / "backend", stdout=out, stderr=out)

    def alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    async def watch(self) -> None:
        while True:
            if self.failures and self.alive() and time.monotonic() - self.started > 120:
                self.failures = 0
            if not self.alive():
                self.failures += 1
                log.warning("worker stopped; restarting")
                await asyncio.sleep(min(30, 2**self.failures))
                self.start()
            await asyncio.sleep(1)

    def stop(self) -> None:
        if self.alive():
            self.process.terminate()
            try:
                self.process.wait(8)
            except subprocess.TimeoutExpired:
                self.process.kill()


def create_app(run_worker: bool = True) -> FastAPI:
    supervisor = Supervisor()

    async def sweeper():
        while True:
            try:
                await asyncio.to_thread(_sweep)
            except Exception as error:
                log.warning("retention check failed: %s", type(error).__name__)
            await asyncio.sleep(SWEEP_SECONDS)

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        store.init()
        _sweep()
        tasks = [asyncio.create_task(sweeper())]
        if run_worker:
            supervisor.start()
            tasks.append(asyncio.create_task(supervisor.watch()))
        yield
        for task in tasks:
            task.cancel()
        supervisor.stop()

    app = FastAPI(title="InkDetect", version=APP_VERSION, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.supervisor = supervisor

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if _host_name(request.headers.get("host", "")) not in LOCAL_NAMES:
            return JSONResponse({"error": "InkDetect only answers on this Mac."}, 403)
        origin = request.headers.get("origin")
        if origin is not None and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"error": "Requests from other sites are not allowed."}, 403)
        if request.headers.get("sec-fetch-site") in ("cross-site", "same-site") and request.url.path.startswith("/api"):
            return JSONResponse({"error": "Requests from other sites are not allowed."}, 403)
        # A custom header cannot be sent by another site without a preflight, which is never granted.
        if request.method not in ("GET", "HEAD") and request.headers.get("x-inkdetect") != "1":
            return JSONResponse({"error": "Requests from other sites are not allowed."}, 403)
        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > LIMITS.request_bytes:
            return JSONResponse({"error": f"This upload is larger than {LIMITS.request_bytes // MB} MB in total."}, 413)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; font-src 'self'; "
            "connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(_request, error: HTTPException):
        return JSONResponse({"error": error.detail}, error.status_code)

    @app.exception_handler(ingest.UploadError)
    async def upload_error(_request, error: ingest.UploadError):
        return JSONResponse({"error": str(error)}, 422)

    @app.exception_handler(sqlite3.OperationalError)
    async def storage_error(_request, error):
        log.warning("storage error: %s", type(error).__name__)
        return JSONResponse({"error": "InkDetect could not save to its database. Check that this Mac has free storage, then try again."}, 503)

    _routes(app)
    _pages(app)
    return app


def _host_name(host: str) -> str:
    return re.sub(r":\d+$", "", host).lower()


def _sweep() -> None:
    with store.session() as db:
        retention.sweep(db)


def _one(db, assignment_id: str):
    row = db.execute("SELECT * FROM assignments WHERE id = ?", (assignment_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "This assignment no longer exists.")
    return row


def _job(db, assignment_id: str) -> dict | None:
    row = db.execute("SELECT * FROM jobs WHERE assignment_id = ? ORDER BY created_at DESC LIMIT 1", (assignment_id,)).fetchone()
    if row is None:
        return None
    ahead = 0
    if row["status"] == "queued":
        ahead = db.execute("SELECT COUNT(*) FROM jobs WHERE status = 'running' OR (status = 'queued' AND created_at < ?)", (row["created_at"],)).fetchone()[0]
    return {"id": row["id"], "kind": row["kind"], "status": row["status"], "stage": row["stage"], "progress": row["progress"], "error": row["error"], "ahead": ahead, "started_at": row["created_at"]}


def _stale(report, row) -> bool:
    """The text or the assignment question changed after this report was made."""
    return report["transcript_version"] != row["transcript_version"] or json.loads(report["versions"]).get("question") != analysis.basis(row["prompt"])


def _summary(db, row) -> dict:
    pages = db.execute("SELECT COUNT(*) AS n, SUM(method = 'failed') AS failed FROM pages WHERE assignment_id = ?", (row["id"],)).fetchone()
    report = db.execute("SELECT ai_state, transcript_version, versions, similarity, created_at FROM reports WHERE assignment_id = ?", (row["id"],)).fetchone()
    result = {
        "id": row["id"], "title": row["title"], "student": row["student"], "prompt": row["prompt"], "status": row["status"],
        "created_at": row["created_at"], "updated_at": row["updated_at"], "pages": pages["n"], "failed_pages": pages["failed"] or 0,
        "originals_due_at": row["originals_due_at"], "originals_deleted_at": row["originals_deleted_at"],
        "transcript_version": row["transcript_version"], "confirmed": row["confirmed_version"] == row["transcript_version"],
        "job": _job(db, row["id"]), "report": None,
    }
    if report:
        similarity = json.loads(report["similarity"])
        result["report"] = {
            "state": report["ai_state"], "label": LABEL[AIState(report["ai_state"])], "created_at": report["created_at"],
            "stale": _stale(report, row),
            "matches": sum(1 for m in similarity.get("matches", []) if not m["discounted"]),
        }
    return result


class Details(BaseModel):
    title: str | None = Field(None, max_length=200)
    student: str | None = Field(None, max_length=200)
    prompt: str | None = Field(None, max_length=20_000)


class PageText(BaseModel):
    text: str = Field(max_length=LIMITS.transcript_chars)
    version: int


class Checked(BaseModel):
    words: list[int] = Field(max_length=20_000)


class PageOrder(BaseModel):
    pages: list[str] = Field(max_length=LIMITS.pages_per_assignment)


class Version(BaseModel):
    version: int


class NewSource(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=LIMITS.transcript_chars)


class Settings(BaseModel):
    retention_days: int = Field(ge=0, le=365)


def _routes(app: FastAPI) -> None:
    @app.get("/api/health")
    def health():
        from .detection import assess

        with store.session() as db:
            working = db.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
        return {"ok": True, "version": APP_VERSION, "worker": app.state.supervisor.alive(), "working": working, "detector_enabled": bool(assess.calibration().get("enabled"))}

    @app.get("/api/assignments")
    def list_assignments():
        with store.session() as db:
            rows = db.execute("SELECT * FROM assignments ORDER BY created_at DESC").fetchall()
            return {"assignments": [_summary(db, r) for r in rows]}

    @app.post("/api/assignments", status_code=201)
    async def create(files: list[UploadFile] = File(...), title: str = Form("", max_length=200), student: str = Form("", max_length=200), prompt: str = Form("", max_length=20_000)):
        if len(files) > LIMITS.files_per_assignment:
            raise ingest.UploadError(f"Choose at most {LIMITS.files_per_assignment} files for one assignment.")
        if shutil.disk_usage(data_dir()).free < LIMITS.free_disk_bytes:
            raise ingest.UploadError("This Mac is almost out of storage. Free some space, then try again.")
        assignment_id, at = store.new_id(), store.now()
        folder = retention.assignment_dir(assignment_id)
        try:
            folder.mkdir(parents=True, mode=0o700)
            entries, total = [], 0
            for upload in files:
                data = await upload.read(LIMITS.file_bytes + 1)
                checked = await asyncio.to_thread(ingest.check, data, upload.filename or "")
                total += checked.pages
                if total > LIMITS.pages_per_assignment:
                    raise ingest.UploadError(f"These files have more than {LIMITS.pages_per_assignment} pages together. Split them into separate assignments.")
                file_id = store.new_id()
                stored = f"{file_id}.{checked.extension}"
                await asyncio.to_thread((folder / stored).write_bytes, data)
                entries.append((file_id, stored, ingest.display_name(upload.filename or ""), checked, len(data)))
            name = title.strip() or Path(entries[0][2]).stem or "Untitled assignment"
            with store.session() as db, store.transaction(db):
                db.execute(
                    "INSERT INTO assignments (id, title, student, prompt, status, created_at, updated_at, originals_due_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (assignment_id, name[:200], student.strip(), prompt.strip(), AssignmentStatus.READING, at, at, retention.due_at(at, store.retention_days(db))),
                )
                position = 0
                for n, (file_id, stored, shown, checked, size) in enumerate(entries):
                    db.execute("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?, ?)", (file_id, assignment_id, n, stored, shown, checked.kind, size))
                    for page in range(checked.pages):
                        db.execute("INSERT INTO pages (id, assignment_id, position, file_id, file_page) VALUES (?, ?, ?, ?, ?)", (store.new_id(), assignment_id, position, file_id, page))
                        position += 1
                jobs.enqueue(db, assignment_id, "read")
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        with store.session() as db:
            return _summary(db, _one(db, assignment_id))

    @app.get("/api/assignments/{assignment_id}")
    def read(assignment_id: str):
        with store.session() as db:
            row = _one(db, assignment_id)
            result = _summary(db, row)
            result["files"] = [dict(f) for f in db.execute("SELECT display_name, kind, bytes FROM files WHERE assignment_id = ? ORDER BY position", (assignment_id,))]
            result["page_list"] = [
                {
                    "id": p["id"], "position": p["position"], "method": p["method"], "error": p["error"], "text": p["text"], "edited": p["text"] != p["read_text"],
                    "width": p["width"], "height": p["height"], "has_image": bool(p["image_name"]), "reading": json.loads(p["reading"]) if p["reading"] else None, "checked": json.loads(p["checked"]),
                }
                for p in db.execute("SELECT * FROM pages WHERE assignment_id = ? ORDER BY position", (assignment_id,))
            ]
            return result

    @app.patch("/api/assignments/{assignment_id}")
    def change(assignment_id: str, body: Details):
        with store.session() as db:
            row = _one(db, assignment_id)
            title = (body.title if body.title is not None else row["title"]).strip()
            if not title:
                raise HTTPException(422, "Give the assignment a title.")
            db.execute(
                "UPDATE assignments SET title = ?, student = ?, prompt = ?, updated_at = ? WHERE id = ?",
                (title, row["student"] if body.student is None else body.student.strip(), row["prompt"] if body.prompt is None else body.prompt.strip(), store.now(), assignment_id),
            )
            return _summary(db, _one(db, assignment_id))

    @app.delete("/api/assignments/{assignment_id}")
    def remove(assignment_id: str):
        with store.session() as db:
            _one(db, assignment_id)
            retention.delete_assignment(db, assignment_id)
        return {"deleted": True}

    @app.delete("/api/assignments/{assignment_id}/originals")
    def remove_originals(assignment_id: str):
        with store.session() as db:
            _one(db, assignment_id)
            retention.delete_originals(db, assignment_id)
            jobs.settle(db, assignment_id)
            return _summary(db, _one(db, assignment_id))

    @app.get("/api/assignments/{assignment_id}/pages/{page_id}/image")
    def image(assignment_id: str, page_id: str):
        with store.session() as db:
            row = db.execute("SELECT image_name FROM pages WHERE id = ? AND assignment_id = ?", (page_id, assignment_id)).fetchone()
        if row is None or not row["image_name"]:
            raise HTTPException(404, "The page image has been deleted.")
        path = retention.assignment_dir(assignment_id) / row["image_name"]
        if not path.is_file():
            raise HTTPException(404, "The page image has been deleted.")
        return FileResponse(path, media_type="image/jpeg")

    @app.put("/api/assignments/{assignment_id}/pages/{page_id}/text")
    def save_text(assignment_id: str, page_id: str, body: PageText):
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", body.text.replace("\r\n", "\n"))
        with store.session() as db, store.transaction(db):
            row = _one(db, assignment_id)
            page = db.execute("SELECT * FROM pages WHERE id = ? AND assignment_id = ?", (page_id, assignment_id)).fetchone()
            if page is None:
                raise HTTPException(404, "This page no longer exists.")
            if page["method"] == "pending":
                raise HTTPException(409, "This page is still being read.")
            if body.version != row["transcript_version"]:
                raise HTTPException(409, "This text was changed in another window. Reload to see the latest version.")
            version = row["transcript_version"]
            if text != page["text"]:
                version += 1
                # Typing in a page that could not be read makes it usable again.
                method = "typed" if page["method"] == "failed" and text.strip() else page["method"]
                db.execute("UPDATE pages SET text = ?, method = ?, error = CASE WHEN ? = 'typed' THEN NULL ELSE error END WHERE id = ?", (text, method, method, page_id))
                db.execute("UPDATE assignments SET transcript_version = ?, updated_at = ? WHERE id = ?", (version, store.now(), assignment_id))
        return {"version": version}

    @app.put("/api/assignments/{assignment_id}/order")
    def reorder(assignment_id: str, body: PageOrder):
        with store.session() as db, store.transaction(db):
            row = _one(db, assignment_id)
            _not_busy(db, assignment_id)
            have = [p["id"] for p in db.execute("SELECT id FROM pages WHERE assignment_id = ? ORDER BY position", (assignment_id,))]
            if sorted(have) != sorted(body.pages):
                raise HTTPException(409, "The pages have changed. Reload and try again.")
            version = row["transcript_version"]
            if have != body.pages:
                version += 1
                for n, page_id in enumerate(body.pages):
                    db.execute("UPDATE pages SET position = ? WHERE id = ?", (n, page_id))
                db.execute("UPDATE assignments SET transcript_version = ?, updated_at = ? WHERE id = ?", (version, store.now(), assignment_id))
        return {"version": version}

    @app.delete("/api/assignments/{assignment_id}/pages/{page_id}")
    def remove_page(assignment_id: str, page_id: str):
        """Remove one page with its image and text, for example a photo taken twice."""
        with store.session() as db:
            with store.transaction(db):
                row = _one(db, assignment_id)
                _not_busy(db, assignment_id)
                pages = db.execute("SELECT id, file_id, image_name FROM pages WHERE assignment_id = ? ORDER BY position", (assignment_id,)).fetchall()
                page = next((p for p in pages if p["id"] == page_id), None)
                if page is None:
                    raise HTTPException(404, "This page no longer exists.")
                if len(pages) == 1:
                    raise HTTPException(409, "This is the only page. Delete the assignment instead.")
                db.execute("DELETE FROM pages WHERE id = ?", (page_id,))
                for n, other in enumerate(p for p in pages if p["id"] != page_id):
                    db.execute("UPDATE pages SET position = ? WHERE id = ?", (n, other["id"]))
                unused = [page["image_name"]]
                if not any(p["file_id"] == page["file_id"] for p in pages if p["id"] != page_id):
                    file = db.execute("SELECT stored_name FROM files WHERE id = ?", (page["file_id"],)).fetchone()
                    unused.append(file["stored_name"] if file else None)
                    db.execute("DELETE FROM files WHERE id = ?", (page["file_id"],))
                version = row["transcript_version"] + 1
                db.execute("UPDATE assignments SET transcript_version = ?, updated_at = ? WHERE id = ?", (version, store.now(), assignment_id))
            for name in filter(None, unused):
                (retention.assignment_dir(assignment_id) / name).unlink(missing_ok=True)
            store.purge_freed_space(db)
        return {"version": version}

    @app.put("/api/assignments/{assignment_id}/pages/{page_id}/checked")
    def save_checked(assignment_id: str, page_id: str, body: Checked):
        """Remember which uncertain words the teacher has looked at."""
        with store.session() as db:
            done = db.execute("UPDATE pages SET checked = ? WHERE id = ? AND assignment_id = ?", (json.dumps(sorted(set(body.words))), page_id, assignment_id)).rowcount
        if not done:
            raise HTTPException(404, "This page no longer exists.")
        return {"checked": len(set(body.words))}

    @app.post("/api/assignments/{assignment_id}/confirm")
    def confirm(assignment_id: str, body: Version):
        """The teacher has checked the text. This starts the analysis."""
        with store.session() as db, store.transaction(db):
            row = _one(db, assignment_id)
            _ready_for_analysis(db, assignment_id)
            if body.version != row["transcript_version"]:
                raise HTTPException(409, "This text was changed in another window. Reload to see the latest version.")
            at = store.now()
            db.execute("UPDATE assignments SET confirmed_version = transcript_version, confirmed_at = ?, updated_at = ? WHERE id = ?", (at, at, assignment_id))
            jobs.enqueue(db, assignment_id, "analyse")
        return {"queued": True}

    @app.post("/api/assignments/{assignment_id}/analyse")
    def analyse(assignment_id: str):
        """Run the analysis without confirming, or run it again."""
        with store.session() as db, store.transaction(db):
            _one(db, assignment_id)
            _ready_for_analysis(db, assignment_id)
            jobs.enqueue(db, assignment_id, "analyse")
        return {"queued": True}

    @app.post("/api/assignments/{assignment_id}/retry")
    def retry(assignment_id: str):
        """Read failed or cancelled pages again."""
        with store.session() as db, store.transaction(db):
            row = _one(db, assignment_id)
            if row["originals_deleted_at"]:
                raise HTTPException(409, "The original files have been deleted, so the pages cannot be read again.")
            _not_busy(db, assignment_id)
            db.execute("UPDATE pages SET method = 'pending', error = NULL WHERE assignment_id = ? AND method = 'failed'", (assignment_id,))
            if not db.execute("SELECT 1 FROM pages WHERE assignment_id = ? AND method = 'pending'", (assignment_id,)).fetchone():
                raise HTTPException(409, "Every page has already been read.")
            db.execute("UPDATE assignments SET transcript_version = transcript_version + 1 WHERE id = ?", (assignment_id,))
            jobs.enqueue(db, assignment_id, "read")
        return {"queued": True}

    @app.post("/api/assignments/{assignment_id}/cancel")
    def cancel(assignment_id: str):
        with store.session() as db, store.transaction(db):
            _one(db, assignment_id)
            db.execute("UPDATE jobs SET cancel = 1 WHERE assignment_id = ? AND status = 'running'", (assignment_id,))
            db.execute("UPDATE jobs SET status = 'cancelled', updated_at = ? WHERE assignment_id = ? AND status = 'queued'", (store.now(), assignment_id))
            jobs.settle(db, assignment_id)
        return {"cancelled": True}

    @app.get("/api/assignments/{assignment_id}/report")
    def report(assignment_id: str):
        with store.session() as db:
            return load_report(db, assignment_id)

    @app.get("/api/assignments/{assignment_id}/report.pdf")
    def report_pdf(assignment_id: str):
        from .report import pdf

        with store.session() as db:
            data = load_report(db, assignment_id)
        name = re.sub(r"[^\w\- ]+", "", data["assignment"]["title"]).strip()[:80] or "Report"
        return Response(pdf.render(data), media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(f'InkDetect - {name}.pdf')}"})

    @app.get("/api/sources")
    def sources():
        with store.session() as db:
            rows = db.execute("SELECT id, title, words, created_at, substr(text, 1, 220) AS preview FROM sources ORDER BY created_at DESC").fetchall()
            return {"sources": [dict(r) for r in rows]}

    def _add_source(title: str, text: str) -> dict:
        words = word_count(text)
        if words < 12:
            raise ingest.UploadError("This reference has fewer than 12 words, which is too short to compare.")
        source_id, at = store.new_id(), store.now()
        with store.session() as db:
            db.execute("INSERT INTO sources VALUES (?, ?, ?, ?, ?)", (source_id, title.strip()[:200], text, words, at))
        return {"id": source_id, "title": title.strip(), "words": words, "created_at": at, "preview": text[:220]}

    @app.post("/api/sources", status_code=201)
    def add_source(body: NewSource):
        if not body.title.strip():
            raise HTTPException(422, "Give the reference a title.")
        return _add_source(body.title, body.text)

    @app.post("/api/sources/file", status_code=201)
    async def add_source_file(file: UploadFile = File(...)):
        data = await file.read(LIMITS.file_bytes + 1)
        name = ingest.display_name(file.filename or "")
        text = await asyncio.to_thread(reference_text, data, name)
        return await asyncio.to_thread(_add_source, Path(name).stem or name, text)

    @app.delete("/api/sources/{source_id}")
    def remove_source(source_id: str):
        with store.session() as db:
            if not db.execute("SELECT 1 FROM sources WHERE id = ?", (source_id,)).fetchone():
                raise HTTPException(404, "This reference no longer exists.")
            retention.delete_source(db, source_id)
        return {"deleted": True}

    @app.get("/api/settings")
    def settings():
        from .detection import assess

        with store.session() as db:
            cal = assess.calibration()
            return {"retention_days": store.retention_days(db), "storage": retention.storage_used(db), "folder": str(data_dir()), "version": APP_VERSION, "accuracy": _accuracy(), "detector": {"enabled": bool(cal.get("enabled")), "name": cal.get("detector"), "lengths": cal.get("lengths", []), "newer_ai": cal.get("newer_ai")}, "models": retention.installed_models()}

    @app.put("/api/settings")
    def save_settings(body: Settings):
        """The new period applies to originals that are still stored, too."""
        with store.session() as db:
            with store.transaction(db):
                store.set_setting(db, "retention_days", body.retention_days)
                for row in db.execute("SELECT id, created_at FROM assignments WHERE originals_deleted_at IS NULL").fetchall():
                    db.execute("UPDATE assignments SET originals_due_at = ? WHERE id = ?", (retention.due_at(row["created_at"], body.retention_days), row["id"]))
            retention.sweep(db)
        return settings()


def _not_busy(db, assignment_id: str) -> None:
    if db.execute("SELECT 1 FROM jobs WHERE assignment_id = ? AND status IN ('queued','running')", (assignment_id,)).fetchone():
        raise HTTPException(409, "This assignment is already being processed.")


def _ready_for_analysis(db, assignment_id: str) -> None:
    _not_busy(db, assignment_id)
    if not db.execute("SELECT 1 FROM pages WHERE assignment_id = ? AND trim(text) != ''", (assignment_id,)).fetchone():
        raise HTTPException(409, "There is no text to analyse yet.")


def _accuracy() -> dict:
    path = Path(__file__).with_name("accuracy.json")
    return json.loads(path.read_text()) if path.exists() else {}


def load_report(db, assignment_id: str) -> dict:
    row = _one(db, assignment_id)
    report = db.execute("SELECT * FROM reports WHERE assignment_id = ?", (assignment_id,)).fetchone()
    if report is None:
        raise HTTPException(404, "This assignment has no report yet.")
    part = {k: json.loads(report[k]) for k in ("versions", "transcription", "ai", "similarity", "writing")}
    accuracy = _accuracy()
    return {
        "assignment": _summary(db, row), "created_at": report["created_at"], "text": report["text"], **part, "accuracy": accuracy,
        "stale": _stale(report, row),
        "said": wording.summary(part["ai"], part["similarity"], part["writing"], part["transcription"], accuracy),
    }


def reference_text(data: bytes, name: str) -> str:
    """Read a reference document: plain text, or a PDF with selectable text."""
    if data[:1024].lstrip()[:5] == b"%PDF-":
        checked = ingest.check(data, name)
        from .ocr import pipeline

        pages = []
        for index in range(checked.pages):
            words = ingest.pdf_page(data, index)[1]
            if words:
                pages.append(pipeline.from_pdf_text(words).text)
        text = "\n\n".join(pages)
        if word_count(text) < 12:
            raise ingest.UploadError(f"{name} has no selectable text. Upload it as an assignment instead, or paste its text.")
        return text[: LIMITS.transcript_chars]
    if len(data) > LIMITS.file_bytes:
        raise ingest.UploadError(f"{name} is larger than {LIMITS.file_bytes // MB} MB.")
    if b"\x00" in data[:4096] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ingest.UploadError(f"{name} is not a text file. Use a .txt, .md or PDF file, or paste the text.")
    for encoding in ("utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)[: LIMITS.transcript_chars]
        except UnicodeDecodeError:
            continue
    raise ingest.UploadError(f"{name} could not be read as text.")


def _pages(app: FastAPI) -> None:
    @app.get("/{path:path}")
    def page(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found.")
        target = (DIST / path).resolve()
        if path and target.is_relative_to(DIST.resolve()) and target.is_file():
            return FileResponse(target)
        index = DIST / "index.html"
        if not index.is_file():
            raise HTTPException(503, "The interface has not been built yet. Run ./start.sh.")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()
