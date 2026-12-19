import json

import pytest
from conftest import ESSAY, pdf_bytes, picture, upload

from inkdetect import db as store
from inkdetect import jobs, retention, worker

DAY = 86400


def make(client, work, **form):
    a = upload(client, ("essay.pdf", pdf_bytes()), **form).json()
    work()
    return a["id"]


def finish(client, work, assignment_id):
    version = client.get(f"/api/assignments/{assignment_id}").json()["transcript_version"]
    assert client.post(f"/api/assignments/{assignment_id}/confirm", json={"version": version}).status_code == 200
    work()
    return client.get(f"/api/assignments/{assignment_id}/report").json()


def test_full_path_from_upload_to_report(client, work):
    a = make(client, work, title="Libraries", student="Student A")
    assert client.get(f"/api/assignments/{a}").json()["status"] == "review"
    report = finish(client, work, a)
    assert report["assignment"]["status"] == "ready" and not report["stale"]
    assert report["ai"]["state"] in ("INSUFFICIENT_EVIDENCE", "NO_STRONG_INDICATORS", "INCONCLUSIVE", "INDICATORS_PRESENT")
    assert report["writing"]["words"] > 100 and report["similarity"]["searched"]["internet"] is False


def test_editing_marks_the_report_out_of_date_and_removes_confirmation(client, work):
    a = make(client, work)
    finish(client, work, a)
    body = client.get(f"/api/assignments/{a}").json()
    page = body["page_list"][0]
    assert client.put(f"/api/assignments/{a}/pages/{page['id']}/text", json={"text": page["text"] + " New ending.", "version": body["transcript_version"]}).json()["version"] == body["transcript_version"] + 1
    after = client.get(f"/api/assignments/{a}").json()
    assert after["report"]["stale"] and not after["confirmed"] and after["page_list"][0]["edited"]


def test_two_windows_cannot_overwrite_each_other(client, work):
    a = make(client, work)
    body = client.get(f"/api/assignments/{a}").json()
    page, version = body["page_list"][0]["id"], body["transcript_version"]
    assert client.put(f"/api/assignments/{a}/pages/{page}/text", json={"text": "First window.", "version": version}).status_code == 200
    r = client.put(f"/api/assignments/{a}/pages/{page}/text", json={"text": "Second window.", "version": version})
    assert r.status_code == 409 and client.get(f"/api/assignments/{a}").json()["page_list"][0]["text"] == "First window."


def test_one_bad_page_does_not_lose_the_others(client, work, fake_reader, data):
    a = upload(client, ("1.png", picture("one")), ("2.png", picture("two"))).json()["id"]
    with store.session() as db:
        stored = db.execute("SELECT stored_name FROM files WHERE assignment_id = ? AND position = 1", (a,)).fetchone()[0]
    (data / "originals" / a / stored).write_bytes(b"damaged on disk")
    work()
    body = client.get(f"/api/assignments/{a}").json()
    assert [p["method"] for p in body["page_list"]] == ["ocr", "failed"] and body["status"] == "review" and body["failed_pages"] == 1
    report = finish(client, work, a)
    assert report["transcription"]["failed_pages"] == 1


def test_typing_a_page_that_could_not_be_read(client, work, fake_reader, data):
    a = upload(client, ("1.png", picture("one"))).json()["id"]
    for f in (data / "originals" / a).iterdir():
        f.write_bytes(b"x")
    work()
    body = client.get(f"/api/assignments/{a}").json()
    assert body["status"] == "failed" and body["job"]["error"]
    client.put(f"/api/assignments/{a}/pages/{body['page_list'][0]['id']}/text", json={"text": ESSAY, "version": body["transcript_version"]})
    assert client.get(f"/api/assignments/{a}").json()["page_list"][0]["method"] == "typed"
    assert finish(client, work, a)["writing"]["words"] > 100


def test_interrupted_work_restarts_once_then_stops(client):
    a = upload(client, ("essay.pdf", pdf_bytes())).json()["id"]
    with store.session() as db:
        assert jobs.claim(db)["assignment_id"] == a
        jobs.recover(db)
        assert jobs.claim(db) is not None
        jobs.recover(db)
        row = db.execute("SELECT * FROM jobs").fetchone()
    assert row["status"] == "failed" and "unexpectedly" in row["error"]
    assert client.get(f"/api/assignments/{a}").json()["status"] == "failed"


def test_cancel_then_retry(client, work):
    a = upload(client, ("essay.pdf", pdf_bytes())).json()["id"]
    client.post(f"/api/assignments/{a}/cancel")
    work()
    assert client.get(f"/api/assignments/{a}").json()["job"]["status"] == "cancelled"
    assert client.post(f"/api/assignments/{a}/retry").status_code == 200
    work()
    assert client.get(f"/api/assignments/{a}").json()["status"] == "review"


def test_originals_are_deleted_when_due_and_text_stays(client, work, data):
    a = make(client, work)
    with store.session() as db:
        created = db.execute("SELECT created_at FROM assignments").fetchone()[0]
        assert retention.sweep(db, created + 7 * DAY - 60) == 0 and any((data / "originals" / a).iterdir())
        assert retention.sweep(db, created + 7 * DAY + 1) == 1
    assert not (data / "originals" / a).exists()
    body = client.get(f"/api/assignments/{a}").json()
    assert body["originals_deleted_at"] and body["page_list"][0]["text"] and not body["page_list"][0]["has_image"] and body["files"] == []
    assert client.get(f"/api/assignments/{a}/pages/{body['page_list'][0]['id']}/image").status_code == 404
    assert client.post(f"/api/assignments/{a}/retry").status_code == 409


def test_overdue_originals_go_at_startup(client, work, data):
    a = make(client, work)
    with store.session() as db:
        db.execute("UPDATE assignments SET originals_due_at = 1")
    from fastapi.testclient import TestClient

    from inkdetect.server import create_app

    with TestClient(create_app(run_worker=False), base_url="http://127.0.0.1"):
        assert not (data / "originals" / a).exists()


def test_changing_the_period_applies_to_stored_originals(client, work, data):
    a = make(client, work)
    with store.session() as db:
        db.execute("UPDATE assignments SET created_at = created_at - ?", (3 * DAY,))
    client.put("/api/settings", json={"retention_days": 0})
    assert client.get(f"/api/assignments/{a}").json()["originals_due_at"] is None
    client.put("/api/settings", json={"retention_days": 2})
    assert not (data / "originals" / a).exists()
    assert client.put("/api/settings", json={"retention_days": -1}).status_code == 422


def test_deleting_originals_early(client, work, data):
    a = make(client, work)
    assert client.delete(f"/api/assignments/{a}/originals").json()["originals_deleted_at"]
    assert not (data / "originals" / a).exists() and client.get(f"/api/assignments/{a}").json()["page_list"][0]["text"]


def test_deleting_an_assignment_leaves_no_trace(client, work, data):
    secret = "The purple lighthouse keeper whispered about seventeen forgotten violins beneath the frozen harbour every Thursday evening. "
    a = upload(client, ("a.pdf", pdf_bytes(secret + ESSAY)), title="Zebra-Title", student="Quentin Marker").json()["id"]
    b = upload(client, ("b.pdf", pdf_bytes(ESSAY + " " + secret))).json()["id"]
    work()
    finish(client, work, a)
    report = finish(client, work, b)
    assert any(m["source_id"] == a for m in report["similarity"]["matches"])
    client.delete(f"/api/assignments/{a}")
    with store.session() as db:
        for needle in (a, "Zebra-Title", "Quentin Marker"):
            assert retention.traces(db, needle) == []
        assert db.execute("SELECT COUNT(*) FROM jobs WHERE assignment_id = ?", (a,)).fetchone()[0] == 0
    raw = b"".join(p.read_bytes() for p in data.glob("inkdetect.db*"))
    assert b"Quentin Marker" not in raw and b"Zebra-Title" not in raw and not (data / "originals" / a).exists()
    after = client.get(f"/api/assignments/{b}/report").json()["similarity"]
    assert after["removed_sources"] == 1 and after["matches"] == [] and after["matched_words"] == 0


def test_deleting_while_a_job_runs(client, monkeypatch):
    a = upload(client, ("essay.pdf", pdf_bytes(pages=3))).json()["id"]
    real = worker.ingest.pdf_page

    def deleting(data, index):
        if index == 1:
            client.delete(f"/api/assignments/{a}")
        return real(data, index)

    monkeypatch.setattr(worker.ingest, "pdf_page", deleting)
    with store.session() as db:
        worker.run_one(db)
        assert retention.traces(db, a) == []


def test_almost_full_disk_is_explained(client, monkeypatch):
    import shutil

    monkeypatch.setattr(shutil, "disk_usage", lambda p: shutil._ntuple_diskusage(10**12, 10**12, 10**6))
    r = upload(client, ("essay.pdf", pdf_bytes()))
    assert r.status_code == 422 and "storage" in r.json()["error"]


def test_one_failing_analysis_does_not_lose_the_others(client, work, monkeypatch):
    from inkdetect import analysis

    a = make(client, work)
    monkeypatch.setattr(analysis.writing, "analyse", lambda text: 1 / 0)
    report = finish(client, work, a)
    assert report["writing"]["error"] and report["similarity"]["total_words"] > 100 and report["ai"]["headline"]


def test_references_find_copied_text_and_can_be_deleted(client, work):
    s = client.post("/api/sources", json={"title": "Council page", "text": "Unrelated opening line about parks. " + ESSAY[:400]}).json()
    a = make(client, work)
    report = finish(client, work, a)
    assert report["similarity"]["matches"][0]["source_title"] == "Council page" and report["similarity"]["matches"][0]["type"] == "exact"
    client.delete(f"/api/sources/{s['id']}")
    with store.session() as db:
        assert retention.traces(db, "Council page") == []


def test_sentence_vectors_are_kept_refreshed_and_deleted(client, work):
    import pytest as _pytest

    from inkdetect.similarity import embed

    if not embed.available():
        _pytest.skip("model not installed")
    s = client.post("/api/sources", json={"title": "Notes", "text": ESSAY}).json()
    a = make(client, work)
    finish(client, work, a)
    with store.session() as db:
        assert db.execute("SELECT COUNT(*) FROM vectors WHERE owner_id = ?", (s["id"],)).fetchone()[0] == 1
    calls = []
    real = embed.embed
    embed.embed = lambda texts: calls.append(len(texts)) or real(texts)
    try:
        client.post(f"/api/assignments/{a}/analyse")
        work()
    finally:
        embed.embed = real
    assert len(calls) == 1  # only the assignment itself was measured again
    client.delete(f"/api/sources/{s['id']}")
    with store.session() as db:
        assert db.execute("SELECT COUNT(*) FROM vectors").fetchone()[0] == 0


def test_reference_files(client):
    ok = client.post("/api/sources/file", files={"file": ("notes.txt", ESSAY.encode())})
    assert ok.status_code == 201 and ok.json()["title"] == "notes"
    assert client.post("/api/sources/file", files={"file": ("notes.pdf", pdf_bytes())}).status_code == 201
    assert client.post("/api/sources/file", files={"file": ("x.txt", b"\x00\x01binary" * 50)}).status_code == 422
    assert client.post("/api/sources", json={"title": "Tiny", "text": "too short"}).status_code == 422


def test_checked_words_are_remembered(client, work, fake_reader):
    a = upload(client, ("1.png", picture("one"))).json()["id"]
    work()
    page = client.get(f"/api/assignments/{a}").json()["page_list"][0]
    assert page["checked"] == [] and any(w["u"] for w in page["reading"]["words"])
    assert client.put(f"/api/assignments/{a}/pages/{page['id']}/checked", json={"words": [3, 23, 3]}).json() == {"checked": 2}
    assert client.get(f"/api/assignments/{a}").json()["page_list"][0]["checked"] == [3, 23]


def test_settings_list_the_models_in_use(client, monkeypatch, tmp_path):
    from inkdetect import config

    monkeypatch.setattr(config, "MODELS", tmp_path)
    body = client.get("/api/settings").json()
    assert [m["installed"] for m in body["models"]] == [True, False, False, False]
    assert all(m["license"] and m["purpose"] for m in body["models"]) and body["storage"]["models"] == 0


def test_changing_the_question_marks_the_report_out_of_date(client, work):
    a = make(client, work)
    finish(client, work, a)
    assert client.get(f"/api/assignments/{a}/report").json()["stale"] is False
    client.patch(f"/api/assignments/{a}", json={"title": "New title"})
    assert client.get(f"/api/assignments/{a}/report").json()["stale"] is False
    client.patch(f"/api/assignments/{a}", json={"prompt": "Should the library open on Sundays?"})
    assert client.get(f"/api/assignments/{a}/report").json()["stale"] is True
    client.post(f"/api/assignments/{a}/analyse")
    work()
    assert client.get(f"/api/assignments/{a}").json()["report"]["stale"] is False


def test_pages_that_were_never_read_count_as_missing(client, work):
    a = upload(client, ("essay.pdf", pdf_bytes(pages=3))).json()["id"]
    work()
    with store.session() as db:  # as if reading had been cancelled before the last page
        db.execute("UPDATE pages SET method = 'pending', text = '', reading = NULL WHERE assignment_id = ? AND position = 2", (a,))
    finish(client, work, a)
    report = client.get(f"/api/assignments/{a}/report").json()
    assert report["transcription"]["failed_pages"] == 1
    assert report["ai"]["state"] == "INSUFFICIENT_EVIDENCE"


def test_deleted_text_leaves_the_database_files(client, work, data):
    phrase = b"my grandfather learned to use a computer"
    a = make(client, work)
    finish(client, work, a)
    stored = lambda: any(phrase in p.read_bytes() for p in data.rglob("*") if p.is_file())
    assert stored()
    client.delete(f"/api/assignments/{a}")
    with store.session() as db:
        retention.sweep(db)
    assert not stored()


def test_pages_can_be_reordered_and_removed(client, work, data, fake_reader):
    a = upload(client, *((f"{n}.png", picture(str(n))) for n in range(3))).json()["id"]
    work()
    url = f"/api/assignments/{a}"
    ids = [p["id"] for p in client.get(url).json()["page_list"]]
    assert client.put(f"{url}/order", json={"pages": ids[:2]}).status_code == 409
    before = client.get(url).json()["transcript_version"]
    assert client.put(f"{url}/order", json={"pages": ids}).json()["version"] == before
    assert client.put(f"{url}/order", json={"pages": ids[::-1]}).json()["version"] == before + 1
    assert [p["id"] for p in client.get(url).json()["page_list"]] == ids[::-1]

    files = lambda: len([p for p in (data / "originals" / a).iterdir()])
    assert files() == 6  # three uploads and three page views
    assert client.delete(f"{url}/pages/{ids[1]}").json()["version"] == before + 2
    body = client.get(url).json()
    assert [(p["id"], p["position"]) for p in body["page_list"]] == [(ids[2], 0), (ids[0], 1)] and files() == 4 and len(body["files"]) == 2
    client.delete(f"{url}/pages/{ids[2]}")
    assert client.delete(f"{url}/pages/{ids[0]}").status_code == 409
    assert client.delete(f"{url}/pages/nope").status_code == 404
