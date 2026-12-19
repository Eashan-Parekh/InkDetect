"""Tokens and sentences with character offsets, shared by every analysis."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

_WORD = re.compile(r"[^\W_]+(?:['\u2019\-][^\W_]+)*", re.UNICODE)


@dataclass(frozen=True)
class Token:
    key: str
    start: int
    end: int


def tokens(text: str) -> list[Token]:
    return [Token(_key(m.group()), m.start(), m.end()) for m in _WORD.finditer(text)]


def _key(word: str) -> str:
    return unicodedata.normalize("NFKC", word).replace("\u2019", "'").lower()


def word_count(text: str) -> int:
    return sum(1 for _ in _WORD.finditer(text))


@lru_cache(maxsize=1)
def nlp():
    import spacy

    return spacy.load("en_core_web_sm", disable=["ner"])


def sentences(text: str) -> list[tuple[int, int]]:
    """Sentence spans. Blank lines always end a sentence."""
    spans: list[tuple[int, int]] = []
    for block in re.finditer(r"(?:[^\n]|\n(?!\s*\n))+", text):
        # Line breaks inside a paragraph come from the page, not the writer.
        doc = nlp()(block.group().replace("\n", " "))
        for sent in doc.sents:
            start, end = block.start() + sent.start_char, block.start() + sent.end_char
            while start < end and text[start].isspace():
                start += 1
            while end > start and text[end - 1].isspace():
                end -= 1
            if _WORD.search(text[start:end]):
                spans.append((start, end))
    return spans


_COMMON = frozenset("the be to of and a in that have i it for not on with he as you do at this but his by from they we say her she or an will my one all would there their what so up out if about who get which go me when make can like no just him know take people into year your good some could them see other than then now look only come its over think also back after use two how our work first well way even new want because any these give day most us is are was were has had been".split())


def looks_english(text: str) -> bool:
    """Cheap language gate: share of very common English words."""
    words = [t.key for t in tokens(text)]
    if len(words) < 20:
        return False
    ascii_share = sum(w.isascii() for w in words) / len(words)
    return ascii_share > 0.9 and sum(w in _COMMON for w in words) / len(words) > 0.22
