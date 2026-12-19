"""Apple Vision text recognition.

Vision reports a confidence of 1.0 for almost every line, including lines it
misreads, so callers must not treat `confidence` as a probability of being
correct. Uncertainty is built in `ocr.uncertainty` from several signals.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

import numpy as np
from PIL import Image


@dataclass
class Word:
    text: str
    # Normalised to the recognised image, origin top-left: x0, y0, x1, y1.
    box: tuple[float, float, float, float]


@dataclass
class Line:
    text: str
    box: tuple[float, float, float, float]
    confidence: float
    words: list[Word] = field(default_factory=list)
    alternatives: list[str] = field(default_factory=list)


def _to_cgimage(image: Image.Image):
    import Quartz
    from Foundation import NSData

    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="BMP")
    raw = buffer.getvalue()
    data = NSData.dataWithBytes_length_(raw, len(raw))
    source = Quartz.CGImageSourceCreateWithData(data, None)
    return Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)


def _flip(rect) -> tuple[float, float, float, float]:
    x, y = rect.origin.x, rect.origin.y
    w, h = rect.size.width, rect.size.height
    return (x, 1 - y - h, x + w, 1 - y)


def recognize(image: Image.Image, *, language_correction: bool = False, languages: tuple[str, ...] = ("en-US",)) -> list[Line]:
    """Return recognised lines in Vision's own order."""
    import objc
    import Vision

    with objc.autorelease_pool():
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        request.setUsesLanguageCorrection_(language_correction)
        request.setRecognitionLanguages_(list(languages))
        request.setMinimumTextHeight_(0.0)
        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(_to_cgimage(image), None)
        ok, error = handler.performRequests_error_([request], None)
        if not ok:
            raise RuntimeError(f"Apple Vision failed: {error}")

        lines: list[Line] = []
        for observation in request.results() or []:
            candidates = observation.topCandidates_(3)
            if not candidates:
                continue
            top = candidates[0]
            text = str(top.string())
            lines.append(
                Line(
                    text=text,
                    box=_flip(observation.boundingBox()),
                    confidence=float(top.confidence()),
                    words=_words(top, text),
                    alternatives=[str(c.string()) for c in candidates[1:]],
                )
            )
        return lines


def _words(candidate, text: str) -> list[Word]:
    words: list[Word] = []
    start = 0
    for token in text.split():
        index = text.index(token, start)
        start = index + len(token)
        # NSRange counts UTF-16 units.
        location = len(text[:index].encode("utf-16-le")) // 2
        length = len(token.encode("utf-16-le")) // 2
        observation, _ = candidate.boundingBoxForRange_error_((location, length), None)
        if observation is not None:
            words.append(Word(token, _flip(observation.boundingBox())))
    return words


def text_direction(image: Image.Image) -> tuple[int, float]:
    """Which way the writing runs: 0, 90, 180 or 270 degrees counter-clockwise from
    upright, and the share of characters that agree. Vision reads turned text, and
    the corners of each line show how far it was turned."""
    import math

    import objc
    import Vision

    width, height = image.size
    votes = {0: 0, 90: 0, 180: 0, 270: 0}
    with objc.autorelease_pool():
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        request.setUsesLanguageCorrection_(False)
        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(_to_cgimage(image), None)
        if not handler.performRequests_error_([request], None)[0]:
            return 0, 0.0
        for observation in request.results() or []:
            start, end = observation.topLeft(), observation.topRight()
            degrees = math.degrees(math.atan2((end.y - start.y) * height, (end.x - start.x) * width))
            votes[int(round(degrees / 90) * 90) % 360] += len(str(observation.topCandidates_(1)[0].string()))
    total = sum(votes.values())
    if not total:
        return 0, 0.0
    best = max(votes, key=votes.get)
    return best, votes[best] / total
