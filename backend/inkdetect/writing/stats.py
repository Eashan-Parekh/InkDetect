"""Descriptive writing statistics.

These describe a piece of writing. They are not evidence of who or what wrote
it, they never feed the AI-writing state, and each carries a plain explanation
and an innocent reason it might look unusual.
"""

from __future__ import annotations

import re
from collections import Counter

import numpy as np

from ..text import nlp, sentences, tokens

VERSION = "writing-1"

TRANSITIONS = [
    "in addition", "for example", "for instance", "in conclusion", "on the other hand", "as a result", "in contrast", "in other words", "in fact", "of course",
    "first of all", "to begin with", "to start off", "last but not least", "to sum up", "in summary", "at the same time", "even though", "after that", "due to",
    "however", "therefore", "furthermore", "moreover", "additionally", "consequently", "nevertheless", "nonetheless", "meanwhile", "similarly", "likewise", "thus",
    "hence", "firstly", "secondly", "thirdly", "lastly", "finally", "although", "because", "also", "instead", "otherwise", "overall", "ultimately", "besides", "then", "next",
]
_TRANSITION = re.compile(r"\b(" + "|".join(sorted(map(re.escape, TRANSITIONS), key=len, reverse=True)) + r")\b", re.I)
_STOP = frozenset("the a an and or but of to in on for with at by from is are was were be been it its this that these those i you he she we they them his her their our my your as if so not do does did have has had will would can could should there here what which who when how than then just all some any more most very about up out into over".split())


def mattr(words: list[str], window: int = 50) -> float | None:
    """Moving-average type-token ratio: stable across lengths, unlike the plain ratio."""
    if len(words) < window + 20:
        return None
    counts = Counter(words[:window])
    ratios = [len(counts)]
    for i in range(window, len(words)):
        counts[words[i]] += 1
        counts[words[i - window]] -= 1
        if not counts[words[i - window]]:
            del counts[words[i - window]]
        ratios.append(len(counts))
    return float(np.mean(ratios) / window)


def repeated(text: str, toks, minimum: int = 3) -> list[dict]:
    """Phrases of three to six words used at least `minimum` times, longest first."""
    keys = [t.key for t in toks]
    found: list[dict] = []
    for n in range(6, 2, -1):
        places: dict[tuple, list[int]] = {}
        for i in range(len(keys) - n + 1):
            gram = tuple(keys[i : i + n])
            if sum(w not in _STOP for w in gram) >= 2:
                places.setdefault(gram, []).append(i)
        for gram, at in places.items():
            distinct = [p for k, p in enumerate(at) if k == 0 or p - at[k - 1] >= n]
            phrase = " ".join(gram)
            if len(distinct) >= minimum and not any(phrase in f["phrase"] and f["count"] >= len(distinct) for f in found):
                found.append({"phrase": phrase, "count": len(distinct), "spans": [[toks[p].start, toks[p + n - 1].end] for p in distinct]})
    kept: list[dict] = []
    for f in sorted(found, key=lambda f: (-f["count"], -len(f["phrase"]))):
        if not any(f["phrase"] in k["phrase"] or k["phrase"] in f["phrase"] for k in kept):
            kept.append(f)
    return kept[:8]


def _measure(text: str, spans) -> dict:
    lengths, depths, clauses = [], [], []
    for s, e in spans:
        doc = nlp()(text[s:e].replace("\n", " "))
        words = [t for t in doc if t.is_alpha or t.like_num]
        if not words:
            continue
        lengths.append(len(words))
        depths.append(float(np.mean([abs(t.i - t.head.i) for t in words if t.head is not t] or [0])))
        clauses.append(1 + sum(t.dep_ in ("advcl", "ccomp", "xcomp", "relcl", "acl", "csubj") or (t.dep_ == "conj" and t.pos_ in ("VERB", "AUX")) for t in doc))
    return {"lengths": lengths, "distance": depths, "clauses": clauses}


def analyse(text: str) -> dict:
    toks = tokens(text)
    words = [t.key for t in toks]
    spans = sentences(text)
    measured = _measure(text, spans)
    lengths = measured["lengths"]
    hidden: list[dict] = []
    items: list[dict] = []

    def need(name, have, want, unit):
        if have < want:
            hidden.append({"name": name, "reason": f"Needs at least {want} {unit}; this text has {have}."})
            return False
        return True

    if need("Sentence length", len(lengths), 5, "sentences"):
        edges = [0, 5, 10, 15, 20, 25, 30, 40, 10**6]
        labels = ["1-5", "6-10", "11-15", "16-20", "21-25", "26-30", "31-40", "41+"]
        counts = [sum(a < n <= b for n in lengths) for a, b in zip(edges, edges[1:])]
        items.append({
            "id": "sentence_length", "name": "Sentence length",
            "value": f"{np.median(lengths):.0f} words is typical", "detail": f"From {min(lengths)} to {max(lengths)} words across {len(lengths)} sentences.",
            "histogram": [{"label": l, "count": c} for l, c in zip(labels, counts)],
            "explanation": "How long the sentences are and how much they vary.",
            "innocent": "Very long sentences often come from missing full stops. Even lengths are common in writing taught with a fixed paragraph structure.",
        })
    if need("Sentence complexity", len(lengths), 5, "sentences"):
        items.append({
            "id": "complexity", "name": "Sentence complexity",
            "value": f"{np.mean(measured['clauses']):.1f} clauses per sentence", "detail": f"Linked words sit {np.mean(measured['distance']):.1f} words apart on average.",
            "explanation": "How many ideas are joined in one sentence, estimated by a grammar parser.",
            "innocent": "The parser makes mistakes on unpunctuated or misspelled text. Strong writers and translated thinking both raise this number.",
        })
    if need("Vocabulary variety", len(words), 70, "words"):
        value = mattr(words)
        items.append({
            "id": "vocabulary", "name": "Vocabulary variety",
            "value": f"{value * 50:.0f} different words in every 50", "detail": "Averaged over the whole text, so length does not change it.",
            "explanation": "How often words are reused within a short stretch.",
            "innocent": "Reading widely, using a thesaurus or writing on a familiar topic all increase variety. Varied or advanced vocabulary is not a warning sign.",
        })
    if need("Repeated phrases", len(words), 100, "words"):
        found = repeated(text, toks)
        items.append({
            "id": "repetition", "name": "Repeated phrases",
            "value": f"{len(found)} repeated {'phrase' if len(found) == 1 else 'phrases'}" if found else "None found", "detail": "Phrases of three or more words used at least three times.",
            "phrases": found,
            "explanation": "Wording that comes back several times.",
            "innocent": "Students often repeat the question or a key term on purpose, and many are taught to.",
        })
    if need("Linking words", len(words), 100, "words"):
        hits = Counter(m.group(1).lower() for m in _TRANSITION.finditer(text))
        total = sum(hits.values())
        items.append({
            "id": "transitions", "name": "Linking words",
            "value": f"{100 * total / len(words):.1f} per 100 words", "detail": ", ".join(f"{w} ({n})" for w, n in hits.most_common(6)) or "None found.",
            "explanation": "Words and phrases that join ideas, such as however or for example.",
            "innocent": "Many students are taught lists of linking words and told to use them.",
        })
    if need("Consistency between sections", len(words), 240, "words") and need("Consistency between sections", len(lengths), 9, "sentences"):
        items.append(_consistency(text, spans))
    return {"version": VERSION, "words": len(words), "sentences": len(lengths), "paragraphs": len([p for p in re.split(r"\n\s*\n", text) if p.strip()]), "items": items, "hidden": hidden}


def _consistency(text: str, spans) -> dict:
    """Compare the opening, middle and closing thirds on three simple measures."""
    sizes = np.cumsum([len(tokens(text[s:e])) for s, e in spans])
    cuts = [int(np.searchsorted(sizes, sizes[-1] * f)) + 1 for f in (1 / 3, 2 / 3)]
    sections = []
    for name, part in zip(("Opening", "Middle", "Closing"), (spans[: cuts[0]], spans[cuts[0] : cuts[1]], spans[cuts[1] :])):
        if not part:
            continue
        words = [t.key for s, e in part for t in tokens(text[s:e])]
        sections.append({
            "name": name, "start": part[0][0], "end": part[-1][1], "words": len(words),
            "sentence_length": round(len(words) / len(part), 1),
            "variety": round((mattr(words) or len(set(words[:50])) / max(1, min(50, len(words)))) * 50),
            "word_length": round(float(np.mean([len(w) for w in words])), 1),
        })
    return {
        "id": "consistency", "name": "Consistency between sections",
        "value": "Compared by thirds", "detail": "Differences between sections are normal in student writing.",
        "sections": sections,
        "explanation": "Whether the opening, middle and closing read alike on simple measures.",
        "innocent": "Introductions and conclusions are usually planned more carefully than the middle. Running out of time changes the ending.",
    }
