"""The whole app with the real models, offline: one test for each kind of input.

Run with `pytest -m models`. Needs the GPU to itself and takes a few minutes.
The server runs in a macOS sandbox that refuses every connection except to this Mac.
"""
import io
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ESSAY, pdf_bytes, wait_for
from test_processes import Server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo  # noqa: E402

from inkdetect.ocr.textmetrics import cer  # noqa: E402

pytestmark = [pytest.mark.models]
SANDBOX = ["sandbox-exec", "-p", '(version 1)(allow default)(deny network-outbound)(allow network-outbound (remote ip "localhost:*"))(allow network-outbound (remote unix-socket))']
PRINT = "/System/Library/Fonts/Supplemental/Times New Roman.ttf"
HAND = demo.F + "Supplemental/Bradley Hand Bold.ttf"


def jpeg(image) -> bytes:
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88)
    return out.getvalue()


def scanned_pdf(images) -> bytes:
    out = io.BytesIO()
    images[0].save(out, "PDF", save_all=True, append_images=images[1:], resolution=180)
    return out.getvalue()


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


CASES = {
    "handwriting image": (lambda: [("page.jpg", jpeg(demo.draw(ESSAY, HAND, 44, 1)))], "ocr", 1),
    "printed scan": (lambda: [("scan.jpg", jpeg(demo.draw(ESSAY, PRINT, 40, 2, ruled=False)))], "ocr", 1),
    "text PDF": (lambda: [("essay.pdf", pdf_bytes())], "pdf-text", 1),
    "scanned PDF": (lambda: [("scan.pdf", scanned_pdf([demo.draw(ESSAY, PRINT, 40, 3, ruled=False)]))], "ocr", 1),
    "multi-page set": (lambda: [(f"{n}.jpg", jpeg(demo.draw(t, HAND, 44, n))) for n, t in enumerate((demo.LIBRARY_1, demo.LIBRARY_2))], "ocr", 2),
}


@pytest.mark.parametrize("kind", list(CASES))
def test_complete_path(server, kind):
    files, method, pages = CASES[kind]
    a, body, report = run(server, *files())
    wanted = ESSAY if pages == 1 else demo.LIBRARY_1 + " " + demo.LIBRARY_2
    edits, total = cer(wanted, text_of(body))
    assert [p["method"] for p in body["page_list"]] == [method] * pages
    assert edits / total <= 0.02, (edits, total)
    if pages == 2:  # the writer's own misspellings must survive
        assert all(w in text_of(body) for w in ("familys", "insted", "beleive"))
    assert report["ai"]["headline"] and not any(r["code"] == "model_failure" for r in report["ai"]["reasons"])
    assert (report["ai"]["technical"] is None) == (report["ai"]["state"] == "INSUFFICIENT_EVIDENCE")
    assert "error" not in report["similarity"] and "error" not in report["writing"]
    assert server.http.get(f"/api/assignments/{a}/report.pdf").content[:5] == b"%PDF-"

    # Deleting it leaves nothing behind, in the database or on disk.
    assert server.http.delete(f"/api/assignments/{a}").status_code == 200
    left = [p for p in (server.folder / "var").rglob("*") if p.is_file() and (a in str(p) or b"grandfather" in p.read_bytes())]
    assert left == []


def test_blank_page_is_never_scored(server):
    from PIL import Image

    a = server.http.post("/api/assignments", files=[("files", ("blank.jpg", jpeg(Image.new("RGB", (1200, 1600), (250, 250, 248)))))]).json()["id"]
    assert wait_for(lambda: server.status(a) in ("review", "failed"), 120)
    body = server.http.get(f"/api/assignments/{a}").json()
    assert text_of(body).strip() == "" and server.http.post(f"/api/assignments/{a}/confirm", json={"version": body["transcript_version"]}).status_code == 409


def test_a_long_session_does_not_hoard_memory():
    import mlx.core as mx

    from inkdetect.detection import model

    for n in range(6):  # different lengths, so that buffers cannot simply be reused
        model.logits([" ".join([ESSAY] * 3)[: 400 + 350 * n + 10 * k] for k in range(8)])
    assert mx.get_cache_memory() <= model.CACHE_BYTES * 1.2 and mx.get_peak_memory() < 4e9
    model.unload()
