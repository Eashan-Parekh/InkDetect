"""Demo data and a server for browser tests and design review. No student work is used.

  python tests/demo.py fixtures [page]  # read the demo pages with the real models (slow, run rarely)
  python tests/demo.py serve [port]     # start InkDetect on a throwaway folder filled with demo data
  python tests/demo.py live [port]      # the same with an empty folder and the real worker
  python tests/demo.py inputs FOLDER    # write one file of every kind a teacher might upload
"""
import io
import json
import os
import pathlib
import random
import shutil
import signal
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
FIXTURES = ROOT / "tests" / "fixtures"
F = "/System/Library/Fonts/"

LIBRARY_1 = """Our town should keep the library open on Sundays. Many familys work on weekdays and only have time to visit at the weekend. Last winter my sister needed a quiet place to finish her history project, and the library was the only warm building near our street. She sat by the window for three hours and got it done.

Some people say that it costs too much money to pay the staff for another day. That is a fair worry, but the council could open for four hours insted of eight, and volunteers could help to put the books back on the shelves."""
LIBRARY_2 = """A library is more than a room full of books. It is where my grandfather learned to use a computer, and where I joined a chess club. If it stays closed on Sundays, the people who need it most will miss it. Public libraries give everyone free access to information, whatever their age or income. I beleive that is worth paying for."""
LETTER = """I think the library should open on Sundays, and I would give up a morning a month to help. My mum works six days a week. Sunday is the only day we could go together, and right now the doors are locked when we walk past.

Public libraries give everyone free access to information, whatever their age or income. Last winter my cousin needed a quiet place to finish his history project, and the library was the only warm building near our street.

The council says it cannot afford it. Maybe it could try four Sundays and count who comes. If nobody turns up, then I was wrong and you can stop. If it is full, you will know what to do. Please come and see the bus shelter by the library on a wet Sunday. It has more readers in it than you would think."""
REFERENCE = """Why libraries matter. Public libraries give everyone free access to information, whatever their age or income. They lend books, run classes and offer a safe place to study. In many towns they are the last public building that asks nothing of its visitors. Councils that cut opening hours often find that the people who need it most will miss it, because they have no other place to go."""
PHONES = """Phones should stay in lockers during lessons. When my class tried this for a month, we finished more work and argued less. The first week was hard because everyone kept reaching for a pocket that was empty.

I know some parents want to reach their children quickly. The office has a phone, and it worked for that purpose long before any of us were born. A message to the office arrives just as fast.

At lunch the rule should end. People use their phones to call home, to check the bus and to relax, and that is fine. A rule is easier to follow when it has an edge. Students already know how to put a thing away when the reason makes sense to them. They do it in exams, in the theatre and at dinner.

The goal is not to punish anyone. It is to give every lesson a fair chance, and to let the person sitting next to you think without a screen lighting up beside them."""


def draw(text: str, font: str, size: int, seed: int, ruled: bool = True):
    """A page of writing on ruled paper, photographed slightly unevenly."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    rng, face, step = random.Random(seed), ImageFont.truetype(font, size), int(size * 1.75)
    image = Image.new("RGB", (1500, 2000), (250, 250, 246))
    d = ImageDraw.Draw(image)
    if ruled:
        for y in range(230, 1960, step):
            d.line((0, y, 1500, y), fill=(196, 209, 226), width=2)
        d.line((170, 0, 170, 2000), fill=(226, 170, 170), width=2)
    y = 230 - int(size * 1.08)
    for paragraph in text.split("\n\n"):
        line, first = "", True
        for word in paragraph.split() + [None]:
            if word is None or d.textlength(f"{line} {word}", face) > (1140 if first else 1200):
                d.text((200 + (60 if first else 0) + rng.randint(-3, 3), y + rng.randint(-2, 2)), line, font=face, fill=(32, 42, 84))
                y, line, first = y + step, word or "", False
            else:
                line = f"{line} {word}".strip()
    a = np.array(image).astype(float)
    h, w = a.shape[:2]
    light = 0.80 + 0.22 * np.exp(-(((np.linspace(0, 1, w)[None] - 0.6) ** 2) + ((np.linspace(0, 1, h)[:, None] - 0.35) ** 2)) * 2.2)
    a = cv2.GaussianBlur(a * light[..., None] + np.random.default_rng(seed).normal(0, 3, a.shape), (0, 0), 0.8)
    a = cv2.warpAffine(a, cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-0.9, 0.9), 1.0), (w, h), borderValue=(226, 224, 218))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def jpeg(image) -> bytes:
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88)
    return out.getvalue()


def inputs() -> dict:
    """Every kind of upload: name -> (files, how its pages should be read, the true text)."""
    sys.path.insert(0, str(ROOT / "tests" / "backend"))
    from conftest import ESSAY, pdf_bytes

    hand, printed = F + "Supplemental/Bradley Hand Bold.ttf", F + "Supplemental/Times New Roman.ttf"
    scan = io.BytesIO()
    pages = [draw(t, printed, 40, n, ruled=False) for n, t in ((3, ESSAY), (4, LETTER))]
    pages[0].save(scan, "PDF", save_all=True, append_images=pages[1:], resolution=180)
    return {
        "handwriting image": ([("handwriting.jpg", jpeg(draw(ESSAY, hand, 44, 1)))], "ocr", ESSAY),
        "printed scan": ([("printed.jpg", jpeg(draw(ESSAY, printed, 40, 2, ruled=False)))], "ocr", ESSAY),
        "text PDF": ([("text.pdf", pdf_bytes())], "pdf-text", ESSAY),
        "scanned PDF": ([("scanned.pdf", scan.getvalue())], "ocr", ESSAY + " " + LETTER),
        "multi-page set": ([(f"page{n}.jpg", jpeg(draw(t, hand, 44, n))) for n, t in enumerate((LIBRARY_1, LIBRARY_2), 1)], "ocr", LIBRARY_1 + " " + LIBRARY_2),
    }


PAGES = {
    "library-1": (LIBRARY_1, F + "Supplemental/Bradley Hand Bold.ttf", 44, 1),
    "library-2": (LIBRARY_2, F + "Supplemental/Bradley Hand Bold.ttf", 44, 2),
    "letter-1": (LETTER, F + "Supplemental/Bradley Hand Bold.ttf", 40, 4),
    "phones-1": (PHONES, F + "Noteworthy.ttc", 36, 3),
}


def doubt(data: dict) -> dict:
    """Handwriting fonts are read almost without mistakes. Real handwriting is not, so this
    makes the demo reading as doubtful as real pages: wrong words, other readings, a word
    with no known place, and a stretch only one reader saw."""
    words = data["reading"]["words"]
    swaps = {"familys": "families", "insted": "instead", "quiet": "quite", "window": "widow", "worry,": "wary,", "shelves.": "shelters.", "grandfather": "grandfathers", "chess": "chest", "beleive": "believe"}
    n = 0
    for w in words:
        if w["t"] in swaps or w["alt"] in swaps:
            w["alt"] = w["t"] if w["t"] in swaps else w["alt"]
            w["t"] = swaps[w["alt"]]
            w.update(u=True, risk=0.45, src="second")
        elif len(w["t"]) > 5 and (n := n + 1) % 3 == 0:
            w.update(u=True, risk=0.2)
    words[-3]["b"] = None
    words[-3].update(u=True, risk=0.3)
    after = len(words) // 2
    b = next(w["b"] for w in words[after:] if w["b"])
    data["reading"]["missing"] = [{"t": "every week", "after": after, "b": [b[0], b[1], min(1, b[2] + 0.1), b[3]]}]
    q = data["reading"]["quality"]
    q["uncertain"] = sum(w["u"] for w in words)
    q["uncertain_share"] = round(q["uncertain"] / len(words), 4)
    q["expected_wrong_share"] = round(sum(w["risk"] for w in words) / len(words), 4)
    text = ""
    for w in words:
        text += ("" if not text else "\n\n" if w["para"] else "\n" if w["line"] else " ") + w["t"]
    data["text"] = text
    return data


def fixtures(second: bool = True, only: str | None = None) -> None:
    from inkdetect.ocr import pipeline

    FIXTURES.mkdir(exist_ok=True)
    for name, spec in PAGES.items():
        if only and name != only:
            continue
        reading, upright = pipeline.read_page(draw(*spec), use_second=second)
        view = upright.convert("RGB")
        view.thumbnail((1500, 1500))
        view.save(FIXTURES / f"{name}.jpg", quality=80)
        (FIXTURES / f"{name}.json").write_text(json.dumps({"text": reading.text, "reading": reading.data}))
        print(name, reading.data["quality"]["words"], "words,", reading.data["quality"]["uncertain"], "marked")


def seed() -> dict:
    """Fill the current data folder. Returns the ids by name."""
    from inkdetect import analysis, retention
    from inkdetect import db as store
    from inkdetect.detection import assess, model
    from inkdetect.states import AIState, Reason

    model.logits = lambda texts, **_: [-5.0] * len(texts)  # every result is set below, so no model is needed
    store.init()
    ids, at = {}, store.now()

    def add(db, name, title, student, pages, status, age_hours, prompt="", confirmed=False):
        a = ids[name] = store.new_id()
        created = at - age_hours * 3600
        db.execute("INSERT INTO assignments (id, title, student, prompt, status, created_at, updated_at, originals_due_at, confirmed_version) VALUES (?,?,?,?,?,?,?,?,?)", (a, title, student, prompt, status, created, created + 400, created + 7 * 86400, 1 if confirmed else None))
        folder = retention.assignment_dir(a)
        folder.mkdir(parents=True, exist_ok=True)
        for n, page in enumerate(pages):
            p, f = store.new_id(), store.new_id()
            db.execute("INSERT INTO files VALUES (?,?,?,?,?,?,?)", (f, a, n, f"{f}.jpg", f"page {n + 1}.jpg", "image", 240_000))
            if page == "failed":
                db.execute("INSERT INTO pages (id, assignment_id, position, file_id, method, error) VALUES (?,?,?,?,'failed','This page could not be read.')", (p, a, n, f))
            elif page == "pending":
                db.execute("INSERT INTO pages (id, assignment_id, position, file_id) VALUES (?,?,?,?)", (p, a, n, f))
            elif page.startswith("text:"):
                db.execute("INSERT INTO pages (id, assignment_id, position, file_id, method, text, read_text) VALUES (?,?,?,?,'typed',?,?)", (p, a, n, f, page[5:], page[5:]))
            else:
                data = json.loads((FIXTURES / f"{page}.json").read_text())
                if status == "review":
                    data = doubt(data)
                shutil.copy(FIXTURES / f"{page}.jpg", folder / f"{p}.jpg")
                db.execute("INSERT INTO pages (id, assignment_id, position, file_id, method, image_name, width, height, text, read_text, reading) VALUES (?,?,?,?,'ocr',?,1125,1500,?,?,?)", (p, a, n, f, f"{p}.jpg", data["text"], data["text"], json.dumps(data["reading"])))
        return a

    # The measured figures for this length, so the demo shows what a teacher would really see.
    cal = assess.calibration(); band = cal["lengths"][0]["levels"][0]
    technical = {"score": band["high"] + 0.6, "threshold": band["high"], "mixed_from": band["low"], "sections": 1, "tested_length": cal["lengths"][0]["words"], "tested_wrong_words": band["max_wrong"], "false_positive_rate": band["fpr"], "false_positive_interval": band["fpr_ci"], "catch_rate": band["tpr"], "catch_interval": band["tpr_ci"], "newer_ai": cal["newer_ai"], "detector": cal["detector"], "calibration": cal["version"]}
    results = {
        "present": assess.Assessment(AIState.INDICATORS_PRESENT, limited=True, technical=technical),
        "mixed": assess.Assessment(AIState.INCONCLUSIVE, limited=True, technical={**technical, "score": band["low"] + 1.2}),
        "none": assess.Assessment(AIState.NO_STRONG_INDICATORS, limited=True, technical={**technical, "score": -3.1}),
        "short": assess.insufficient(Reason.TOO_SHORT, Reason.MISSING_PAGES),
    }
    with store.session() as db:
        store.set_setting(db, "retention_days", 7)
        for title, text in (("Why libraries matter (council web page)", REFERENCE), ("Class handout: persuasive writing", "State your position first. Give two reasons and support each with an example. Answer one objection fairly. End by telling your reader what you want to happen next.")):
            db.execute("INSERT INTO sources VALUES (?,?,?,?,?)", (store.new_id(), title, text, len(text.split()), at - 90_000))
        question = "Should the town library open on Sundays? Write to the council and support your view with reasons."
        add(db, "review", "Library letter", "Student 14", ["library-1", "library-2"], "review", 1.2, question)
        add(db, "reading", "Phones in class", "Student 3", ["pending"] * 4, "reading", 0.1)
        db.execute("INSERT INTO jobs (id, assignment_id, kind, status, stage, progress, created_at, updated_at) VALUES (?,?,'read','running','Reading page 2 of 4',0.31,?,?)", (store.new_id(), ids["reading"], at, at))
        add(db, "queued", "Volcano report", "Student 8", ["pending"], "reading", 0.05)
        db.execute("INSERT INTO jobs (id, assignment_id, kind, status, created_at, updated_at) VALUES (?,?,'read','queued',?,?)", (store.new_id(), ids["queued"], at + 1, at + 1))
        add(db, "failed", "Photo from the bus", "", ["failed"], "failed", 5)
        db.execute("INSERT INTO jobs (id, assignment_id, kind, status, error, created_at, updated_at) VALUES (?,?,'read','failed','None of the pages could be read. Check that the photos are clear and the right way up.',?,?)", (store.new_id(), ids["failed"], at - 18000, at - 18000))
        add(db, "present", "Library letter", "Student 9", ["letter-1"], "ready", 26, question, True)
        add(db, "mixed", "Phones in class", "Student 21", ["phones-1"], "ready", 30, "", True)
        add(db, "none", "Phones in class, second draft", "Student 5 with a much longer name than usual", ["phones-1"], "ready", 52, "", True)
        add(db, "short", "Exit ticket", "Student 17", ["text:Today I learned that volcanoes form where plates meet. I still want to know why some of them stay quiet for so long.", "failed"], "ready", 200, "", True)
        db.execute("UPDATE assignments SET originals_deleted_at = ? WHERE id = ?", (at - 30 * 3600, ids["short"]))
        for name in results:
            analysis.build_report(db, ids[name])
            ai = results[name].as_dict()
            db.execute("UPDATE reports SET ai_state = ?, ai = ? WHERE assignment_id = ?", (ai["state"], json.dumps(ai), ids[name]))
    return ids


def serve(port: int, live: bool = False) -> None:
    folder = tempfile.mkdtemp(prefix="inkdetect-demo-")
    os.environ["INKDETECT_DATA"] = folder
    import uvicorn

    from inkdetect.server import create_app

    # uvicorn repeats the signal after shutting down; turn that into a normal exit so the folder is removed.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    if not live:
        (pathlib.Path(folder) / "ids.json").write_text(json.dumps(seed()))
    app = create_app(run_worker=live)
    if not live:
        # The demo shows work in progress without doing any.
        app.state.supervisor.alive, app.state.supervisor.stop = lambda: True, lambda: None
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1] == "fixtures":
        names = [a for a in sys.argv[2:] if not a.startswith("--")]
        fixtures(second="--first-only" not in sys.argv, only=names[0] if names else None)
    elif sys.argv[1] == "inputs":
        listed = {}
        for kind, (files, _, _) in inputs().items():
            for name, data in files:
                (pathlib.Path(sys.argv[2]) / name).write_bytes(data)
            listed[kind] = [name for name, _ in files]
        print(json.dumps(listed))
    else:
        serve(int(sys.argv[2]) if len(sys.argv) > 2 else 8799, live=sys.argv[1] == "live")
