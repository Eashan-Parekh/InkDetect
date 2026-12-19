"""The real server and worker as separate processes, on a throwaway folder."""
import io
import json
import os
import signal
import socket
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import httpx
import pytest
from PIL import Image, ImageDraw, ImageFont
from conftest import ESSAY, pdf_bytes, wait_for

ROOT = Path(__file__).resolve().parents[2]


def children(pid: int) -> list[int]:
    out = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


class Server:
    def __init__(self, folder: Path, prefix=()):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.log = open(folder / "server.log", "ab")
        env = {**os.environ, "INKDETECT_DATA": str(folder / "var")}
        self.process = subprocess.Popen([*prefix, sys.executable, "-m", "uvicorn", "inkdetect.server:app", "--host", "127.0.0.1", "--port", str(self.port), "--log-level", "warning"], cwd=ROOT / "backend", env=env, stdout=self.log, stderr=self.log)
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{self.port}", headers={"x-inkdetect": "1"}, timeout=10)
        assert wait_for(self.up, 30), "server did not start"

    def up(self):
        try:
            return self.http.get("/api/health").json()["worker"]
        except httpx.HTTPError:
            return False

    def upload(self, name="essay.pdf", pages=1):
        return self.http.post("/api/assignments", files=[("files", (name, pdf_bytes(pages=pages)))]).json()["id"]

    def status(self, a):
        return self.http.get(f"/api/assignments/{a}").json()["status"]

    def stop(self):
        self.process.send_signal(signal.SIGTERM)
        self.process.wait(15)
        self.log.close()


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("INKDETECT_MODELS", str(tmp_path))  # no large models in the fast suite
    s = Server(tmp_path)
    s.folder = tmp_path
    yield s
    if s.process.poll() is None:
        s.stop()


def test_worker_crash_is_recovered_and_restart_keeps_everything(server):
    first = server.upload()
    assert wait_for(lambda: server.status(first) == "review", 30)

    # Kill the worker outright, as running out of memory would.
    (worker,) = children(server.process.pid)
    os.kill(worker, signal.SIGKILL)
    second = server.upload("second.pdf", pages=3)
    assert wait_for(lambda: server.status(second) == "review", 40)
    assert children(server.process.pid) != [worker]

    # Stop and start again: nothing is lost, and no worker is left behind.
    last = children(server.process.pid)
    server.stop()
    assert wait_for(lambda: all(subprocess.run(["kill", "-0", str(p)], capture_output=True).returncode for p in last), 10)
    again = Server(server.folder)
    try:
        page = again.http.get(f"/api/assignments/{first}").json()["page_list"][0]
        assert " ".join(page["text"].split()) == ESSAY and again.status(second) == "review"
    finally:
        again.stop()
    logs = (server.folder / "server.log").read_text() + (server.folder / "var" / "worker.log").read_text()
    assert "library" not in logs and "second.pdf" not in logs and "Traceback" not in logs


def test_worker_stops_when_the_server_is_killed(server):
    (worker,) = children(server.process.pid)
    server.process.kill()
    server.process.wait(5)
    assert wait_for(lambda: subprocess.run(["kill", "-0", str(worker)], capture_output=True).returncode != 0, 10)


def test_listens_on_this_mac_only_and_contacts_nobody(server):
    a = server.upload()
    assert wait_for(lambda: server.status(a) == "review", 30)
    body = server.http.get(f"/api/assignments/{a}").json()
    server.http.post(f"/api/assignments/{a}/confirm", json={"version": body["transcript_version"]})
    seen = set()
    end = time.time() + 60
    while time.time() < end and server.status(a) != "ready":
        for pid in [server.process.pid, *children(server.process.pid)]:
            out = subprocess.run(["lsof", "-nP", "-a", "-i", "-p", str(pid), "-Fn"], capture_output=True, text=True).stdout
            seen.update(line[1:] for line in out.splitlines() if line.startswith("n"))
        time.sleep(0.2)
    assert server.status(a) == "ready"
    assert seen and all(part.rsplit(":", 1)[0] == "127.0.0.1" for address in seen for part in address.split("->")), json.dumps(sorted(seen))


def test_works_without_any_installed_model_and_says_so(tmp_path, monkeypatch):
    """Apple Vision is part of macOS, so a page can still be read. Everything else must say what is missing."""
    empty = tmp_path / "models"
    empty.mkdir()
    monkeypatch.setenv("INKDETECT_MODELS", str(empty))
    page = Image.new("RGB", (1400, 900), "white")
    draw, font = ImageDraw.Draw(page), ImageFont.truetype("/System/Library/Fonts/Supplemental/Times New Roman.ttf", 40)
    for n, line in enumerate(textwrap.wrap(ESSAY, 64)):
        draw.text((90, 80 + 58 * n), line, fill="black", font=font)
    photo = io.BytesIO()
    page.save(photo, "PNG")
    s = Server(tmp_path)
    try:
        a = s.http.post("/api/assignments", files=[("files", ("page.png", photo.getvalue()))]).json()["id"]
        assert wait_for(lambda: s.status(a) in ("review", "failed"), 60)
        body = s.http.get(f"/api/assignments/{a}").json()
        quality = body["page_list"][0]["reading"]["quality"]
        assert (quality["readers"], quality["note"]) == ("one reader", "second_reader_missing")
        assert "library open on Sundays" in body["page_list"][0]["text"]
        s.http.post(f"/api/assignments/{a}/confirm", json={"version": body["transcript_version"]})
        assert wait_for(lambda: s.status(a) == "ready", 60)
        report = s.http.get(f"/api/assignments/{a}/report").json()
        assert "only one of the two readers" in report["said"]["transcription"]
        assert "not installed" in report["similarity"]["note"]
        assert report["ai"]["state"] == "INSUFFICIENT_EVIDENCE" and report["ai"]["technical"] is None
        assert not any(m["installed"] for m in s.http.get("/api/settings").json()["models"] if m["name"] != "Apple Vision")
    finally:
        s.stop()
