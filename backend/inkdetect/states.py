"""Result states. These are the only way an AI-writing outcome is expressed."""

from __future__ import annotations

from enum import StrEnum


class AIState(StrEnum):
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    NO_STRONG_INDICATORS = "NO_STRONG_INDICATORS"
    INCONCLUSIVE = "INCONCLUSIVE"
    INDICATORS_PRESENT = "INDICATORS_PRESENT"


# Required wording. The interface and the PDF both read it from here.
HEADLINE = {
    AIState.INSUFFICIENT_EVIDENCE: "Not enough reliable evidence to assess.",
    AIState.NO_STRONG_INDICATORS: "No strong indicators found. This does not show that the work was written without AI.",
    AIState.INCONCLUSIVE: "Signals are mixed. No conclusion should be drawn.",
    AIState.INDICATORS_PRESENT: "Some patterns resemble AI-generated text. This is not proof. Review it alongside other evidence.",
}
LABEL = {
    AIState.INSUFFICIENT_EVIDENCE: "Not assessed",
    AIState.NO_STRONG_INDICATORS: "No strong indicators",
    AIState.INCONCLUSIVE: "Mixed signals",
    AIState.INDICATORS_PRESENT: "Indicators present",
}


class Reason(StrEnum):
    """Why a text could not be fairly assessed."""

    SWITCHED_OFF = "switched_off"
    TOO_SHORT = "too_short"
    NOT_ENGLISH = "not_english"
    UNCONFIRMED = "unconfirmed"
    POOR_TRANSCRIPTION = "poor_transcription"
    MISSING_PAGES = "missing_pages"
    OUTSIDE_TESTED = "outside_tested"
    MODEL_FAILURE = "model_failure"


REASON_TEXT = {
    Reason.SWITCHED_OFF: "AI-writing indicators are switched off because the detector did not meet its accuracy limits in testing.",
    Reason.TOO_SHORT: "The text is shorter than the length at which the detector was shown to be reliable.",
    Reason.NOT_ENGLISH: "The text does not appear to be English, and the detector was only tested on English.",
    Reason.UNCONFIRMED: "The transcription has not been confirmed. Check it against the page first, because reading mistakes change the result.",
    Reason.POOR_TRANSCRIPTION: "Too much of the transcription is uncertain or missing to assess it fairly.",
    Reason.MISSING_PAGES: "At least one page could not be read, so the text is incomplete.",
    Reason.OUTSIDE_TESTED: "This kind of text falls outside the conditions in which the detector was shown to be reliable.",
    Reason.MODEL_FAILURE: "The detector could not run on this text.",
}


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AssignmentStatus(StrEnum):
    READING = "reading"          # OCR queued or running
    REVIEW = "review"            # transcript ready, waiting for the teacher
    ANALYSING = "analysing"
    READY = "ready"              # report available
    FAILED = "failed"
