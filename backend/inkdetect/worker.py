"""Background worker process: reads pages and builds reports, one job at a time.

It is separate from the web server so that a crash inside a model cannot take the
interface down. The server restarts it, and `jobs.recover` picks the work back up.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import signal
import sys
import time

from . import analysis, ingest, jobs, retention
from . import db as store
from .config import LIMITS, data_dir
from .states import JobStatus

log = logging.getLogger("inkdetect.worker")
IDLE_UNLOAD_SECONDS = 120
_stop = False


class Cancelled(Exception):
    pass


def read_job(db, job) -> None:
    from PIL import Image

    from .ocr import pipeline

    assignment_id = job["assignment_id"]
    folder = retention.assignment_dir(assignment_id)
    pages = db.execute("SELECT p.*, f.stored_name, f.kind FROM pages p LEFT JOIN files f ON f.id = p.file_id WHERE p.assignment_id = ? AND p.method = 'pending' ORDER BY p.position", (assignment_id,)).fetchall()
    total = max(1, len(pages))
    for n, page in enumerate(pages):
        if jobs.cancelled(db, job["id"]):
            raise Cancelled
        label = f"Reading page {n + 1} of {total}"
        jobs.progress(db, job["id"], n / total, label)
        try:
            if shutil.disk_usage(data_dir()).free < LIMITS.free_disk_bytes:
                raise ingest.UploadError("This Mac is almost out of storage. Free some space, then try again.")
            data = (folder / page["stored_name"]).read_bytes()
            reading = None
            if page["kind"] == "pdf":
                image, words, _ = ingest.pdf_page(data, page["file_page"])
                if ingest.sensible_text(words):
                    reading = pipeline.from_pdf_text(words)
            else:
                image = ingest.image_frame(data, page["file_page"])
            if reading is None:
                reading, image = pipeline.read_page(image, should_stop=lambda: jobs.cancelled(db, job["id"]))
            if jobs.cancelled(db, job["id"]):
                raise Cancelled
            name = f"{page['id']}.jpg"
            view = image.convert("RGB")
            view.thumbnail((2000, 2000), Image.LANCZOS)
            view.save(folder / name, quality=86)
            with store.transaction(db):
                changed = db.execute(
                    "UPDATE pages SET method = ?, image_name = ?, width = ?, height = ?, text = ?, read_text = ?, reading = ?, error = NULL WHERE id = ?",
                    (reading.method, name, view.width, view.height, reading.text, reading.text, json.dumps(reading.data), page["id"]),
                ).rowcount
            if not changed:
                raise Cancelled
        except Cancelled:
            raise
        except Exception as error:
            # One bad page must not lose the others.
            log.warning("page failed: %s", type(error).__name__)
            message = str(error) if isinstance(error, ingest.UploadError) else "This page could not be read."
            db.execute("UPDATE pages SET method = 'failed', error = ? WHERE id = ?", (message, page["id"]))
    if not db.execute("SELECT 1 FROM pages WHERE assignment_id = ? AND method != 'failed'", (assignment_id,)).fetchone():
        raise ingest.UploadError("None of the pages could be read. Check that the photos are clear and the right way up.")


def analyse_job(db, job) -> None:
    from .ocr import vlm

    vlm.unload()  # one large model in memory at a time

    def progress(value, stage):
        if jobs.cancelled(db, job["id"]):
            raise Cancelled
        jobs.progress(db, job["id"], value, stage)

    analysis.build_report(db, job["assignment_id"], progress)


def run_one(db) -> bool:
    job = jobs.claim(db)
    if job is None:
        return False
    started = time.time()
    try:
        {"read": read_job, "analyse": analyse_job}[job["kind"]](db, job)
        jobs.finish(db, job["id"], JobStatus.DONE)
    except Cancelled:
        jobs.finish(db, job["id"], JobStatus.CANCELLED)
    except LookupError:
        pass  # the assignment was deleted while this ran
    except ingest.UploadError as error:
        jobs.finish(db, job["id"], JobStatus.FAILED, str(error))
    except Exception as error:
        log.exception("job failed") if os.environ.get("INKDETECT_DEBUG") else log.error("job failed: %s", type(error).__name__)
        jobs.finish(db, job["id"], JobStatus.FAILED, "Something went wrong while processing this assignment. Try again.")
    jobs.settle(db, job["assignment_id"])
    log.info("%s job finished in %.1fs", job["kind"], time.time() - started)
    return True


def unload_models() -> None:
    from .detection import model
    from .ocr import vlm
    from .similarity import embed

    for module in (vlm, model, embed):
        try:
            module.unload()
        except Exception:
            pass


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    # Never reach for the network, even if a library would like to.
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")

    def stop(*_):
        global _stop
        _stop = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    # Given by the server, because it may already be gone by the time this line runs.
    parent = int(sys.argv[1]) if len(sys.argv) > 1 else os.getppid()
    store.init()
    db = store.connect()
    jobs.recover(db)
    idle_since, loaded = time.time(), False
    while not _stop:
        if os.getppid() != parent:  # the server has gone
            break
        if run_one(db):
            idle_since, loaded = time.time(), True
            continue
        if loaded and time.time() - idle_since > IDLE_UNLOAD_SECONDS:
            unload_models()
            loaded = False
        time.sleep(0.4)
    db.close()


if __name__ == "__main__":
    sys.exit(main())
