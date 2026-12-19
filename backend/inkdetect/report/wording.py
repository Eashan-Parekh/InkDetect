"""Every sentence the report uses, shared by the screen and the PDF so they cannot differ."""

from __future__ import annotations


def count(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def per_thousand(rate: float) -> str:
    return f"about {round(rate * 1000)} in 1,000"


OVERALL = {
    "INSUFFICIENT_EVIDENCE": "AI-writing indicators could not be assessed",
    "NO_STRONG_INDICATORS": "No strong AI-writing indicators were found",
    "INCONCLUSIVE": "The AI-writing signals are mixed",
    "INDICATORS_PRESENT": "Some patterns resemble AI-generated text, which is not proof",
}


REVIEW = "Everything here is an indicator for a person to review. Nothing in this report shows that a student did anything wrong."


def overall_line(ai: dict, s: dict, t: dict) -> str:
    """The report in a sentence or two. Words only: the findings are never combined into a score."""
    n = sum(not m["discounted"] for m in s["matches"])
    if s.get("error"):
        similar = "similarity could not be checked"
    else:
        similar = f"{count(n, 'passage')} {'resembles' if n == 1 else 'resemble'} other documents on this Mac" if n else "no similar passages were found on this Mac"
    line = f"{OVERALL[ai['state']]}, and {similar}."
    if t["failed_pages"]:
        line += " Part of the work could not be read."
    elif t["method"] == "ocr" and not t["confirmed"]:
        line += " The text has not been confirmed yet, so treat this as a first look."
    elif t.get("unchecked"):
        line += f" {count(t['unchecked'], 'doubtful word')} {'was' if t['unchecked'] == 1 else 'were'} never checked."
    return line


def newer_ai_line(x: dict) -> str | None:
    """Measured apart from the main test, because newer models write in ways the detector was not trained on."""
    new = x.get("newer_ai")
    return f"In a small test with essays by a newer AI model, {new['found']} of {new['n']} were found." if new else None


def ai_notes(ai: dict) -> list[str]:
    """Shown directly under the result, because they change what it means."""
    out = []
    if ai["limited"]:
        out.append("Limited reliability: at this length the detector misses more AI text than it does in longer work.")
    if ai["technical"] and ai["state"] != "INDICATORS_PRESENT" and newer_ai_line(ai["technical"]):
        out.append(newer_ai_line(ai["technical"]))
    return out


def similarity_line(s: dict) -> str:
    if s.get("error"):
        return s["error"]
    live = [m for m in s["matches"] if not m["discounted"]]
    if not live:
        return "No similar passages found in the documents on this Mac."
    strong = [m for m in live if m["type"] != "meaning"]
    if not strong:
        return f"{len(live)} {'passage has' if len(live) == 1 else 'passages have'} a similar meaning to another document. This is weaker evidence than shared wording."
    sources = len({m["source_id"] for m in strong})
    return f"{count(len(strong), 'similar passage')} from {count(sources, 'document')}. Similarity, not confirmed plagiarism."


def searched_line(s: dict) -> str:
    return f"Compared with {count(s['searched']['reference'], 'reference')} and {count(s['searched']['assignment'], 'other assignment')} on this Mac. The internet was not searched."


def transcription_line(t: dict) -> str:
    failed = f" {count(t['failed_pages'], 'page')} could not be read." if t["failed_pages"] else ""
    if t["method"] == "embedded":
        return "The text came directly from the file, so nothing had to be read from an image." + failed
    if t["method"] == "typed":
        return "This text was typed in by hand, because its page could not be read." + failed
    line = f"{count(t['words_read'], 'word')} {'was' if t['words_read'] == 1 else 'were'} read from images, and {t['uncertain']} {'was' if t['uncertain'] == 1 else 'were'} marked for checking."
    line += " A person checked and confirmed this text." if t["confirmed"] else " Nobody has confirmed this text yet."
    if t.get("unchecked"):
        line += f" {t['unchecked']} of the marked words {'was' if t['unchecked'] == 1 else 'were'} never checked."
    if t.get("gaps"):
        line += f" Words may be missing in {count(t['gaps'], 'place')} that nobody checked."
    if t.get("one_reader"):
        line += f" {count(t['one_reader'], 'page')} {'was' if t['one_reader'] == 1 else 'were'} read by only one of the two readers, which makes about twice as many mistakes."
    return line + failed


def writing_line(w: dict) -> str:
    if w.get("error"):
        return w["error"]
    return f"{count(w['words'], 'word')} in {count(w['sentences'], 'sentence')}. These figures describe the writing. They are not evidence about who wrote it."


def limitations(ai: dict, s: dict, t: dict, accuracy: dict) -> list[str]:
    out = []
    if t["method"] == "ocr" and accuracy.get("handwriting_note"):
        out.append(accuracy["handwriting_note"])
    if ai["technical"]:
        x = ai["technical"]
        line = f"In testing, {per_thousand(x['false_positive_rate'])} student essays of this length were wrongly marked as having indicators."
        if x["catch_rate"] is not None:
            found = round(100 * x["catch_rate"])
            line += f" {'Nearly all' if found >= 98 else f'About {found} in 100'} unedited essays from an AI model kept out of the setup were found. Short AI text that was edited or reworded is found less often."
        out.append(line)
        if newer_ai_line(x):
            out.append(f"{newer_ai_line(x)} Detectors fall behind as AI models change.")
        if ai["state"] == "INDICATORS_PRESENT" and x.get("newer_ai"):
            own, used = 0.98 * x["false_positive_rate"], 0.02 * x["newer_ai"]["found"] / x["newer_ai"]["n"]
            out.append(f"If 1 in 50 students used a newer AI model, about {round(10 * own / (own + used))} in 10 essays marked this way would still be a student's own work.")
        out.append("AI text copied out by hand has not been tested on real examples.")
        if t["method"] == "ocr":
            out.append("Reading mistakes that were not corrected can change the AI-writing result. In testing they mostly hid AI text.")
    if any(m["type"] == "meaning" and not m["discounted"] for m in s["matches"]):
        out.append("In testing, about 9 in 100 student essays had a similar-meaning match with an unrelated essay on the same question, so such a match alone means little.")
    out.append("Only documents stored on this Mac were compared. The internet was not searched, so similar text may exist elsewhere.")
    return out


def next_steps(ai: dict, s: dict, t: dict) -> list[str]:
    out = []
    if t["method"] == "ocr" and (t.get("unchecked") or t.get("gaps") or not t["confirmed"]):
        out.append("Check the highlighted words and places against the page, then run the analysis again.")
    if t["failed_pages"]:
        out.append("Photograph the unreadable page again in even light, or type its text in.")
    if ai["state"] in ("INDICATORS_PRESENT", "INCONCLUSIVE"):
        out.append("Talk with the student about how they wrote this, and ask open questions first.")
        out.append("Look at notes, drafts or version history, if there are any.")
        out.append("Compare it with writing the student has done in class.")
    if any(not m["discounted"] for m in s["matches"]):
        out.append("Read the matching passages side by side. Shared wording can come from the question, a quotation or a common source.")
    if not out:
        out.append("Nothing in this report calls for follow-up. Your own reading of the work matters more than these checks.")
    return out


def summary(ai: dict, s: dict, w: dict, t: dict, accuracy: dict) -> dict:
    return {
        "overall": overall_line(ai, s, t), "review": REVIEW, "ai_notes": ai_notes(ai), "transcription": transcription_line(t), "similarity": similarity_line(s), "searched": searched_line(s), "writing": writing_line(w),
        "limitations": limitations(ai, s, t, accuracy), "next_steps": next_steps(ai, s, t),
    }
