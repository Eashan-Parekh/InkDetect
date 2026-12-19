"""The whole app with the real models, offline: one test for each kind of input.

Run with `pytest -m models`. Needs the GPU to itself and takes a few minutes.
The server runs in a macOS sandbox that refuses every connection except to this Mac.
"""
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ESSAY, wait_for
from test_processes import Server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo  # noqa: E402

from inkdetect.ocr.textmetrics import cer, loose  # noqa: E402

pytestmark = [pytest.mark.models]
MISSPELLED = ("familys", "insted", "beleive")  # on the two demo pages
SANDBOX = ["sandbox-exec", "-p", '(version 1)(allow default)(deny network-outbound)(allow network-outbound (remote ip "localhost:*"))(allow network-outbound (remote unix-socket))']

@pytest.fixture(scope="module")
def server(tmp_path_factory):
    folder = tmp_path_factory.mktemp("full")
    s = Server(folder, prefix=SANDBOX)
    s.folder = folder
    yield s
    s.stop()


def run(server, *files):
    """Upload, read, confirm, analyse. Returns the assignment and its report."""
    a = server.http.post("/api/assignments", files=[("files", f) for f in files]).json()["id"]
    assert wait_for(lambda: server.status(a) in ("review", "failed"), 240)
    body = server.http.get(f"/api/assignments/{a}").json()
    assert body["status"] == "review", body
    for page in body["page_list"]:
        marked = [i for i, w in enumerate((page["reading"] or {"words": []})["words"]) if w["u"]]
        assert server.http.put(f"/api/assignments/{a}/pages/{page['id']}/checked", json={"words": marked}).status_code == 200
    assert server.http.post(f"/api/assignments/{a}/confirm", json={"version": body["transcript_version"]}).status_code == 200
    assert wait_for(lambda: server.status(a) == "ready", 240)
    return a, body, server.http.get(f"/api/assignments/{a}/report").json()


def text_of(body):
    return "\n".join(p["text"] for p in body["page_list"])


def test_the_sandbox_really_blocks_the_internet():
    probe = "import socket; socket.create_connection(('1.1.1.1', 443), 4)"
    result = subprocess.run([*SANDBOX, sys.executable, "-c", probe], capture_output=True, text=True)
    assert result.returncode != 0 and "not permitted" in result.stderr


KINDS = ["handwriting image", "printed scan", "text PDF", "scanned PDF", "multi-page set"]


@pytest.fixture(scope="module")
def inputs():
    made = demo.inputs()
    assert list(made) == KINDS
    return made


@pytest.mark.parametrize("kind", KINDS)
def test_complete_path(server, inputs, kind):
    files, method, truth = inputs[kind]
    a, body, report = run(server, *files)
    edits, total = cer(truth, text_of(body))
    assert {p["method"] for p in body["page_list"]} == {method} and len(body["page_list"]) == (2 if kind in ("scanned PDF", "multi-page set") else 1)
    assert edits / total <= 0.02, (edits, total)
    if kind == "multi-page set":  # the writer's own misspellings must be kept, or offered at that word
        offered = {loose(w["alt"]) for p in body["page_list"] for w in p["reading"]["words"] if w.get("alt")}
        assert all(w in text_of(body) or w in offered for w in MISSPELLED)
    assert report["ai"]["headline"] and not any(r["code"] == "model_failure" for r in report["ai"]["reasons"])
    assert (report["ai"]["technical"] is None) == (report["ai"]["state"] == "INSUFFICIENT_EVIDENCE")
    assert "error" not in report["similarity"] and "error" not in report["writing"]
    assert server.http.get(f"/api/assignments/{a}/report.pdf").content[:5] == b"%PDF-"

    # Deleting it leaves nothing behind, in the database or on disk.
    assert server.http.delete(f"/api/assignments/{a}").status_code == 200
    left = [p for p in (server.folder / "var").rglob("*") if p.is_file() and (a in str(p) or b"grandfather" in p.read_bytes())]
    assert left == []


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Known issue: the second reader turns 'insted' into 'instead' on this page. Trusting Apple Vision's spelling instead was right in only 8 of 177 such cases on development pages.")
def test_every_misspelling_survives_reading(server, inputs):
    files, _, _ = inputs["multi-page set"]
    a = server.http.post("/api/assignments", files=[("files", f) for f in files]).json()["id"]
    assert wait_for(lambda: server.status(a) in ("review", "failed"), 240)
    text = text_of(server.http.get(f"/api/assignments/{a}").json())
    if "grandfather" not in text:
        raise RuntimeError("the page was not read at all, which is a different failure")
    assert all(w in text for w in MISSPELLED)


def test_blank_page_is_never_scored(server):
    from PIL import Image

    a = server.http.post("/api/assignments", files=[("files", ("blank.jpg", demo.jpeg(Image.new("RGB", (1200, 1600), (250, 250, 248)))))]).json()["id"]
    assert wait_for(lambda: server.status(a) in ("review", "failed"), 120)
    body = server.http.get(f"/api/assignments/{a}").json()
    assert text_of(body).strip() == "" and server.http.post(f"/api/assignments/{a}/confirm", json={"version": body["transcript_version"]}).status_code == 409


def test_illegible_page_is_never_scored(server):
    """Writing that is far too blurred to read. Confirming it unchecked must not produce a result."""
    from PIL import ImageFilter

    page = demo.draw(ESSAY, demo.F + "Supplemental/Bradley Hand Bold.ttf", 30, 5).filter(ImageFilter.GaussianBlur(9))
    a = server.http.post("/api/assignments", files=[("files", ("blurred.jpg", demo.jpeg(page)))]).json()["id"]
    assert wait_for(lambda: server.status(a) in ("review", "failed"), 120)
    body = server.http.get(f"/api/assignments/{a}").json()
    if server.http.post(f"/api/assignments/{a}/confirm", json={"version": body["transcript_version"]}).status_code == 200:
        assert wait_for(lambda: server.status(a) == "ready", 120)
        ai = server.http.get(f"/api/assignments/{a}/report").json()["ai"]
        assert ai["state"] == "INSUFFICIENT_EVIDENCE" and ai["technical"] is None
    else:
        assert text_of(body).strip() == ""


def test_a_long_session_does_not_hoard_memory():
    import mlx.core as mx

    from inkdetect.detection import model

    for n in range(6):  # different lengths, so that buffers cannot simply be reused
        model.logits([" ".join([ESSAY] * 3)[: 400 + 350 * n + 10 * k] for k in range(8)])
    assert mx.get_cache_memory() <= model.CACHE_BYTES * 1.2 and mx.get_peak_memory() < 4e9
    model.unload()
