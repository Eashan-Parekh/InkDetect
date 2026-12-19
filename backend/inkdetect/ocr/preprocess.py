"""Image clean-up. Each step can be switched on its own so its effect on accuracy
can be measured; `DEFAULT_STEPS` holds only the steps that earned their place
(see docs/EVALUATION.md)."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageOps

MAX_SIDE = 3200

ALL_STEPS = ("orient", "perspective", "deskew", "illumination", "contrast", "upscale")
DEFAULT_STEPS: tuple[str, ...] = ("orient", "perspective", "deskew")


@dataclass
class Prepared:
    image: Image.Image
    # Pixel homography taking prepared-image coordinates back to the original.
    to_original: np.ndarray
    original_size: tuple[int, int]
    applied: list[str]
    rotation: int
    sharpness: float
    contrast: float


def load_upright(image: Image.Image) -> Image.Image:
    """Apply the camera's own rotation tag and limit size."""
    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        white = Image.new("RGBA", rgba.size, "white")
        image = Image.alpha_composite(white, rgba)
    image = image.convert("RGB")
    if max(image.size) > MAX_SIDE:
        image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    return image


def quality(gray: np.ndarray) -> tuple[float, float]:
    """Sharpness (scale-normalised Laplacian variance) and ink/paper contrast."""
    scale = 1000 / max(gray.shape)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
    sharp = float(cv2.Laplacian(small, cv2.CV_64F).var())
    low, high = np.percentile(small, (2, 90))
    return sharp, float((high - low) / 255)


def prepare(image: Image.Image, steps: tuple[str, ...] = DEFAULT_STEPS) -> Prepared:
    original = load_upright(image)
    rgb = np.array(original)
    matrix = np.eye(3)
    applied: list[str] = []
    rotation = 0

    if "orient" in steps:
        rotation = best_rotation(original)
        if rotation:
            h, w = rgb.shape[:2]
            rgb = np.ascontiguousarray(np.rot90(rgb, k=rotation // 90))
            matrix = matrix @ _rotation_inverse(rotation, w, h)
            applied.append("orient")

    if "perspective" in steps:
        quad = find_page(rgb)
        if quad is not None:
            rgb, inverse = _warp(rgb, quad)
            matrix = matrix @ inverse
            applied.append("perspective")

    if "deskew" in steps:
        angle = skew_angle(rgb)
        if 0.7 <= abs(angle) <= 20:
            rgb, inverse = _rotate(rgb, angle)
            matrix = matrix @ inverse
            applied.append("deskew")

    if "upscale" in steps and max(rgb.shape[:2]) < 1600:
        factor = 1600 / max(rgb.shape[:2])
        rgb = cv2.resize(rgb, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)
        matrix = matrix @ np.diag([1 / factor, 1 / factor, 1])
        applied.append("upscale")

    if "illumination" in steps:
        rgb = flatten_light(rgb)
        applied.append("illumination")

    if "contrast" in steps:
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        lab[..., 0] = cv2.createCLAHE(2.0, (8, 8)).apply(lab[..., 0])
        rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
        applied.append("contrast")

    sharp, contrast = quality(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
    return Prepared(Image.fromarray(rgb), matrix, original.size, applied, rotation, sharp, contrast)


def _vocabulary() -> frozenset[str]:
    global _VOCABULARY
    if _VOCABULARY is None:
        try:
            with open("/usr/share/dict/words", encoding="utf8") as handle:
                _VOCABULARY = frozenset(w.strip().lower() for w in handle if len(w.strip()) > 2)
        except OSError:
            _VOCABULARY = frozenset()
    return _VOCABULARY


_VOCABULARY: frozenset[str] | None = None


def best_rotation(image: Image.Image) -> int:
    """Counter-clockwise rotation (0/90/180/270) that makes the page readable."""
    from .vision import recognize

    small = image.copy()
    small.thumbnail((1400, 1400), Image.BILINEAR)
    vocabulary = _vocabulary()

    def score(angle: int) -> float:
        view = small.rotate(angle, expand=True) if angle else small
        lines = recognize(view)
        width, height = view.size
        total = 0.0
        for line in lines:
            w = (line.box[2] - line.box[0]) * width
            h = (line.box[3] - line.box[1]) * height
            if len(line.text) > 3 and w < h:
                continue
            for token in line.text.lower().split():
                token = token.strip(".,;:!?\"'()")
                if len(token) > 2 and (token in vocabulary or token.rstrip("s") in vocabulary):
                    total += len(token)
        return total

    upright = score(0)
    # Most uploads are upright. Only test the others when the page does not
    # already read as a reasonable amount of English.
    if upright >= 150:
        return 0
    scores = {0: upright, 90: score(90), 180: score(180), 270: score(270)}
    best = max(scores, key=scores.get)
    return best if scores[best] > 1.5 * upright + 10 else 0


def _rotation_inverse(angle: int, w: int, h: int) -> np.ndarray:
    """Rotated-image pixel -> source pixel, for np.rot90 counter-clockwise turns."""
    if angle == 90:
        return np.array([[0, -1, w], [1, 0, 0], [0, 0, 1]], float)
    if angle == 180:
        return np.array([[-1, 0, w], [0, -1, h], [0, 0, 1]], float)
    return np.array([[0, 1, 0], [-1, 0, h], [0, 0, 1]], float)


def find_page(rgb: np.ndarray) -> np.ndarray | None:
    """Corners of the sheet if it is clearly smaller than the photo, else None."""
    import objc
    import Vision

    from .vision import _to_cgimage

    h, w = rgb.shape[:2]
    with objc.autorelease_pool():
        request = Vision.VNDetectDocumentSegmentationRequest.alloc().init()
        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(_to_cgimage(Image.fromarray(rgb)), None)
        ok, _ = handler.performRequests_error_([request], None)
        results = request.results() if ok else None
        if not results:
            return None
        found = results[0]
        if found.confidence() < 0.8:
            return None
        points = [found.topLeft(), found.topRight(), found.bottomRight(), found.bottomLeft()]
        quad = np.array([[p.x * w, (1 - p.y) * h] for p in points], np.float32)
    area = cv2.contourArea(quad) / (w * h)
    if not 0.25 < area < 0.93 or not cv2.isContourConvex(quad):
        return None
    # A small outward margin keeps writing that touches the edge of the sheet.
    centre = quad.mean(axis=0)
    quad = centre + (quad - centre) * 1.02
    return np.clip(quad, [0, 0], [w - 1, h - 1]).astype(np.float32)


def _warp(rgb: np.ndarray, quad: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    tl, tr, br, bl = quad
    width = int(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
    height = int(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
    target = np.array([[0, 0], [width, 0], [width, height], [0, height]], np.float32)
    forward = cv2.getPerspectiveTransform(quad, target)
    out = cv2.warpPerspective(rgb, forward, (width, height), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
    return out, np.linalg.inv(forward)


def skew_angle(rgb: np.ndarray) -> float:
    """Dominant text angle in degrees, by maximising row-profile sharpness."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    scale = 700 / max(gray.shape)
    gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 15)
    border = int(0.04 * max(ink.shape))
    ink[:border] = ink[-border:] = 0
    ink[:, :border] = ink[:, -border:] = 0
    if ink.mean() < 0.5:
        return 0.0
    h, w = ink.shape

    def sharpness(angle: float) -> float:
        turn = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
        profile = cv2.warpAffine(ink, turn, (w, h), flags=cv2.INTER_NEAREST).sum(axis=1, dtype=np.float64)
        return float(np.square(np.diff(profile)).sum())

    coarse = np.arange(-16, 16.1, 1.0)
    values = [sharpness(a) for a in coarse]
    best = float(coarse[int(np.argmax(values))])
    if max(values) < 1.25 * float(np.median(values)):
        return 0.0
    fine = np.arange(best - 1, best + 1.01, 0.2)
    return float(fine[int(np.argmax([sharpness(a) for a in fine]))])


def _rotate(rgb: np.ndarray, angle: float) -> tuple[np.ndarray, np.ndarray]:
    h, w = rgb.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    cos, sin = abs(matrix[0, 0]), abs(matrix[0, 1])
    nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
    matrix[0, 2] += nw / 2 - w / 2
    matrix[1, 2] += nh / 2 - h / 2
    fill = tuple(int(v) for v in np.percentile(rgb.reshape(-1, 3), 75, axis=0))
    out = cv2.warpAffine(rgb, matrix, (nw, nh), flags=cv2.INTER_CUBIC, borderValue=fill)
    return out, np.linalg.inv(np.vstack([matrix, [0, 0, 1]]))


def flatten_light(rgb: np.ndarray) -> np.ndarray:
    """Divide by a blurred estimate of the paper to remove shadows."""
    size = max(rgb.shape[:2]) // 20 | 1
    out = np.empty_like(rgb)
    for channel in range(3):
        plane = rgb[..., channel]
        paper = cv2.medianBlur(cv2.dilate(plane, np.ones((9, 9), np.uint8)), min(size, 255))
        paper = cv2.GaussianBlur(paper, (0, 0), size / 6)
        out[..., channel] = np.clip(plane.astype(np.float32) / np.maximum(paper, 1) * 245, 0, 255).astype(np.uint8)
    return out
