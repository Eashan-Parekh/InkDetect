"""Turn one page into words, positions and quality measures."""

from __future__ import annotations

import logging
import statistics
from dataclasses import dataclass

from PIL import Image

from . import geometry, merge, preprocess, vision, vlm
from .textmetrics import loose

log = logging.getLogger("inkdetect.ocr")
STEPS = preprocess.DEFAULT_STEPS
SECOND_READER = "paddleocr-vl"


@dataclass
class PageReading:
    text: str
    data: dict
    method: str  # pdf-text | ocr


def from_pdf_text(words: list[dict]) -> PageReading:
    """Use a PDF's embedded text. It is exact, so nothing is marked uncertain."""
    lines = [vision.Line(w["t"], tuple(w["b"]), 1.0, [vision.Word(w["t"], tuple(w["b"]))]) for w in words]
    rows = _rows_from_words(lines)
    breaks = geometry.paragraph_breaks(rows)
    out = []
    for r, (row, start) in enumerate(zip(rows, breaks)):
        for n, line in enumerate(row.lines):
            out.append(merge.ReadWord(line.text, list(line.box), r, para=start and n == 0, line=n == 0, src="embedded"))
    return PageReading(merge.to_text(out), {"words": [w.as_dict() for w in out], "quality": quality(out, None, 0, None, "embedded")}, "pdf-text")


def _rows_from_words(words):
    """Embedded words arrive in reading order; start a row when the line changes."""
    rows: list[geometry.Row] = []
    for w in words:
        if rows:
            last = rows[-1].lines[-1]
            middle = (w.box[1] + w.box[3]) / 2
            if last.box[1] <= middle <= last.box[3] and w.box[0] >= last.box[0]:
                rows[-1].lines.append(w)
                continue
        rows.append(geometry.Row([w]))
    return rows


def read_page(image: Image.Image, use_second: bool = True, should_stop=None) -> tuple[PageReading, Image.Image]:
    """Read a photo or scan. Returns the reading and the upright image it refers to."""
    original = preprocess.load_upright(image)
    prepared = preprocess.prepare(original, STEPS)
    fixed = vision.recognize(prepared.image, language_correction=True)
    raw = vision.recognize(prepared.image, language_correction=False)
    primary = primary_words(fixed, raw)

    second, note = None, None
    if use_second and vlm.available(SECOND_READER):
        try:
            second = vlm.transcribe(prepared.image, SECOND_READER, should_stop=should_stop)
        except Exception as error:  # keep the primary reading if the second reader fails
            log.warning("second reader failed: %s", type(error).__name__)
            note = "second_reader_failed"
    elif use_second:
        note = "second_reader_missing"
    if second is not None and not second and primary:
        second, note = None, "second_reader_empty"

    words, page = merge.combine(primary, second, prepared.sharpness)
    for w in words:
        if w.b:
            w.b = [round(v, 4) for v in geometry.map_box(w.b, prepared.to_original, prepared.image.size, prepared.original_size)]
    _fill_boxes(words)
    place = lambda box: [round(v, 4) for v in geometry.map_box(box, prepared.to_original, prepared.image.size, prepared.original_size)]
    missing = [{**m, "b": place(m["b"])} for m in possibly_missing(page.get("first_only", []))]
    data = {
        "words": [w.as_dict() for w in words],
        "missing": missing,
        "quality": quality(words, prepared, page["disagreement"], note, "two readers" if second is not None else "one reader"),
    }
    return PageReading(merge.to_text(words), data, "ocr"), original


def possibly_missing(dropped: list[dict]) -> list[dict]:
    """Stretches that only Vision saw. Adding them made the text worse in testing, so
    they are shown to the teacher as places to look at instead."""
    runs: list[list[dict]] = []
    for d in dropped:
        if runs and runs[-1][-1]["after"] == d["after"]:
            runs[-1].append(d)
        else:
            runs.append([d])
    out = []
    for run in runs:
        real = [d for d in run if len(loose(d["t"])) > 1 and merge.known(d["t"])]
        if len(run) >= 2 and len(real) >= 0.6 * len(run):
            boxes = [d["b"] for d in run]
            out.append({"t": " ".join(d["t"] for d in run), "after": run[0]["after"], "b": [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]})
    return out


def primary_words(fixed, raw) -> list[merge.PrimaryWord]:
    """Flatten Vision's rows, pairing each word with the uncorrected reading of the same place."""
    rows = geometry.reading_rows(fixed)
    breaks = geometry.paragraph_breaks(rows)
    raw_words = [w for line in raw for w in line.words]
    out = []
    for r, (row, start) in enumerate(zip(rows, breaks)):
        n = 0
        for line in row.lines:
            for w in line.words:
                out.append(merge.PrimaryWord(w.text, _same_place(w, raw_words), list(w.box), r, n == 0, start and n == 0, line.confidence))
                n += 1
    return out


def _same_place(word, others) -> str | None:
    best, text = 0.5, None
    x0, y0, x1, y1 = word.box
    area = max(1e-9, (x1 - x0) * (y1 - y0))
    for o in others:
        w = min(x1, o.box[2]) - max(x0, o.box[0])
        h = min(y1, o.box[3]) - max(y0, o.box[1])
        if w > 0 and h > 0:
            union = area + (o.box[2] - o.box[0]) * (o.box[3] - o.box[1]) - w * h
            if w * h / union > best:
                best, text = w * h / union, o.text
    return text


def _fill_boxes(words) -> None:
    """Give words found only by the second reader an approximate place, between neighbours."""
    for i, w in enumerate(words):
        if w.b:
            continue
        before = next((words[k].b for k in range(i - 1, max(-1, i - 6), -1) if words[k].b), None)
        after = next((words[k].b for k in range(i + 1, min(len(words), i + 6)) if words[k].b), None)
        if before and after and abs(before[1] - after[1]) < 0.6 * (before[3] - before[1]) and after[0] > before[2]:
            w.b = [before[2], min(before[1], after[1]), after[0], max(before[3], after[3])]


def quality(words, prepared, disagreement: float, note: str | None, readers: str) -> dict:
    total = len(words)
    uncertain = sum(w.u for w in words)
    expected = sum(w.risk for w in words)
    return {
        "words": total,
        "uncertain": uncertain,
        "uncertain_share": round(uncertain / total, 4) if total else 0.0,
        "expected_wrong_share": round(expected / total, 4) if total else 0.0,
        "from_second": sum(w.src == "second" for w in words),
        "disagreement": round(disagreement, 4),
        "sharpness": round(prepared.sharpness, 1) if prepared else None,
        "contrast": round(prepared.contrast, 3) if prepared else None,
        "rotated": prepared.rotation if prepared else 0,
        "applied": prepared.applied if prepared else [],
        "readers": readers,
        "note": note,
        "median_height": round(statistics.median([w.b[3] - w.b[1] for w in words if w.b]), 4) if any(w.b for w in words) else None,
    }


def suspicions(words: list[dict]) -> int:
    return sum(1 for w in words if w["u"] and loose(w["t"]))
