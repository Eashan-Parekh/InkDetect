import pytest
from conftest import ESSAY

from inkdetect.ocr import merge, vlm
from inkdetect.ocr.textmetrics import align, cer, loose, wer
from inkdetect.similarity.engine import Source, compare
from inkdetect.text import looks_english, sentences, tokens
from inkdetect.writing.stats import analyse

OTHER = "Completely different words about volcanoes, rivers and the history of sailing ships fill this unrelated paragraph. " * 6


def test_error_rates():
    assert cer("the cat", "the cat") == (0, 7) and cer("the cat", "the car")[0] == 1 and wer("the cat sat", "the cat")[0] == 1
    assert cer("it\u2019s", "it's")[0] == 0


def test_alignment_pairs_similar_words():
    assert align(["I", "beleive", "you"], ["I", "believe", "in", "you"]) == [(0, 0), (1, 1), (None, 2), (2, 3)]


@pytest.mark.parametrize("raw,shown", [("3^{rd}", "3rd"), (r"\frac{1}{2}", "1/2"), (r"\times", "x"), ("plain", "plain"), (r"50\%", "50%"), ("snake_case", "snake_case"), (r"\checkmark", "")])
def test_second_reader_markup_is_removed(raw, shown):
    assert vlm.tidy(raw) == shown


def test_second_reader_loops_are_cut():
    words = vlm._words([("The end. ", 0.9)] + [("and so on ", 0.9)] * 40)
    assert len(vlm._drop_loops(words)) == 5


def test_money_survives():
    assert [w.text for w in vlm._words([("It cost $500 and $20.", 1.0)])] == ["It", "cost", "$500", "and", "$20."]


def _first(*words):
    return [merge.PrimaryWord(w, w, [0.1 * i, 0.1, 0.1 * i + 0.08, 0.14], 0, i == 0, False) for i, w in enumerate(words)]


def _second(*words, prob=0.99):
    return [vlm.VlmWord(w, prob, i == 0, False) for i, w in enumerate(words)]


def test_disagreement_is_marked_and_the_other_reading_is_kept():
    second = _second("the", "house", "ran")
    second[1].prob = 0.5
    words, _ = merge.combine(_first("the", "horse", "ran"), second, 500)
    assert words[1].u and words[1].alt == "horse" and not words[0].u and words[0].alt is None


def test_words_only_the_first_reader_saw_are_reported_as_possibly_missing():
    from inkdetect.ocr.pipeline import possibly_missing

    words, page = merge.combine(_first("the", "horse", "ran", "over", "the", "hill", "today"), _second("the", "horse", "today"), 500)
    assert [w.t for w in words] == ["the", "horse", "today"]
    (gap,) = possibly_missing(page["first_only"])
    assert gap["t"] == "ran over the hill" and gap["after"] == 1
    assert possibly_missing([{"t": "xq", "b": [0, 0, 1, 1], "after": 0}, {"t": "zzv", "b": [0, 0, 1, 1], "after": 0}]) == []


def test_merging_survives_empty_readings():
    assert merge.combine([], [], 500)[0] == [] and merge.combine(_first("only"), None, 500)[0][0].t == "only"


def test_offsets_point_at_the_text():
    text = "First, it\u2019s here.\n\nSecond one\u2014there!"
    assert [text[t.start : t.end] for t in tokens(text)] == ["First", "it\u2019s", "here", "Second", "one", "there"]
    assert [text[a:b] for a, b in sentences(text)][0].startswith("First")


def test_language_check():
    assert looks_english(ESSAY) and not looks_english("Wir gehen heute in die Schule und lernen viele neue Dinge. " * 5)


def test_copied_passage_is_found_with_its_source():
    passage = "the library was the only warm building near our street and it stayed open late for everyone"
    r = compare(OTHER + passage + ". " + OTHER, [Source("s", "Notes", "reference", "Opening words here. " + passage + ". More words follow.")])
    best = r.matches[0]
    assert best.type == "exact" and "warm building" in best.excerpt and best.source_id == "s"


def test_unrelated_texts_do_not_match():
    assert [m for m in compare(ESSAY, [Source("s", "Other", "reference", OTHER)]).matches if not m.discounted] == []


def test_quotations_and_the_assignment_question_are_discounted():
    quote = "four score and seven years ago our fathers brought forth on this continent a new nation"
    quoted = compare(f'{OTHER} As Lincoln said, "{quote}" (Lincoln, 1863). {OTHER}', [Source("s", "Speech", "reference", quote + " conceived in liberty.")])
    assert quoted.matches and all(m.discounted for m in quoted.matches)
    question = "should the town council keep the public library open on sundays for families who work during the week"
    asked = compare(f"{question}. {OTHER}", [Source("s", "Classmate", "assignment", f"{question}. Entirely separate answer text goes here.")], prompt=question)
    assert all(m.discounted for m in asked.matches)


def test_writing_measures_need_enough_text():
    short = analyse("One short sentence only.")
    assert short["items"] == [] and len(short["hidden"]) >= 5 and all(h["reason"] for h in short["hidden"])
    full = analyse(" ".join([ESSAY] * 3))
    assert {i["id"] for i in full["items"]} >= {"sentence_length", "vocabulary", "repetition", "consistency"}
    assert all(i["explanation"] and i["innocent"] for i in full["items"])


def test_empty_text_everywhere():
    assert analyse("")["words"] == 0 and compare("", []).matches == [] and loose("...") == ""


def test_meaning_matches_need_several_sentences_in_order():
    import numpy as np

    from inkdetect.similarity.engine import meaning_chains

    base = np.full((6, 6), 0.6)
    assert meaning_chains(base) == []
    one = base.copy(); one[2, 3] = 0.97
    assert meaning_chains(one) == []                     # one alike sentence is not enough
    ordered = base.copy(); ordered[[1, 2, 4], [0, 1, 3]] = 0.84
    assert meaning_chains(ordered)[0][0] == [(1, 0), (2, 1), (4, 3)]
    backwards = base.copy(); backwards[[1, 2, 3], [4, 3, 2]] = 0.84
    assert meaning_chains(backwards) == []
    pair = base.copy(); pair[[1, 2], [1, 2]] = 0.9
    assert meaning_chains(pair)[0][0] == [(1, 1), (2, 2)]


def test_a_paragraph_mark_moves_to_the_word_that_starts_the_line():
    from inkdetect.ocr.merge import PrimaryWord, combine, to_text
    from inkdetect.ocr.vlm import VlmWord

    box = lambda x: [x, 0.1, x + 0.1, 0.12]
    first = [PrimaryWord(text="Ourtown", raw=None, box=box(0.1), row=0, para=True, line=True, conf=1.0), PrimaryWord(text="should", raw=None, box=box(0.3), row=0, para=False, line=False, conf=1.0)]
    second = [VlmWord("Our", 0.9, True, False), VlmWord("town", 0.9, False, False), VlmWord("should", 0.9, False, False)]
    words, _ = combine(first, second, 1.0)
    assert to_text(words) == "Our town should"
