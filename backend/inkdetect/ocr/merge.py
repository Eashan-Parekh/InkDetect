"""Combine two independent readings of a page, word by word.

Apple Vision is the primary reading: it runs on every page and supplies the
positions. The second reader is a vision-language model that copes better with
joined-up handwriting, so its words are the ones shown. It may still quietly
"fix" a student's spelling. Every place where the readers differ is recorded on
that word, with the other reading, so the teacher can switch back.

`uncertain` comes from a small logistic model fitted on development pages
(eval/ocr_uncertainty.py). Neither engine's own confidence is trusted alone.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from .preprocess import _vocabulary
from .textmetrics import align, loose, normalise
from .vlm import VlmWord


@dataclass
class ReadWord:
    t: str                       # word shown
    b: list[float] | None        # box on the stored page image, 0-1
    row: int
    para: bool = False           # first word of a paragraph
    line: bool = False           # first word of a line
    src: str = "both"            # both | first | second
    alt: str | None = None       # the other reading, when it differs
    u: bool = False              # mark as uncertain
    risk: float = 0.0            # estimated chance that the word is wrong
    f: dict = field(default_factory=dict, repr=False)

    def as_dict(self) -> dict:
        d = asdict(self)
        d.pop("f")
        d["risk"] = round(d["risk"], 3)
        return d


@dataclass
class PrimaryWord:
    text: str
    raw: str | None      # the same place read without language correction
    box: list[float]
    row: int
    line: bool
    para: bool
    conf: float = 1.0


def known(word: str) -> bool:
    w = loose(word)
    v = _vocabulary()
    if not w:
        return True
    if any(c.isdigit() for c in w):
        return True
    parts = [w] if "-" not in w else [p for p in w.split("-") if p]
    return all(len(p) <= 2 or p in v or any(p.endswith(s) and (p[: -len(s)] in v or p[: -len(s)] + "e" in v) for s in ("s", "es", "ed", "ing", "ly", "er", "est", "'s", "n't", "'re", "'ll", "'ve", "'m", "'d")) for p in parts)


FEATURES = ("bias", "disagree", "distance", "only_second", "only_first", "low_prob", "unknown", "raw_differs", "short", "blurry", "page_disagreement", "near_miss", "edge", "slightly_low", "near_low", "near_disagree", "length", "digit", "symbol", "unknown_and_differs", "capital", "page_low")


def features(first: PrimaryWord | None, second: VlmWord | None, chosen: str, page: dict) -> dict:
    a, b = first.text if first else "", second.text if second else ""
    both = first is not None and second is not None
    differ = both and loose(a) != loose(b)
    distance = Levenshtein.normalized_distance(a.lower(), b.lower()) if both else 0.0
    prob = second.prob if second else 0.5
    return {
        "bias": 1.0,
        "disagree": float(differ),
        "distance": distance,
        "only_second": float(first is None),
        "only_first": float(second is None and page["has_second"]),
        "low_prob": min(4.0, -math.log(max(prob, 1e-4))) if second else 0.0,
        "unknown": float(not known(chosen)),
        "raw_differs": float(first is not None and first.raw is not None and loose(first.raw) != loose(a)),
        "short": float(len(loose(chosen)) <= 2),
        "blurry": float(page["sharpness"] < 120),
        "page_disagreement": page["disagreement"],
        # Same word to within a letter or two: the pattern left by a silent spelling fix.
        "near_miss": float(differ and distance <= 0.34 and not known(a) and known(b)),
        "edge": float(both and not differ and normalise(a) != normalise(b)),
    }


def add_context(words: list[ReadWord]) -> None:
    """Features that depend on the neighbours and on the page as a whole."""
    low = [w.f["low_prob"] for w in words]
    differ = [max(w.f["disagree"], w.f["only_second"]) for w in words]
    page_low = sum(low) / max(1, len(low))
    for i, w in enumerate(words):
        near = [k for k in (i - 2, i - 1, i + 1, i + 2) if 0 <= k < len(words)]
        key = loose(w.t)
        w.f.update(
            slightly_low=float(low[i] > 0.1), near_low=sum(low[k] for k in near) / max(1, len(near)), near_disagree=sum(differ[k] for k in near) / max(1, len(near)),
            length=min(len(key), 12) / 12, digit=float(any(c.isdigit() for c in key)), symbol=float(not key), unknown_and_differs=w.f["disagree"] * w.f["unknown"],
            capital=float(w.t[:1].isupper()), page_low=page_low,
        )


def judge(words: list[ReadWord], weights: dict, threshold: float) -> None:
    add_context(words)
    for w in words:
        w.risk = risk(w.f, weights)
        w.u = w.risk >= threshold


@lru_cache(maxsize=1)
def model() -> dict:
    return json.loads((Path(__file__).with_name("uncertainty.json")).read_text())


def risk(f: dict, weights: dict) -> float:
    z = sum(weights.get(k, 0.0) * v for k, v in f.items())
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def combine(primary: list[PrimaryWord], second: list[VlmWord] | None, sharpness: float, weights: dict | None = None, threshold: float | None = None, keep_first_only: bool = False) -> tuple[list[ReadWord], dict]:
    """Return the words to show and page-level measures."""
    if weights is None:
        fitted = model()
        weights, threshold = fitted["weights"]["two" if second is not None else "one"], fitted["threshold"]["two" if second is not None else "one"]
    if second is None:
        page = {"has_second": False, "sharpness": sharpness, "disagreement": 0.0}
        words = []
        for p in primary:
            f = features(p, None, p.text, page)
            words.append(_word(p.text, p.box, p.row, p.para, p.line, "first", p.raw if p.raw and loose(p.raw) != loose(p.text) else None, f))
        judge(words, weights, threshold)
        return words, page

    pairs = align([p.text for p in primary], [s.text for s in second])
    matched = [(i, j) for i, j in pairs if i is not None and j is not None]
    same = sum(loose(primary[i].text) == loose(second[j].text) for i, j in matched)
    page = {"has_second": True, "sharpness": sharpness, "disagreement": 1 - same / max(1, len(second), len(matched))}

    words, dropped, row = [], [], 0
    for i, j in pairs:
        p = primary[i] if i is not None else None
        s = second[j] if j is not None else None
        if p is not None:
            row = p.row
        if s is None:
            if keep_first_only:
                words.append(_word(p.text, p.box, row, p.para, p.line, "first", None, features(p, None, p.text, page)))
            else:
                dropped.append({"t": p.text, "b": p.box, "after": len(words) - 1})
            continue
        if p is None:
            words.append(_word(s.text, None, row, s.gap_before, s.line_start, "second", None, features(None, s, s.text, page)))
            continue
        chosen, source = choose(p, s)
        f = features(p, s, chosen, page)
        other = p.text if source == "second" else s.text
        words.append(_word(chosen, p.box, row, s.gap_before or p.para, s.line_start, "both" if loose(p.text) == loose(s.text) else source, other if normalise(other) != normalise(chosen) else None, f))
    page["first_only"] = dropped
    _settle_paragraphs(words)
    judge(words, weights, threshold)
    return words, page


def _settle_paragraphs(words: list[ReadWord]) -> None:
    """Vision can join the first two words of a paragraph. Its paragraph mark then sits on
    the second one, so move it back to the word that starts the line."""
    for i, w in enumerate(words):
        if not w.para or w.line:
            continue
        k = i
        while k > 0 and not words[k].line and words[k - 1].b is None:
            k -= 1
        if k < i and (words[k].line or k == 0):
            w.para, words[k].para = False, True


def choose(p: PrimaryWord, s: VlmWord) -> tuple[str, str]:
    """Show the second reader's word.

    On development pages this beat every mixed rule that was tried, and on pages
    with planted misspellings it kept 99.6% of them. Vision's language correction
    changed about one in ten.
    """
    return s.text, "both" if loose(p.text) == loose(s.text) else "second"


def _word(text, box, row, para, line, src, alt, f) -> ReadWord:
    return ReadWord(text, box, row, para, line, src, alt, f=f)


def to_text(words: list[ReadWord]) -> str:
    out = ""
    for w in words:
        out += w.t if not out else ("\n\n" if w.para else "\n" if w.line else " ") + w.t
    return out
