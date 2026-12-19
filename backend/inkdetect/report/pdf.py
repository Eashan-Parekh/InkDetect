"""The report as a PDF, with the same findings and wording as the screen."""

from __future__ import annotations

import io
import re
import time
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Flowable, Frame, HRFlowable, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle

INK, GRAPHITE, LINE, PEN = colors.HexColor("#16233B"), colors.HexColor("#566070"), colors.HexColor("#CBD2DA"), colors.HexColor("#2346A0")
TEAL, PLUM, AMBER, WASH = colors.HexColor("#0B6460"), colors.HexColor("#8A2C5C"), colors.HexColor("#80540A"), colors.HexColor("#F1F4F2")
FONTS = Path(__file__).with_name("fonts")
WIDTH = A4[0] - 40 * mm
KIND = {"exact": "Same wording", "near": "Close wording", "meaning": "Similar meaning (weaker evidence)"}


@lru_cache(maxsize=1)
def _fonts() -> set[int]:
    pdfmetrics.registerFont(TTFont("Ink", FONTS / "AtkinsonHyperlegibleNext-Regular.ttf"))
    pdfmetrics.registerFont(TTFont("Ink-Bold", FONTS / "AtkinsonHyperlegibleNext-SemiBold.ttf"))
    pdfmetrics.registerFontFamily("Ink", normal="Ink", bold="Ink-Bold", italic="Ink", boldItalic="Ink-Bold")
    wide = Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf")
    if wide.exists():
        pdfmetrics.registerFont(TTFont("Wide", wide))
    return set(pdfmetrics.getFont("Ink").face.charToGlyph)


def _style(name: str, **changes) -> ParagraphStyle:
    base = dict(fontName="Ink", fontSize=10, leading=14.5, textColor=INK, alignment=TA_LEFT, splitLongWords=1)
    return ParagraphStyle(name, **{**base, **changes})


BODY = _style("body")
NOTE = _style("note", fontSize=8.8, leading=12.5, textColor=GRAPHITE)
TITLE = _style("title", fontName="Ink-Bold", fontSize=20, leading=25)
HEAD = _style("head", fontName="Ink-Bold", fontSize=13.5, leading=18, spaceBefore=16, spaceAfter=5, keepWithNext=1)
LEAD = _style("lead", fontSize=11, leading=15.5)
QUOTE = _style("quote", leftIndent=9, fontSize=9.6, leading=14)


SOURCE = _style("source", leftIndent=9, fontSize=8.8, leading=12.5, textColor=GRAPHITE)


def loose(value: str) -> str:
    return " ".join(re.findall(r"\w+", value.lower()))


def text(value: str) -> str:
    """Escape student text, and switch font for characters the main one lacks."""
    have = _fonts()
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
    out, missing = [], False
    for char in value:
        lacks = ord(char) not in have and not char.isspace()
        if lacks != missing:
            out.append('<font name="Wide">' if lacks else "</font>")
            missing = lacks
        out.append(escape(char))
    return "".join(out) + ("</font>" if missing else "")


def P(value: str, style=BODY) -> Paragraph:
    return Paragraph(value, style)


def day(stamp: float) -> str:
    return time.strftime("%-d %B %Y, %H:%M", time.localtime(stamp))


class Mark(Flowable):
    """A shape for each state, so the states differ without relying on color."""

    def __init__(self, state: str, size: float = 15):
        super().__init__()
        self.state, self.width, self.height = state, size, size

    def draw(self):
        c, s = self.canv, self.width
        c.setLineWidth(1.4)
        if self.state == "INSUFFICIENT_EVIDENCE":
            c.setStrokeColor(GRAPHITE)
            c.setDash(2.2, 2)
            c.rect(1, 1, s - 2, s - 2)
        elif self.state == "NO_STRONG_INDICATORS":
            c.setStrokeColor(INK)
            c.circle(s / 2, s / 2, s / 2 - 1)
        elif self.state == "INCONCLUSIVE":
            c.setStrokeColor(AMBER)
            c.circle(s * 0.36, s / 2, s * 0.3)
            c.circle(s * 0.64, s / 2, s * 0.3)
        else:
            c.setFillColor(PLUM)
            path = c.beginPath()
            path.moveTo(s / 2, s - 0.5)
            path.lineTo(s - 0.5, s / 2)
            path.lineTo(s / 2, 0.5)
            path.lineTo(0.5, s / 2)
            path.close()
            c.drawPath(path, fill=1, stroke=0)


def percent(value: float | None) -> str:
    return "not measured" if value is None else f"{100 * value:.1f}%"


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
    return f"{len(strong)} similar {'passage' if len(strong) == 1 else 'passages'} from {sources} {'document' if sources == 1 else 'documents'}. Similarity, not confirmed plagiarism."


def searched_line(s: dict) -> str:
    n, m = s["searched"]["reference"], s["searched"]["assignment"]
    return f"Compared with {n} {'reference' if n == 1 else 'references'} and {m} other {'assignment' if m == 1 else 'assignments'} on this Mac. The internet was not searched."


def transcription_line(t: dict) -> str:
    if t["method"] == "embedded":
        return "The text came directly from the file, so nothing had to be read from an image."
    confirmed = "A person checked and confirmed this text." if t["confirmed"] else "Nobody has confirmed this text yet."
    line = f"{t['words_read']} words were read from images, and {t['uncertain']} were marked for checking. {confirmed}"
    if t.get("unchecked"):
        line += f" {t['unchecked']} of the marked words {'was' if t['unchecked'] == 1 else 'were'} neither changed nor ticked off."
    if t["failed_pages"]:
        line += f" {t['failed_pages']} {'page' if t['failed_pages'] == 1 else 'pages'} could not be read."
    return line


def writing_line(w: dict) -> str:
    if w.get("error"):
        return w["error"]
    return f"{w['words']} words in {w['sentences']} {'sentence' if w['sentences'] == 1 else 'sentences'}. These figures describe the writing. They are not evidence about who wrote it."


def render(report: dict) -> bytes:
    _fonts()
    a, ai, s, w, t = report["assignment"], report["ai"], report["similarity"], report["writing"], report["transcription"]
    story: list = [P(text(a["title"]), TITLE), Spacer(1, 3)]
    story.append(P(text(", ".join(x for x in (a["student"], f"{a['pages']} {'page' if a['pages'] == 1 else 'pages'}", f"report made {day(report['created_at'])}") if x)), NOTE))
    if report["stale"]:
        story += [Spacer(1, 8), _box(P("<b>The text has changed since this report was made.</b> Run the analysis again before relying on it."))]
    story += [Spacer(1, 12), _findings(ai, s, w, t), Spacer(1, 8)]
    story.append(P("Everything here is an indicator for a person to review. Nothing in this report shows that a student did anything wrong.", NOTE))

    story.append(P("AI-writing indicators", HEAD))
    story.append(P(f"<b>{escape(ai['headline'])}</b>", LEAD))
    for reason in ai["reasons"]:
        story.append(P(escape(reason["text"])))
    if ai["limited"]:
        story.append(P("This is a short text, so the evidence is limited."))
    if ai["technical"]:
        story += [Spacer(1, 5), _technical(ai["technical"])]

    story.append(P("Similarity", HEAD))
    story += [P(escape(similarity_line(s)), LEAD), P(escape(searched_line(s)), NOTE), Spacer(1, 6)]
    if s.get("note"):
        story.append(P(escape(s["note"]), NOTE))
    if s.get("removed_sources"):
        story.append(P("A compared document has since been deleted, so its passages were removed from this report.", NOTE))
    live = [m for m in s["matches"] if not m["discounted"]]
    for m in live[:25]:
        mine, source = _clip(m["excerpt"]), _clip(m["source_excerpt"])
        same = loose(m["excerpt"]) == loose(m["source_excerpt"])
        right = [P(text(mine), QUOTE), Spacer(1, 3), P("The source has the same words." if same else "Source: " + text(source), SOURCE)]
        left = P(f"<b>{KIND[m['type']]}</b>, {m['words']} words<br/><font color='#566070'>{text(m['source_title'])}</font>", _style("m", fontSize=9, leading=12.5))
        block = Table([[left, right]], colWidths=[46 * mm, WIDTH - 46 * mm])
        block.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (0, 0), 0), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("LINEABOVE", (0, 0), (-1, 0), 0.5, LINE)]))
        story.append(block)
    if len(live) > 25:
        story.append(P(f"{len(live) - 25} more passages are listed in the app.", NOTE))
    aside = [m for m in s["matches"] if m["discounted"]]
    if aside:
        story.append(P(f"{len(aside)} {'match was' if len(aside) == 1 else 'matches were'} set aside as quotations or wording from the assignment.", NOTE))

    story += [P("Writing", HEAD), P(escape(writing_line(w)))]
    if w.get("items"):
        rows = [[P(f"<b>{escape(i['name'])}</b>"), P(escape(i["value"])), P(escape(i["innocent"]), NOTE)] for i in w["items"]]
        table = Table([[P("Measure", NOTE), P("This text", NOTE), P("Ordinary reasons it can vary", NOTE)]] + rows, colWidths=[38 * mm, 44 * mm, WIDTH - 82 * mm], repeatRows=1)
        table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        story += [Spacer(1, 5), table]

    story += [P("Transcription", HEAD), P(escape(transcription_line(t)))]
    cer = report.get("accuracy", {}).get("handwriting_cer")
    if t["method"] == "ocr" and cer:
        story.append(P(f"In testing on real handwriting the reader got {cer:g} in 100 characters wrong before correction.", NOTE))

    story += [CondPageBreak(60 * mm), P("Text that was analyzed", HEAD)]
    for paragraph in re.split(r"\n\s*\n", report["text"]):
        if paragraph.strip():
            story += [P(text(re.sub(r"\s*\n\s*", " ", paragraph.strip()))), Spacer(1, 6)]
    v = report["versions"]
    story += [Spacer(1, 8), HRFlowable(width="100%", color=LINE, thickness=0.5), Spacer(1, 4), P(escape(f"InkDetect {v['app']}, pipeline {v['pipeline']}, {v['calibration'] if v['calibration'] not in (None, 'none') else 'detector off'}, {v['similarity']}, {v['writing']}. Made on this Mac; nothing was sent anywhere."), NOTE)]

    out = io.BytesIO()
    doc = BaseDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=20 * mm, title="InkDetect report", author="InkDetect", subject="Indicators for human review", lang="en")
    doc.addPageTemplates(PageTemplate("page", [Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, 0, 0, 0, 0)], onPage=_footer))
    doc.build(story)
    return out.getvalue()


def _clip(value: str, limit: int = 420) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    return value if len(value) <= limit else value[:limit].rsplit(" ", 1)[0] + "\u2026"


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Ink", 8.5)
    canvas.setFillColor(GRAPHITE)
    canvas.drawString(20 * mm, 11 * mm, "Indicators for human review. Not proof of misconduct.")
    canvas.drawRightString(A4[0] - 20 * mm, 11 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _box(content) -> Table:
    table = Table([[content]], colWidths=[WIDTH])
    table.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, AMBER), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    return table


def _findings(ai, s, w, t) -> Table:
    rows = [
        [P("<b>AI-writing indicators</b>"), Mark(ai["state"]), [P(f"<b>{escape(ai['label'])}.</b> {escape(ai['headline'])}")]],
        [P("<b>Similarity</b>"), "", P(escape(similarity_line(s)))],
        [P("<b>Writing</b>"), "", P(escape(writing_line(w)))],
        [P("<b>Transcription</b>"), "", P(escape(transcription_line(t)))],
    ]
    table = Table(rows, colWidths=[44 * mm, 9 * mm, WIDTH - 53 * mm])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEABOVE", (0, 0), (-1, 0), 1, INK), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))
    return table


def _technical(x: dict) -> KeepTogether:
    ci = lambda v: f" (95% range {percent(v[0])} to {percent(v[1])})" if v else ""
    lines = [
        f"Detector score {x['score']:.2f}. Scores from {x['threshold']:.2f} count as indicators, and scores from {x['mixed_from']:.2f} as mixed, for texts of {x['tested_length']} words or more.",
        f"In testing, {percent(x['false_positive_rate'])}{ci(x['false_positive_interval'])} of essays written by students were wrongly flagged at this limit.",
        f"It found {percent(x['catch_rate'])}{ci(x['catch_interval'])} of unedited AI essays from a model it was not tuned on. Edited AI text is found less often.",
        "The score is not a probability that a student used AI.",
    ]
    table = Table([[[P("<b>Technical details</b>", NOTE)] + [P(escape(l), NOTE) for l in lines]]], colWidths=[WIDTH])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), WASH), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    return KeepTogether(table)
