"""Turns a transcript into one explicit AI-writing state.

The detector's score never leaves this module as a headline. Thresholds and the
conditions in which they hold come from `calibration.json`, written by
eval/detector_report.py from held-out human essays. If a condition did not
pass the accuracy gate there, the answer here is INSUFFICIENT_EVIDENCE.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

from ..states import HEADLINE, LABEL, REASON_TEXT, AIState, Reason
from ..text import looks_english, tokens

log = logging.getLogger("inkdetect.detection")


@dataclass
class Transcription:
    """What the assessment needs to know about how the text was obtained."""

    method: str                 # "embedded" | "ocr" | "typed"
    confirmed: bool
    expected_wrong: float = 0.0  # estimated share of words still wrong after review
    failed_pages: int = 0


@dataclass
class Assessment:
    state: AIState
    reasons: list[Reason] = field(default_factory=list)
    limited: bool = False        # assessed, but on the short side
    technical: dict | None = None

    def as_dict(self) -> dict:
        d = asdict(self)
        d["state"] = str(self.state)
        d["label"] = LABEL[self.state]
        d["headline"] = HEADLINE[self.state]
        d["reasons"] = [{"code": str(r), "text": REASON_TEXT[r]} for r in self.reasons]
        return d


@lru_cache(maxsize=1)
def calibration() -> dict:
    return json.loads(Path(__file__).with_name("calibration.json").read_text())


def insufficient(*reasons: Reason) -> Assessment:
    # No score is kept: a number beside "not assessed" would be read as a result.
    return Assessment(AIState.INSUFFICIENT_EVIDENCE, list(reasons))


def windows(text: str, size: int) -> list[str]:
    """Consecutive stretches of about `size` words covering the whole text."""
    toks = tokens(text)
    if len(toks) <= size * 1.5:
        return [text]
    count = max(1, round(len(toks) / size))
    edges = [round(i * len(toks) / count) for i in range(count + 1)]
    return [text[toks[a].start : toks[b - 1].end] for a, b in zip(edges, edges[1:])]


def limits_for(words: int, expected_wrong: float, cal: dict) -> tuple[dict | None, Reason | None]:
    """The decision limits measured for this length and reading quality, or why there are none.

    `cal["lengths"]` holds one entry per tested length. Each has `levels`, ordered by the
    share of wrongly read words they were tested with.
    """
    usable = [b for b in cal["lengths"] if any(v["passed"] for v in b["levels"])]
    if not cal.get("enabled") or not usable:
        return None, Reason.SWITCHED_OFF
    if words < usable[0]["words"]:
        return None, Reason.TOO_SHORT
    band = [b for b in cal["lengths"] if words >= b["words"]][-1]
    level = next((v for v in band["levels"] if expected_wrong <= v["max_wrong"]), None)
    if level is not None and level["passed"]:
        return {**level, "words": band["words"]}, None
    if any(v["passed"] for v in band["levels"]):
        return None, Reason.POOR_TRANSCRIPTION  # a cleaner transcript of this length could be assessed
    return None, Reason.OUTSIDE_TESTED


def assess(text: str, transcription: Transcription, score=None, cal: dict | None = None) -> Assessment:
    cal = cal or calibration()
    words = len(tokens(text))
    wrong = transcription.expected_wrong if transcription.method == "ocr" else 0.0
    band, problem = limits_for(words, wrong, cal)
    if problem is Reason.SWITCHED_OFF:
        return insufficient(problem)
    reasons = [problem] if problem is Reason.TOO_SHORT else []
    if not reasons and not looks_english(text):
        reasons.append(Reason.NOT_ENGLISH)
    if transcription.failed_pages:
        reasons.append(Reason.MISSING_PAGES)
    if transcription.method == "ocr" and not transcription.confirmed:
        reasons.append(Reason.UNCONFIRMED)
    elif problem in (Reason.POOR_TRANSCRIPTION, Reason.OUTSIDE_TESTED):
        reasons.append(problem)
    if reasons:
        return insufficient(*reasons)

    try:
        if score is None:
            from .model import logits as score
        parts = windows(text, cal["window_words"])
        values = [float(v) for v in score(parts)]
        if not values or any(v != v for v in values):
            raise RuntimeError("detector returned no value")
        value = sum(values) / len(values)
    except Exception as error:
        log.warning("detector failed: %s", type(error).__name__)
        return insufficient(Reason.MODEL_FAILURE)

    if value >= band["high"]:
        state = AIState.INDICATORS_PRESENT
    elif value >= band["low"]:
        state = AIState.INCONCLUSIVE
    else:
        state = AIState.NO_STRONG_INDICATORS
    technical = {
        "score": round(value, 3), "threshold": band["high"], "mixed_from": band["low"], "sections": len(values),
        "tested_length": band["words"], "tested_wrong_words": band["max_wrong"], "false_positive_rate": band["fpr"], "false_positive_interval": band["fpr_ci"],
        "catch_rate": band["tpr"], "catch_interval": band["tpr_ci"], "newer_ai": cal.get("newer_ai"), "detector": cal["detector"], "calibration": cal["version"],
    }
    return Assessment(state, limited=band["limited"], technical=technical)
