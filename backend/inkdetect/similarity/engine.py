"""Finds passages shared with documents on this Mac.

Three methods, reported separately because they carry different weight:
  exact    winnowed word fingerprints, extended to the full shared run
  near     fingerprint clusters and MinHash windows, confirmed by fuzzy matching
  meaning  sentence embeddings; weaker evidence, easily triggered by a shared topic

A match is similarity, not confirmed plagiarism.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from functools import lru_cache

import numpy as np
from rapidfuzz import fuzz
from rapidfuzz.distance import Levenshtein

from ..text import Token, sentences, tokens

K = 5          # words per fingerprint
WINDOW = 4     # winnowing window: any shared run of K + WINDOW - 1 = 8 words is found
MIN_EXACT = 9  # words in a reportable exact run
MIN_NEAR = 12
NEAR_RATIO = 0.70
SHINGLE_WORDS, SHINGLE_STEP = 24, 8
MINHASH_PERM, JACCARD_THRESHOLD = 64, 0.35
WINDOW_RATIO = 74.0
MEANING_THRESHOLD = 0.90  # set by eval/similarity_eval.py
VERSION = "sim-1"


@dataclass
class Source:
    id: str
    title: str
    kind: str  # "reference" or "assignment"
    text: str


@dataclass
class Match:
    type: str  # exact | near | meaning
    start: int
    end: int
    source_id: str
    source_title: str
    source_kind: str
    source_start: int
    source_end: int
    excerpt: str
    source_excerpt: str
    words: int
    score: float
    discounted: str | None = None  # reason it does not count towards the totals


@dataclass
class Result:
    matches: list[Match]
    searched: dict
    matched_words: int
    total_words: int
    common_removed: int = 0
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {**asdict(self), "version": VERSION}


def _hash(words) -> int:
    return int.from_bytes(hashlib.blake2b(" ".join(words).encode(), digest_size=8).digest(), "big")


def winnow(toks: list[Token]) -> dict[int, list[int]]:
    """Robust winnowing (Schleimer et al., 2003) over word k-grams."""
    grams = [_hash([t.key for t in toks[i : i + K]]) for i in range(len(toks) - K + 1)]
    chosen: dict[int, list[int]] = defaultdict(list)
    last = -1
    for i in range(max(1, len(grams) - WINDOW + 1)) if grams else []:
        window = grams[i : i + WINDOW]
        smallest = min(window)
        position = i + max(j for j, g in enumerate(window) if g == smallest)
        if position != last:
            chosen[smallest].append(position)
            last = position
    return chosen


def _exact_runs(a: list[Token], b: list[Token], fa, fb, skip: set[int]) -> list[tuple[int, int, int]]:
    runs, covered = [], set()
    for h, positions in fa.items():
        if h in skip or h not in fb:
            continue
        for i in positions:
            for j in fb[h]:
                if (i, j) in covered:
                    continue
                s = 0
                while i - s > 0 and j - s > 0 and a[i - s - 1].key == b[j - s - 1].key:
                    s += 1
                e = 0
                while i + e < len(a) and j + e < len(b) and a[i + e].key == b[j + e].key:
                    e += 1
                covered.update((i - s + n, j - s + n) for n in range(s + e))
                if s + e >= K:
                    runs.append((i - s, j - s, s + e))
    return sorted(set(runs))


def _near_regions(a, b, runs) -> list[tuple[int, int, int, int, float]]:
    """Join runs that lie on nearly the same diagonal, then check the joined text."""
    regions = []
    pending = sorted(runs)
    used = [False] * len(pending)
    for n, (i, j, length) in enumerate(pending):
        if used[n]:
            continue
        used[n] = True
        i0, j0, i1, j1, count = i, j, i + length, j + length, 1
        for m in range(n + 1, len(pending)):
            x, y, l = pending[m]
            if used[m] or x - i1 > 14:
                continue
            if -4 <= x - i1 <= 12 and -4 <= y - j1 <= 12 and abs((x - i1) - (y - j1)) <= 6:
                used[m] = True
                i1, j1, count = max(i1, x + l), max(j1, y + l), count + 1
        regions.append((i0, i1, j0, j1, count))
    out = []
    for i0, i1, j0, j1, count in regions:
        i0, i1, j0, j1 = _grow(a, b, i0, i1, j0, j1)
        ratio = Levenshtein.normalized_similarity([t.key for t in a[i0:i1]], [t.key for t in b[j0:j1]])
        out.append((i0, i1, j0, j1, ratio))
    return out


def _similar(x: str, y: str) -> bool:
    return x == y or (len(x) > 3 and len(y) > 3 and fuzz.ratio(x, y) >= 72)


def _grow(a, b, i0, i1, j0, j1):
    """Extend both ends while neighbouring words still mostly agree."""
    misses = 0
    i, j, bi, bj = i0, j0, i0, j0
    while i > 0 and j > 0 and misses < 3:
        i, j = i - 1, j - 1
        if _similar(a[i].key, b[j].key):
            bi, bj, misses = i, j, 0
        elif i > 0 and _similar(a[i - 1].key, b[j].key) and len(b[j].key) > 2:
            i, misses = i - 1, misses + 1
            bi, bj = i, j
        elif j > 0 and _similar(a[i].key, b[j - 1].key) and len(a[i].key) > 2:
            j, misses = j - 1, misses + 1
            bi, bj = i, j
        else:
            misses += 1
    misses = 0
    i, j, ei, ej = i1, j1, i1, j1
    while i < len(a) and j < len(b) and misses < 3:
        if _similar(a[i].key, b[j].key):
            ei, ej, misses = i + 1, j + 1, 0
        elif i + 1 < len(a) and _similar(a[i + 1].key, b[j].key) and len(b[j].key) > 2:
            i, misses = i + 1, misses + 1
            ei, ej = i + 1, j + 1
        elif j + 1 < len(b) and _similar(a[i].key, b[j + 1].key) and len(a[i].key) > 2:
            j, misses = j + 1, misses + 1
            ei, ej = i + 1, j + 1
        else:
            misses += 1
        i, j = i + 1, j + 1
    return bi, ei, bj, ej


@dataclass(frozen=True)
class Prepared:
    """Everything about a document that does not depend on what it is compared with."""

    toks: list[Token]
    prints: dict[int, list[int]]
    spans: np.ndarray       # window word spans, shape (n, 2)
    signatures: np.ndarray  # MinHash of each window, shape (n, MINHASH_PERM)


_PERM = np.random.default_rng(1).integers(1, 2**61, (2, MINHASH_PERM), dtype=np.uint64) | np.uint64(1)


@lru_cache(maxsize=2000)
def prepare(text: str) -> Prepared:
    toks = tokens(text)
    spans = _windows(toks)
    signatures = np.empty((len(spans), MINHASH_PERM), np.uint32)
    if spans:
        joined = " ".join(t.key for t in toks)
        chars = np.array([ord(c) for c in joined], np.uint64)
        offsets = np.cumsum([0] + [len(t.key) + 1 for t in toks])
        with np.errstate(over="ignore"):
            grams = np.zeros(max(1, len(chars) - 4), np.uint64)
            for k in range(min(5, len(chars))):
                grams = grams * np.uint64(1099511628211) + chars[k : k + len(grams)]
            grams ^= grams >> np.uint64(29)
            hashed = (grams[None] * _PERM[0][:, None] + _PERM[1][:, None]) >> np.uint64(32)
        for n, (s, e) in enumerate(spans):
            x, y = offsets[s], max(offsets[s] + 1, offsets[e] - 5)
            signatures[n] = hashed[:, x:y].min(axis=1)
    return Prepared(toks, winnow(toks), np.array(spans, int).reshape(-1, 2), signatures)


def _windows(toks: list[Token]) -> list[tuple[int, int]]:
    if len(toks) <= SHINGLE_WORDS:
        return [(0, len(toks))] if len(toks) >= MIN_NEAR else []
    starts = list(range(0, len(toks) - SHINGLE_WORDS + 1, SHINGLE_STEP))
    if starts[-1] != len(toks) - SHINGLE_WORDS:
        starts.append(len(toks) - SHINGLE_WORDS)
    return [(s, s + SHINGLE_WORDS) for s in starts]


def _window_matches(mine: Prepared, theirs: Prepared) -> list[tuple[int, int, int, int, float]]:
    """Windows whose MinHash agrees, confirmed by fuzzy matching."""
    if not len(mine.spans) or not len(theirs.spans):
        return []
    agreement = (mine.signatures[:, None] == theirs.signatures[None]).mean(axis=2)
    found = []
    for i, j in zip(*np.nonzero(agreement >= JACCARD_THRESHOLD)):
        (s, e), (x, y) = mine.spans[i].tolist(), theirs.spans[j].tolist()
        left = " ".join(t.key for t in mine.toks[s:e])
        score = fuzz.ratio(left, " ".join(t.key for t in theirs.toks[x:y]), score_cutoff=WINDOW_RATIO)
        if score:
            found.append((s, e, x, y, score / 100))
            continue
        # Windows may be offset: compare inside a slightly wider stretch.
        x, y = max(0, x - SHINGLE_STEP), min(len(theirs.toks), y + SHINGLE_STEP)
        score = fuzz.partial_ratio(left, " ".join(t.key for t in theirs.toks[x:y]), score_cutoff=WINDOW_RATIO + 4)
        if score:
            found.append((s, e, x, y, score / 100))
    return found


def _merge_windows(items):
    items.sort()
    merged = []
    for s, e, x, y, score in items:
        for m in merged:
            if s <= m[1] and x <= m[3] + 2 and y >= m[2] - 2:
                m[1], m[2], m[3], m[4] = max(m[1], e), min(m[2], x), max(m[3], y), max(m[4], score)
                break
        else:
            merged.append([s, e, x, y, score])
    return merged


_QUOTED = re.compile(r"(?:(?<=^)|(?<=[\s(\[,:;-]))[\"\u201c](?=\S)((?:(?!\n\s*\n)[^\"\u201c\u201d]){12,1200})(?<=\S)[\"\u201d]", re.M)


def quoted_spans(text: str) -> list[tuple[int, int]]:
    """Passages in double quotation marks. An opening mark must look like one, so a
    stray or unclosed mark does not turn ordinary text into a quotation."""
    return [m.span() for m in _QUOTED.finditer(text)]


def citation_near(text: str, start: int, end: int) -> bool:
    tail = text[max(0, start - 60) : min(len(text), end + 60)]
    return bool(re.search(r"\([A-Z][\w .,&'-]{1,60}\d{4}[a-z]?(?:, p+\. ?\d+)?\)|\([A-Z][A-Za-z'-]+ \d+\)|\[\d{1,3}\]", tail))


def _prompt_share(words: list[str], prompt: list[str]) -> float:
    """Share of the passage that repeats the assignment wording, in runs of two or more words."""
    from rapidfuzz.distance import LCSseq

    blocks = LCSseq.opcodes(words, prompt).as_matching_blocks()
    return sum(block.size for block in blocks if block.size >= 2) / len(words)


def _discount(text, start, end, prompt_tokens, toks, kind="near") -> str | None:
    inside = [t.key for t in toks if t.start >= start and t.end <= end]
    for s, e in quoted_spans(text):
        if min(end, e) - max(start, s) > 0.8 * (end - start):
            return "quotation" if not citation_near(text, start, end) else "cited quotation"
    # Identical wording needs to be mostly the question itself before it is set aside.
    if len(prompt_tokens) >= 4 and inside and _prompt_share(inside, prompt_tokens) > (0.7 if kind == "exact" else 0.4):
        return "assignment prompt"
    return None


def compare(text: str, sources: list[Source], prompt: str = "", embed=None, vectors=None) -> Result:
    """`vectors(source)` may supply stored sentence vectors, as `sentence_vectors` returns them."""
    mine = prepare(text)
    a, fa = mine.toks, mine.prints
    ready = {s.id: prepare(s.text) for s in sources}
    source_tokens = {sid: p.toks for sid, p in ready.items()}
    prints = {sid: p.prints for sid, p in ready.items()}
    # Phrases found in many documents say nothing about copying between two of them.
    spread: dict[int, int] = defaultdict(int)
    for fp in prints.values():
        for h in fp:
            spread[h] += 1
    limit = max(4, 0.08 * len(sources))
    common = {h for h, n in spread.items() if n >= limit}
    prompt_tokens = [t.key for t in tokens(prompt)]
    by_id = {s.id: s for s in sources}
    matches: list[Match] = []

    def add(kind, sid, i0, i1, j0, j1, score):
        b, s = source_tokens[sid], by_id[sid]
        start, end, x, y = a[i0].start, a[i1 - 1].end, b[j0].start, b[j1 - 1].end
        matches.append(Match(kind, start, end, sid, s.title, s.kind, x, y, text[start:end], s.text[x:y], i1 - i0, round(float(score), 3), _discount(text, start, end, prompt_tokens, a, kind)))

    for s in sources:
        b = source_tokens[s.id]
        runs = _exact_runs(a, b, fa, prints[s.id], common)
        spans = []
        for i0, i1, j0, j1, ratio in _near_regions(a, b, runs):
            longest = max((l for i, j, l in runs if i >= i0 and i + l <= i1 and j >= j0), default=0)
            if ratio >= 0.97 and i1 - i0 >= MIN_EXACT:
                spans.append(("exact", i0, i1, j0, j1, 1.0 if ratio > 0.995 else ratio))
            elif longest >= max(MIN_EXACT, 0.75 * (i1 - i0)):
                # Mostly one identical passage: report that passage, not its edges.
                i, j, l = max((r for r in runs if r[0] >= i0 and r[0] + r[2] <= i1), key=lambda r: r[2])
                spans.append(("exact", i, i + l, j, j + l, 1.0))
            elif i1 - i0 >= MIN_NEAR and ratio >= (NEAR_RATIO if i1 - i0 >= 20 else 0.8):
                spans.append(("near", i0, i1, j0, j1, ratio))
            elif longest >= MIN_EXACT:
                i, j, l = max((r for r in runs if r[0] >= i0 and r[0] + r[2] <= i1), key=lambda r: r[2])
                spans.append(("exact", i, i + l, j, j + l, 1.0))
        for i0, i1, j0, j1, score in _merge_windows(_window_matches(mine, ready[s.id])):
            if not any(min(i1, q) - max(i0, p) > 0.4 * (i1 - i0) for _, p, q, *_ in spans):
                spans.append(("near", i0, i1, j0, j1, score))
        for kind, i0, i1, j0, j1, score in _drop_nested(spans):
            add(kind, s.id, i0, i1, j0, j1, score)

    if embed is not None and sources:
        _meaning(text, sources, embed, vectors or (lambda source: sentence_vectors(source.text, embed)), matches, prompt_tokens, a)

    covered = np.zeros(len(text) + 1, bool)
    for m in matches:
        if m.type != "meaning" and not m.discounted:
            covered[m.start : m.end] = True
    matched = sum(1 for t in a if covered[t.start])
    matches.sort(key=lambda m: (m.discounted is not None, {"exact": 0, "near": 1, "meaning": 2}[m.type], -m.words))
    kinds = {k: sum(s.kind == k for s in sources) for k in ("reference", "assignment")}
    return Result(matches, {**kinds, "internet": False, "meaning_search": embed is not None}, matched, len(a), len(common))


def _drop_nested(spans):
    spans.sort(key=lambda s: (-(s[2] - s[1]), s[0] != "exact"))
    kept = []
    for s in spans:
        if not any(s[1] >= k[1] and s[2] <= k[2] and abs(s[3] - k[3]) < 60 for k in kept):
            kept.append(s)
    return sorted(kept, key=lambda s: s[1])


def sentence_vectors(text: str, embed) -> tuple[list[tuple[int, int]], np.ndarray]:
    """Spans and vectors of the sentences long enough to compare by meaning."""
    spans = [(s, e) for s, e in sentences(text) if len(tokens(text[s:e])) >= 8]
    return spans, embed([text[s:e] for s, e in spans]) if spans else np.zeros((0, 1), np.float32)


def _meaning(text, sources, embed, vectors, matches, prompt_tokens, a):
    """Best semantic counterpart for each sentence, if it is close enough."""
    mine, left = sentence_vectors(text, embed)
    if not mine:
        return
    taken = [(m.start, m.end) for m in matches if m.type != "meaning"]
    best: dict[int, tuple[float, Source, tuple[int, int]]] = {}
    for s in sources:
        theirs, right = vectors(s)
        if not theirs:
            continue
        scores = left @ right.T
        for i in range(len(mine)):
            j = int(scores[i].argmax())
            if scores[i, j] >= MEANING_THRESHOLD and scores[i, j] > best.get(i, (0,))[0]:
                best[i] = (float(scores[i, j]), s, theirs[j])
    for i, (score, s, (x, y)) in best.items():
        start, end = mine[i]
        if any(min(end, q) - max(start, p) > 0.4 * (end - start) for p, q in taken):
            continue
        matches.append(Match("meaning", start, end, s.id, s.title, s.kind, x, y, text[start:end], s.text[x:y], len(tokens(text[start:end])), round(score, 3), _discount(text, start, end, prompt_tokens, a)))
