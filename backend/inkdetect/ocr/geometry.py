"""Reading order, paragraphs and box transforms."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .vision import Line


@dataclass
class Row:
    lines: list[Line] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(line.text for line in self.lines)

    @property
    def box(self) -> tuple[float, float, float, float]:
        boxes = np.array([line.box for line in self.lines])
        return (*boxes[:, :2].min(axis=0), *boxes[:, 2:].max(axis=0))


def reading_rows(lines: list[Line]) -> list[Row]:
    """Group Vision's line fragments into visual rows, top to bottom, left to right.

    Columns are kept apart when a clear vertical gutter splits the page.
    """
    if not lines:
        return []
    rows: list[Row] = []
    for column in _columns(lines):
        rows.extend(_rows_in_column(column))
    return rows


def _columns(lines: list[Line]) -> list[list[Line]]:
    """Split into two columns only when the evidence is strong."""
    if len(lines) < 12:
        return [lines]
    for gutter in np.arange(0.35, 0.66, 0.01):
        crossing = [l for l in lines if l.box[0] < gutter - 0.01 and l.box[2] > gutter + 0.01]
        if crossing:
            continue
        left = [l for l in lines if l.box[2] <= gutter + 0.01]
        right = [l for l in lines if l.box[0] >= gutter - 0.01]
        if min(len(left), len(right)) < 6:
            continue
        # Both sides must hold real lines of text, not fragments of one wide row.
        widths = [np.median([l.box[2] - l.box[0] for l in side]) for side in (left, right)]
        spans = [max(l.box[3] for l in side) - min(l.box[1] for l in side) for side in (left, right)]
        words = [np.median([len(l.text.split()) for l in side]) for side in (left, right)]
        if min(widths) > 0.22 and min(spans) > 0.4 and min(words) >= 3:
            return [left, right]
    return [lines]


def _rows_in_column(lines: list[Line]) -> list[Row]:
    ordered = sorted(lines, key=lambda l: (l.box[1] + l.box[3]) / 2)
    rows: list[Row] = []
    for line in ordered:
        placed = False
        for row in reversed(rows[-3:]):
            overlap_x = any(min(line.box[2], o.box[2]) - max(line.box[0], o.box[0]) > 0.25 * min(line.box[2] - line.box[0], o.box[2] - o.box[0]) for o in row.lines)
            nearest = min(row.lines, key=lambda o: abs(o.box[0] - line.box[2]) + abs(line.box[0] - o.box[2]))
            top, bottom = max(line.box[1], nearest.box[1]), min(line.box[3], nearest.box[3])
            height = min(line.box[3] - line.box[1], nearest.box[3] - nearest.box[1])
            if not overlap_x and height > 0 and (bottom - top) / height > 0.5:
                row.lines.append(line)
                row.lines.sort(key=lambda l: l.box[0])
                placed = True
                break
        if not placed:
            rows.append(Row([line]))
    rows.sort(key=lambda r: np.mean([(l.box[1] + l.box[3]) / 2 for l in r.lines]))
    return rows


def paragraph_breaks(rows: list[Row]) -> list[bool]:
    """True where a row starts a new paragraph, from vertical gaps and indentation."""
    if not rows:
        return []
    tops = np.array([r.box[1] for r in rows])
    lefts = np.array([r.box[0] for r in rows])
    rights = np.array([r.box[2] for r in rows])
    heights = np.array([r.box[3] - r.box[1] for r in rows])
    pitch = np.diff(tops)
    positive = pitch[pitch > 0]
    typical = float(np.median(positive)) if len(positive) else 0.0
    margin = float(np.percentile(lefts, 25))
    right_margin = float(np.percentile(rights, 75))
    breaks = [True]
    for i in range(1, len(rows)):
        gap = tops[i] - tops[i - 1]
        new_column = gap < -0.05
        wide_gap = typical > 0 and gap > 1.6 * typical
        indented = lefts[i] - margin > 0.035 and lefts[i - 1] - margin < 0.02 and lefts[i] - margin < 0.2
        ended_short = rights[i - 1] < right_margin - 0.2
        stopped = rows[i - 1].text.rstrip().endswith((".", "!", "?", ":", '"'))
        breaks.append(bool(new_column and stopped or wide_gap or (indented and (stopped or ended_short)) or (ended_short and stopped and heights[i] > 0)))
    return breaks


def map_box(box, matrix, source_size, target_size) -> tuple[float, float, float, float]:
    """Map a normalised box through a 3x3 pixel-space homography."""
    sw, sh = source_size
    tw, th = target_size
    x0, y0, x1, y1 = box
    corners = np.array([[x0 * sw, y0 * sh, 1], [x1 * sw, y0 * sh, 1], [x1 * sw, y1 * sh, 1], [x0 * sw, y1 * sh, 1]]).T
    mapped = np.asarray(matrix) @ corners
    mapped = mapped[:2] / mapped[2]
    xs, ys = np.clip(mapped[0] / tw, 0, 1), np.clip(mapped[1] / th, 0, 1)
    return float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())
