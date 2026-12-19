"""Turns a transcript into one explicit AI-writing state.

The detector's score never leaves this module as a headline. Thresholds and the
conditions in which they hold come from `calibration.json`, written by
eval/detector_calibrate.py from held-out human essays. If a condition did not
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
    uncertain_share: float = 0.0
    failed_pages: int = 0
    handwritten: bool = False   # second reading needed for most words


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


def bucket(words: int, cal: dict) -> dict | None:
    """The longest tested length that this text reaches."""
    passed = [b for b in cal["lengths"] if words >= b["words"]]
    return passed[-1] if passed else None


def assess(text: str, transcription: Transcription, score=None, cal: dict | None = None) -> Assessment:
    cal = cal or calibration()
    words = len(tokens(text))
    if not cal.get("enabled"):
        return insufficient(Reason.SWITCHED_OFF)
    reasons = []
    usable = [b for b in cal["lengths"] if b["passed"]]
    if not usable:
        return insufficient(Reason.SWITCHED_OFF)
    if words < usable[0]["words"]:
        reasons.append(Reason.TOO_SHORT)
    elif not looks_english(text):
        reasons.append(Reason.NOT_ENGLISH)
    if transcription.failed_pages:
        reasons.append(Reason.MISSING_PAGES)
    if transcription.method == "ocr":
        rule = cal["transcription"]
        if not transcription.confirmed:
            reasons.append(Reason.UNCONFIRMED)
        elif transcription.uncertain_share > rule["max_uncertain_share"]:
            reasons.append(Reason.POOR_TRANSCRIPTION)
    if reasons:
        return insufficient(*reasons)
    band = bucket(words, cal)
    if band is None or not band["passed"]:
        return insufficient(Reason.OUTSIDE_TESTED)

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
        "tested_length": band["words"], "false_positive_rate": band["fpr"], "false_positive_interval": band["fpr_ci"],
        "catch_rate": band["tpr"], "catch_interval": band["tpr_ci"], "detector": cal["detector"], "calibration": cal["version"],
    }
    return Assessment(state, limited=words < cal["limited_below_words"], technical=technical)
