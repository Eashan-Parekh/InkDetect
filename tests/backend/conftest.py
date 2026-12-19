import io
import sys
import time

import pytest
from PIL import Image, ImageDraw, ImageFont

ESSAY = (
    "Our town should keep the library open on Sundays. Many families work on weekdays and only have time to visit at the weekend. "
    "Last winter my sister needed a quiet place to finish her history project, and the library was the only warm building near our street. "
    "Some people say that it costs too much money to pay the staff for another day. That is a fair worry, but the council could open for four hours "
    "instead of eight, and volunteers could help to put the books back on the shelves. A library is more than a room full of books. "
    "It is where my grandfather learned to use a computer and where I joined a chess club. If it stays closed on Sundays, the people who need it most will miss it."
)


@pytest.fixture
def data(tmp_path, monkeypatch):
    """A throwaway data folder. The detector gives a fixed score, so the fast tests need no model."""
    from inkdetect.detection import model

    monkeypatch.setattr(model, "logits", lambda texts, **_: [-5.0] * len(texts))
    monkeypatch.setenv("INKDETECT_DATA", str(tmp_path / "var"))
    from inkdetect import db

    db.init()
    return tmp_path / "var"


@pytest.fixture
def client(data):
    from fastapi.testclient import TestClient

    from inkdetect.server import create_app

    with TestClient(create_app(run_worker=False), base_url="http://127.0.0.1:8765", headers={"x-inkdetect": "1"}) as c:
        yield c


@pytest.fixture
def work(data):
    """Run every queued job in this process."""
    from inkdetect import db, worker

    def run():
        with db.session() as connection:
            while worker.run_one(connection):
                pass

    return run


@pytest.fixture
def fake_reader(monkeypatch):
    """Replace the models with a fixed reading, so these tests check the app and not the OCR."""
    from inkdetect.ocr import merge, pipeline

    def read_page(image, use_second=True, should_stop=None):
        words = [merge.ReadWord(w, [0.1, 0.1, 0.2, 0.12], 0, line=i == 0, u=i % 20 == 3, risk=0.4 if i % 20 == 3 else 0.02, alt="other" if i % 20 == 3 else None) for i, w in enumerate(ESSAY.split())]
        return pipeline.PageReading(merge.to_text(words), {"words": [w.as_dict() for w in words], "missing": [], "quality": pipeline.quality(words, None, 0.1, None, "two readers")}, "ocr"), image.convert("RGB")

    monkeypatch.setattr(pipeline, "read_page", read_page)


def picture(text="Hello", size=(900, 600), fmt="PNG", **save) -> bytes:
    image = Image.new("RGB", size, "white")
    ImageDraw.Draw(image).text((40, 40), text, fill="black", font=ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 34))
    out = io.BytesIO()
    image.save(out, fmt, **save)
    return out.getvalue()


def pdf_bytes(text=ESSAY, pages=1, password=None) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import simpleSplit
    from reportlab.pdfgen import canvas

    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=A4, encrypt=password)
    for _ in range(pages):
        y = 780
        for line in simpleSplit(text, "Helvetica", 12, 470):
            c.drawString(60, y, line)
            y -= 18
        c.showPage()
    c.save()
    return out.getvalue()


def upload(client, *files, **form):
    return client.post("/api/assignments", files=[("files", f) for f in files], data=form)


def wait_for(check, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        time.sleep(0.05)
    return False
