import io

import pytest
from conftest import ESSAY
from pypdf import PdfReader

from inkdetect.report import pdf
from inkdetect.states import HEADLINE, LABEL, REASON_TEXT, AIState, Reason
from inkdetect.writing.stats import analyse


def report(state=AIState.INSUFFICIENT_EVIDENCE, text=ESSAY, title="Libraries", **changes):
    scored = state is not AIState.INSUFFICIENT_EVIDENCE
    technical = {"score": 2.31, "threshold": 2.0, "mixed_from": 1.0, "tested_length": 100, "false_positive_rate": 0.006, "false_positive_interval": [0.004, 0.009], "catch_rate": 0.71, "catch_interval": [0.64, 0.77], "newer_ai": {"n": 30, "found": 6, "ci": [0.1, 0.37]}}
    match = {"type": "exact", "start": 0, "end": 60, "source_id": "x", "source_title": "Council <page>", "source_kind": "reference", "words": 14, "score": 1.0, "discounted": None, "excerpt": text[:60], "source_excerpt": text[:60]}
    base = {
        "assignment": {"title": title, "student": "Student A", "pages": 1}, "created_at": 1.8e9, "stale": False, "text": text,
        "versions": {"app": "1.0.0", "pipeline": "p", "similarity": "s", "writing": "w", "detector": "d", "calibration": "c"},
        "ai": {"state": str(state), "label": LABEL[state], "headline": HEADLINE[state], "reasons": [] if scored else [{"code": "too_short", "text": REASON_TEXT[Reason.TOO_SHORT]}], "limited": False, "technical": technical if scored else None},
        "similarity": {"matches": [match], "searched": {"reference": 1, "assignment": 0, "internet": False}, "matched_words": 14, "total_words": 130},
        "writing": analyse(text), "transcription": {"method": "ocr", "confirmed": True, "words_read": 133, "uncertain": 6, "failed_pages": 0}, "accuracy": {"handwriting_note": "In testing, some characters were read wrongly."},
    }
    return {**base, **changes}


def words(data: bytes) -> str:
    return " ".join(" ".join(p.extract_text() for p in PdfReader(io.BytesIO(data)).pages).split())


@pytest.mark.parametrize("state", list(AIState))
def test_every_state_prints_its_exact_wording(state):
    out = words(pdf.render(report(state)))
    assert HEADLINE[state] in out and "Not proof of misconduct" in out and "Similarity, not confirmed plagiarism" in out and "The internet was not searched" in out
    assert ("Detector score" in out) == (state is not AIState.INSUFFICIENT_EVIDENCE)


def test_student_text_cannot_inject_markup():
    nasty = '<b>bold</b> & <img src="file:///etc/passwd"/> </para> {{x}} ' + ESSAY
    out = words(pdf.render(report(text=nasty, title="<script>alert(1)</script>")))
    assert "<script>alert(1)</script>" in out and "</para>" in out


def test_other_alphabets_and_long_texts():
    data = pdf.render(report(text=(ESSAY + " \u5b66\u6821 \u0448\u043a\u043e\u043b\u0430 caf\u00e9 \U0001f600\n\n") * 60))
    assert len(PdfReader(io.BytesIO(data)).pages) > 8 and "caf\u00e9" in words(data)


def test_out_of_date_report_says_so():
    assert "text has changed since this report" in words(pdf.render(report(stale=True)))


def test_failed_parts_are_explained():
    out = words(pdf.render(report(writing={"error": "Writing analysis could not run on this text.", "items": [], "hidden": []})))
    assert "Writing analysis could not run" in out


def test_transcription_comes_first_and_limits_and_next_steps_are_printed():
    out = words(pdf.render(report(AIState.INDICATORS_PRESENT)))
    order = [out.index(x) for x in ("words were read from images", "Some patterns resemble AI-generated text. This is not proof.", "Limitations", "Fair next steps", "Text that was analyzed")]
    assert order == sorted(order)
    assert "Talk with the student" in out and "In testing, some characters were read wrongly." in out and "about 6 in 1,000" in out


def test_wording_for_each_situation():
    from inkdetect.report import wording

    r = report()
    quiet = {"matches": [], "searched": {"reference": 1, "assignment": 1, "internet": False}}
    typed = {"method": "embedded", "confirmed": False, "words_read": 0, "uncertain": 0, "failed_pages": 0}
    said = wording.summary(r["ai"], quiet, r["writing"], typed, {})
    assert wording.transcription_line({**typed, "method": "typed"}).startswith("This text was typed in by hand")
    assert said["overall"] == "AI-writing indicators could not be assessed, and no similar passages were found on this Mac."
    present = report(AIState.INDICATORS_PRESENT)
    assert wording.overall_line(present["ai"], present["similarity"], typed) == "Some patterns resemble AI-generated text, which is not proof, and 1 passage resembles other documents on this Mac."
    assert "treat this as a first look" in wording.overall_line(r["ai"], quiet, {"method": "ocr", "confirmed": False, "failed_pages": 0})
    assert said["searched"] == "Compared with 1 reference and 1 other assignment on this Mac. The internet was not searched."
    assert len(said["next_steps"]) == 1 and said["next_steps"][0].startswith("Nothing in this report")
    open_words = {**r["transcription"], "unchecked": 1}
    assert "1 of the marked words was never checked." in wording.transcription_line(open_words)
    assert wording.next_steps(r["ai"], quiet, open_words)[0].startswith("Check the highlighted words")


def test_finding_nothing_is_never_presented_as_proof_of_a_human_writer():
    none = words(pdf.render(report(AIState.NO_STRONG_INDICATORS)))
    assert "This does not show that the work was written without AI." in none
    for state in (AIState.NO_STRONG_INDICATORS, AIState.INCONCLUSIVE, AIState.INDICATORS_PRESENT):
        assert "In a small test with essays by a newer AI model, 6 of 30 were found." in words(pdf.render(report(state)))
    nothing = words(pdf.render(report(AIState.INSUFFICIENT_EVIDENCE)))
    assert "were found" not in nothing


def test_similar_meaning_matches_come_with_their_error_rate():
    r = report()
    assert "about 9 in 100 student essays" not in words(pdf.render(r))
    r["similarity"]["matches"][0]["type"] = "meaning"
    assert "about 9 in 100 student essays" in words(pdf.render(r))


def test_an_indicator_comes_with_how_often_it_would_be_wrong():
    # 6 in 1,000 students marked, 6 of 30 newer AI essays found, 1 in 50 using AI: 0.0059 / (0.0059 + 0.004) is about 6 in 10.
    said = "about 6 in 10 essays marked this way would still be a student's own work"
    assert said in words(pdf.render(report(AIState.INDICATORS_PRESENT)))
    assert said not in words(pdf.render(report(AIState.INCONCLUSIVE)))


def test_unreadable_pages_are_mentioned_for_every_kind_of_text():
    from inkdetect.report import wording

    for method in ("embedded", "typed"):
        t = {"method": method, "confirmed": False, "words_read": 0, "uncertain": 0, "failed_pages": 1}
        assert wording.transcription_line(t).endswith("1 page could not be read.")
