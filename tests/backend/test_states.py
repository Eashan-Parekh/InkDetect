"""Every route to a state, with the detector replaced by a fixed score."""
import itertools
import re
from pathlib import Path

import pytest
from conftest import ESSAY

from inkdetect.detection import assess
from inkdetect.states import HEADLINE, LABEL, REASON_TEXT, AIState, Reason



def level(wrong, passed, low=0.0, high=9.0, limited=True):
    return {"max_wrong": wrong, "passed": passed, "low": low, "high": high, "limited": limited, "fpr": 0.008, "fpr_ci": [0.005, 0.012], "tpr": 0.6, "tpr_ci": [0.5, 0.7]}


CAL = {
    "enabled": True, "version": "test", "detector": "stub", "window_words": 400,
    "lengths": [
        {"words": 50, "levels": [level(0.05, False), level(0.15, False)]},
        {"words": 100, "levels": [level(0.05, True, 1.0, 3.0), level(0.15, True, 1.5, 4.0)]},
        {"words": 250, "levels": [level(0.05, True, 0.5, 2.0, limited=False), level(0.15, False)]},
    ],
}
CLEAN = assess.Transcription("embedded", True)


def run(score, text=ESSAY, how=CLEAN, cal=CAL):
    return assess.assess(text, how, score=lambda parts: [score] * len(parts), cal=cal)


@pytest.mark.parametrize("score,state", [(3.0, AIState.INDICATORS_PRESENT), (2.99, AIState.INCONCLUSIVE), (1.0, AIState.INCONCLUSIVE), (0.99, AIState.NO_STRONG_INDICATORS), (-9, AIState.NO_STRONG_INDICATORS)])
def test_scores_map_to_states(score, state):
    result = run(score)
    assert result.state is state and result.technical["threshold"] == 3.0 and result.limited


def test_longer_text_uses_its_own_limits():
    result = run(2.0, " ".join([ESSAY] * 2))
    assert result.state is AIState.INDICATORS_PRESENT and not result.limited and result.technical["tested_length"] == 250


@pytest.mark.parametrize(
    "text,how,cal,reason",
    [
        ("Too short to say anything about.", CLEAN, CAL, Reason.TOO_SHORT),
        ("", CLEAN, CAL, Reason.TOO_SHORT),
        ("La biblioteca de nuestro pueblo debería abrir los domingos porque muchas familias trabajan. " * 12, CLEAN, CAL, Reason.NOT_ENGLISH),
        (ESSAY, assess.Transcription("ocr", False), CAL, Reason.UNCONFIRMED),
        (ESSAY, assess.Transcription("ocr", True, 0.16), CAL, Reason.POOR_TRANSCRIPTION),
        (ESSAY, assess.Transcription("ocr", True, 0.1, failed_pages=1), CAL, Reason.MISSING_PAGES),
        (ESSAY, CLEAN, {**CAL, "enabled": False}, Reason.SWITCHED_OFF),
        (ESSAY, CLEAN, {**CAL, "lengths": CAL["lengths"][:1]}, Reason.SWITCHED_OFF),
    ],
)
def test_anything_that_cannot_be_assessed_fairly_is_not_scored(text, how, cal, reason):
    result = run(99, text, how, cal)
    assert result.state is AIState.INSUFFICIENT_EVIDENCE and reason in result.reasons and result.technical is None
    assert result.as_dict()["reasons"][0]["text"]


def test_checking_or_correcting_words_resolves_them():
    from inkdetect.analysis import unresolved

    reading = {"words": [{"t": t, "u": u, "risk": r} for t, u, r in (("the", False, 0.02), ("hoarse", True, 0.5), ("ran", True, 0.3), ("home", False, 0.02))]}
    n, wrong, _ = unresolved("the hoarse ran home", reading, set())
    assert n == 2 and wrong == pytest.approx(0.84)
    n, wrong, _ = unresolved("the horse ran home", reading, set())   # corrected
    assert n == 1 and wrong == pytest.approx(0.34)
    n, wrong, _ = unresolved("the horse ran home", reading, {2})     # and the other one checked
    assert n == 0 and wrong == pytest.approx(0.04)
    assert unresolved("", reading, set()) == (0, 0, [])


def test_missing_words_count_against_the_text_until_they_are_dealt_with():
    from inkdetect.analysis import unresolved

    reading = {"words": [{"t": t, "u": False, "risk": 0.0} for t in ("the", "horse")], "missing": [{"t": "ran all the way home", "after": 1, "b": [0, 0, 1, 1]}]}
    assert unresolved("the horse", reading, set())[2] == [5]
    assert unresolved("the horse", reading, {2})[2] == []                       # the teacher looked and settled it
    assert unresolved("the horse ran all the way home", reading, set())[2] == []  # or typed the words in


def test_length_that_failed_its_gate_is_not_scored():
    cal = {**CAL, "lengths": [CAL["lengths"][1], {"words": 250, "levels": [level(0.05, False), level(0.15, False)]}]}
    assert run(99, " ".join([ESSAY] * 2), cal=cal).reasons == [Reason.OUTSIDE_TESTED]


def test_reading_quality_chooses_the_limits():
    scan = lambda wrong: assess.Transcription("ocr", True, wrong)
    assert run(3.5, how=scan(0.04)).state is AIState.INDICATORS_PRESENT     # judged by the limits for well-read text
    assert run(3.5, how=scan(0.10)).state is AIState.INCONCLUSIVE           # judged by the stricter ones
    assert run(3.5, " ".join([ESSAY] * 2), scan(0.04)).state is AIState.INDICATORS_PRESENT
    assert run(3.5, " ".join([ESSAY] * 2), scan(0.10)).reasons == [Reason.POOR_TRANSCRIPTION]  # failed its gate at this length


def test_detector_failure_is_not_a_result():
    def broken(parts):
        raise MemoryError

    result = assess.assess(ESSAY, CLEAN, score=broken, cal=CAL)
    assert result.state is AIState.INSUFFICIENT_EVIDENCE and result.reasons == [Reason.MODEL_FAILURE]
    assert assess.assess(ESSAY, CLEAN, score=lambda p: [float("nan")], cal=CAL).state is AIState.INSUFFICIENT_EVIDENCE


def test_required_wording_is_exact():
    assert HEADLINE == {
        AIState.INSUFFICIENT_EVIDENCE: "Not enough reliable evidence to assess.",
        AIState.NO_STRONG_INDICATORS: "No strong indicators found. This does not show that the work was written without AI.",
        AIState.INCONCLUSIVE: "Signals are mixed. No conclusion should be drawn.",
        AIState.INDICATORS_PRESENT: "Some patterns resemble AI-generated text. This is not proof. Review it alongside other evidence.",
    }
    assert set(REASON_TEXT) == set(Reason) and set(LABEL) == set(AIState)


def test_no_accusations_or_percentages_anywhere_the_teacher_can_read():
    root = Path(__file__).resolve().parents[2]
    files = [p for folder in ("backend/inkdetect", "frontend/src") for p in (root / folder).rglob("*") if p.suffix in (".py", ".ts", ".tsx")]
    banned = re.compile(r"\bcheat(ed|er|ing)?\b|\bguilty\b|\bplagiari[sz]ed\b|% (AI|human|likely)\b|\bAI[- ]written\b|\bproves\b|\bcaught\b(?! in testing)", re.I)
    found = [(p.name, m.group()) for p, text in ((p, p.read_text()) for p in files) for m in banned.finditer(text)]
    assert found == []


def test_windows_cover_the_whole_text():
    text = " ".join(f"word{i}" for i in range(1000))
    parts = assess.windows(text, 400)
    assert " ".join(parts).split() == text.split() and all(250 <= len(p.split()) <= 600 for p in parts)
    for n, size in itertools.product((1, 30, 399, 601, 2500), (400,)):
        assert sum(len(p.split()) for p in assess.windows(" ".join(["w"] * n), size)) == n


def test_the_limits_in_use_refuse_every_condition_that_failed():
    """The shipped calibration, not a made-up one: nothing that failed its gate may ever give a result."""
    cal = assess.calibration()
    assert cal["enabled"] and cal["newer_ai"]["n"] >= 30
    assert assess.limits_for(99, 0.0, cal) == (None, Reason.TOO_SHORT)
    tested = 0
    for band in cal["lengths"]:
        for lv in band["levels"]:
            limits, why = assess.limits_for(band["words"], lv["max_wrong"], cal)
            assert (limits is None) == (not lv["passed"]) and (limits or why), (band["words"], lv["max_wrong"])
            if lv["passed"]:
                assert lv["fpr"] <= 0.01 and lv["fpr_ci"][1] <= 0.02 and lv["tpr"] >= 0.5 and lv["low"] < lv["high"]
                assert lv["limited"] == (lv["tpr"] < 0.8)
            tested += 1
        assert assess.limits_for(band["words"], 0.16, cal)[0] is None
    assert tested >= 4
