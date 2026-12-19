"""Checks uploads and turns them into pages.

Files are identified by content, never by name or declared type.
"""

from __future__ import annotations

import io
import re
import warnings
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from .config import LIMITS, MB


class UploadError(ValueError):
    """A problem the user can act on. The message is shown as written."""


@dataclass
class Checked:
    kind: str       # "image" or "pdf"
    extension: str
    pages: int


def _heif() -> None:
    from pillow_heif import register_heif_opener

    register_heif_opener()


ALLOWED = {"JPEG": "jpg", "PNG": "png", "TIFF": "tif", "WEBP": "webp", "HEIF": "heic", "MPO": "jpg"}


def check(data: bytes, name: str) -> Checked:
    label = display_name(name)
    if not data:
        raise UploadError(f"{label} is empty.")
    if len(data) > LIMITS.file_bytes:
        raise UploadError(f"{label} is larger than {LIMITS.file_bytes // MB} MB. Export it at a lower resolution and try again.")
    if data[:1024].lstrip()[:5] == b"%PDF-":
        return Checked("pdf", "pdf", _pdf_pages(data, label))
    image = open_image(data, label)
    frames = getattr(image, "n_frames", 1) if image.format == "TIFF" else 1
    if frames > LIMITS.pages_per_assignment:
        raise UploadError(f"{label} has {frames} pages. The limit is {LIMITS.pages_per_assignment}.")
    return Checked("image", ALLOWED[image.format], frames)


def open_image(data: bytes, label: str = "This file") -> Image.Image:
    _heif()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "TIFF", "WEBP", "HEIF"])
            width, height = image.size
            if width * height > LIMITS.image_pixels:
                raise UploadError(f"{label} is {width} by {height} pixels, which is too large. Resize it and try again.")
            if min(width, height) < LIMITS.min_image_side:
                raise UploadError(f"{label} is only {width} by {height} pixels, which is too small to read.")
            image.load()
            return image
    except UploadError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise UploadError(f"{label} has too many pixels. Resize it and try again.") from None
    except UnidentifiedImageError:
        raise UploadError(f"{label} is not a supported file. Use JPEG, PNG, HEIC, TIFF, WebP or PDF.") from None
    except Exception:
        raise UploadError(f"{label} is damaged and could not be opened.") from None


def _pdf_pages(data: bytes, label: str) -> int:
    import pypdfium2 as pdfium

    try:
        document = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as error:
        if "password" in str(error).lower():
            raise UploadError(f"{label} is password protected. Remove the password and try again.") from None
        raise UploadError(f"{label} is damaged and could not be opened.") from None
    try:
        count = len(document)
    finally:
        document.close()
    if count == 0:
        raise UploadError(f"{label} has no pages.")
    if count > LIMITS.pages_per_assignment:
        raise UploadError(f"{label} has {count} pages. The limit is {LIMITS.pages_per_assignment}.")
    return count


def display_name(name: str) -> str:
    """A safe label. Stored files always use generated names instead."""
    name = re.split(r"[\\/]", name or "")[-1]
    name = re.sub(r"[\x00-\x1f\x7f<>]", "", name).strip() or "Untitled file"
    return name if len(name) <= 120 else name[:100] + "\u2026" + name[-12:]


def image_frame(data: bytes, frame: int) -> Image.Image:
    image = open_image(data)
    if frame:
        image.seek(frame)
    return image


def _is_scan(page, width: float, height: float) -> bool:
    """Does one picture fill the page? Scanner apps add hidden text of their own behind such
    pictures. It is a machine's reading, often a poor one, so it must not be taken as exact."""
    import pypdfium2.raw as raw

    for item in page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE], max_depth=4):
        left, bottom, right, top = item.get_bounds()
        w, h = min(right, width) - max(left, 0), min(top, height) - max(bottom, 0)
        if w > 0 and h > 0 and w * h > 0.6 * width * height:
            return True
    return False


def pdf_page(data: bytes, index: int) -> tuple[Image.Image, list[dict], tuple[float, float]]:
    """Rendered page, embedded words with normalised boxes (none for a scan), and size in points."""
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(data)
    try:
        page = document[index]
        width, height = page.get_size()
        scale = min(200 / 72, 3000 / max(width, height, 1))
        rendered = page.render(scale=scale).to_pil().convert("RGB")
        words = [] if _is_scan(page, width, height) else _embedded_words(page, width, height)
        return rendered, words, (width, height)
    finally:
        document.close()


def _embedded_words(page, width: float, height: float) -> list[dict]:
    textpage = page.get_textpage()
    count = textpage.count_chars()
    words: list[dict] = []
    current: dict | None = None
    for i in range(min(count, LIMITS.transcript_chars)):
        char = textpage.get_text_range(i, 1)
        if not char.strip() or char in "\ufffe\uffff":
            current = None
            continue
        left, bottom, right, top = textpage.get_charbox(i)
        box = [left / width, 1 - top / height, right / width, 1 - bottom / height]
        if current is not None and box[0] < current["b"][0] - 0.02:
            current = None
        if current is None:
            current = {"t": "", "b": box}
            words.append(current)
        current["t"] += char
        b = current["b"]
        current["b"] = [min(b[0], box[0]), min(b[1], box[1]), max(b[2], box[2]), max(b[3], box[3])]
    return words


def sensible_text(words: list[dict]) -> bool:
    """Is a PDF's embedded text usable, or is it a broken font map or a stray footer?"""
    from .ocr.preprocess import _vocabulary

    tokens = [re.sub(r"^\W+|\W+$", "", w["t"]).lower() for w in words]
    tokens = [t for t in tokens if t]
    if len(tokens) < 15:
        return False
    if sum("\ufffd" in w["t"] or any(0xE000 <= ord(c) <= 0xF8FF for c in w["t"]) for w in words) > 0.02 * len(words):
        return False
    vocabulary = _vocabulary()
    alphabetic = [t for t in tokens if t.isalpha() and len(t) > 2]
    if not alphabetic or not vocabulary:
        return bool(alphabetic)
    known = sum(t in vocabulary or t.rstrip("s") in vocabulary or t[:-2] in vocabulary or t[:-3] in vocabulary for t in alphabetic)
    return known / len(alphabetic) > 0.55
