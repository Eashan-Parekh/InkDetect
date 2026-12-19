"""Changes applied to essays to imitate real use. Each takes (id, text) and is repeatable."""
import json, pathlib, random, re, sys, zlib
from functools import lru_cache
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
from inkdetect.ocr.merge import known
from inkdetect.ocr.textmetrics import loose
WORD = re.compile(r"[A-Za-z']+")

@lru_cache(maxsize=1)
def confusions():
    """Letter-level mistakes measured on development handwriting (eval/ocr_confusions.py)."""
    return json.loads((ROOT / "eval/work/confusions.json").read_text())

def _misread(word, rng):
    c = confusions(); kinds = c["edit_kinds"]; out = list(word)
    for _ in range(rng.choices(range(1, len(c["edits_per_word"]) + 1), c["edits_per_word"])[0]):
        if not out: break
        kind = rng.choices(list(kinds), kinds.values())[0]; i = rng.randrange(len(out)); ch = out[i].lower()
        if kind == "replace" and ch in c["replace"]: out[i] = rng.choices(list(c["replace"][ch]), c["replace"][ch].values())[0]
        elif kind == "delete" and len(out) > 1: out.pop(i)
        elif kind == "insert": out.insert(i, rng.choices(list(c["insert"]), c["insert"].values())[0])
    return "".join(out)

def reading_errors(rate):
    """Handwriting-style misreadings in about `rate` of the words, including lost words."""
    def change(i, text):
        rng = random.Random(zlib.crc32(f"{i}-{rate}".encode())); lost = confusions()["missing_share"]
        def one(m):
            if rng.random() > rate: return m.group()
            return "" if rng.random() < lost else _misread(m.group(), rng)
        return re.sub(r"[ \t]{2,}", " ", WORD.sub(one, text))
    return change

@lru_cache(maxsize=1)
def checker():
    from AppKit import NSSpellChecker
    return NSSpellChecker.sharedSpellChecker()

@lru_cache(maxsize=200000)
def _fix(word):
    from Foundation import NSMakeRange
    if known(word): return word
    g = checker().correctionForWordRange_inString_language_inSpellDocumentWithTag_(NSMakeRange(0, len(word)), word, "en_US", 0)
    if not g:
        options = checker().guessesForWordRange_inString_language_inSpellDocumentWithTag_(NSMakeRange(0, len(word)), word, "en_US", 0)
        g = options[0] if options else word
    return str(g)

def corrected_spelling(i, text):
    """What a reader that silently tidies spelling would produce."""
    return WORD.sub(lambda m: _fix(m.group()) if len(m.group()) > 2 and m.group() == m.group().lower() else m.group(), text)

def light_edit(i, text):
    """A student's light edits to AI text: contractions, dropped commas, a few simpler words,
    one sentence in ten removed, and an occasional typing slip."""
    rng = random.Random(zlib.crc32(i.encode()))
    for a, b in {"do not": "don't", "does not": "doesn't", "it is": "it's", "cannot": "can't", "is not": "isn't", "utilize": "use", "numerous": "many", "individuals": "people", "Furthermore,": "Also,", "Moreover,": "Also,", "Additionally,": "Also,", "However,": "But", "significant": "big", "essential": "important", "crucial": "important", "enhance": "improve", "In conclusion,": "To sum up,"}.items():
        text = re.sub(rf"\b{re.escape(a)}", lambda m: b if rng.random() < .8 else m.group(), text)
    text = re.sub(r",", lambda m: "" if rng.random() < .35 else ",", text)
    parts = re.split(r"(?<=[.!?])\s+", text); text = " ".join(p for p in parts if rng.random() > .1 or len(parts) < 5)
    def slip(m):
        w = m.group()
        if len(w) < 5 or rng.random() > .015: return w
        k = rng.randrange(1, len(w) - 2); return w[:k] + w[k + 1] + w[k] + w[k + 2:]
    return WORD.sub(slip, text)
