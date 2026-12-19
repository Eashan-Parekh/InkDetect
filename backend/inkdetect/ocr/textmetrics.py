"""Alignment and error rates shared by the pipeline and the evaluation."""

from __future__ import annotations

import re
import unicodedata

from rapidfuzz.distance import Levenshtein

_MAP = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u00a0": " ", "\u2026": "..."})


def normalise(text: str) -> str:
    """Unify quotes, dashes and whitespace. Case and spelling are kept."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text).translate(_MAP)).strip()


def loose(token: str) -> str:
    """Comparison key that ignores case and edge punctuation."""
    return re.sub(r"^\W+|\W+$", "", normalise(token)).lower()


def cer(truth: str, guess: str) -> tuple[int, int]:
    """Character edits and reference length."""
    t, g = normalise(truth), normalise(guess)
    return Levenshtein.distance(t, g), len(t)


def wer(truth: str, guess: str) -> tuple[int, int]:
    t, g = normalise(truth).split(), normalise(guess).split()
    return Levenshtein.distance(t, g), len(t)


def align(a: list[str], b: list[str]) -> list[tuple[int | None, int | None]]:
    """Global word alignment. Similar words pair up; unrelated ones do not."""
    from rapidfuzz.distance import Levenshtein as L

    n, m = len(a), len(b)
    import numpy as np

    GAP = 0.6
    cost = np.empty((n, m), np.float32)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            cost[i, j] = 0.0 if x == y else (0.1 if loose(x) == loose(y) and loose(x) else 0.15 + 1.25 * L.normalized_distance(x.lower(), y.lower()))
    table = np.zeros((n + 1, m + 1), np.float32)
    table[:, 0] = np.arange(n + 1) * GAP
    table[0, :] = np.arange(m + 1) * GAP
    for i in range(1, n + 1):
        row, prev = table[i], table[i - 1]
        for j in range(1, m + 1):
            row[j] = min(prev[j - 1] + cost[i - 1, j - 1], prev[j] + GAP, row[j - 1] + GAP)
    pairs: list[tuple[int | None, int | None]] = []
    i, j = n, m
    while i or j:
        if i and j and abs(table[i, j] - (table[i - 1, j - 1] + cost[i - 1, j - 1])) < 1e-4:
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i and abs(table[i, j] - (table[i - 1, j] + GAP)) < 1e-4:
            pairs.append((i - 1, None))
            i -= 1
        else:
            pairs.append((None, j - 1))
            j -= 1
    return pairs[::-1]
