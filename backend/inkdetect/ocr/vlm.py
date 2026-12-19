"""Second reader: a local vision-language OCR model run through MLX.

These models read handwriting well but may tidy up spelling or invent text, so
their output is only ever compared with the primary reading, never swapped in
silently. See `ocr.merge`.
"""

from __future__ import annotations

import gc
import re
import threading
from dataclasses import dataclass

from PIL import Image

from ..config import MODELS

PROMPTS = {
    "paddleocr-vl": "OCR:",
    "qwen3-vl": (
        "Transcribe all the handwritten and printed text in this image exactly as written, line by line. "
        "Keep every spelling mistake, grammar mistake and missing word. Do not correct, complete, translate or describe anything. "
        "Output only the transcription."
    ),
}
MAX_SIDE = {"paddleocr-vl": 1800, "qwen3-vl": 1600}

_lock = threading.Lock()
CACHE_BYTES = 1024 * 1024 * 1024
_loaded: dict = {}


def available(name: str) -> bool:
    return (MODELS / name / "model.safetensors").exists()


def unload() -> None:
    import mlx.core as mx

    with _lock:
        _loaded.clear()
        gc.collect()
        mx.clear_cache()


@dataclass
class VlmWord:
    text: str
    prob: float       # lowest probability among the word's tokens
    line_start: bool
    gap_before: bool  # a blank line came before this word


def transcribe(image: Image.Image, name: str = "paddleocr-vl", max_tokens: int = 1600, should_stop=None) -> list[VlmWord]:
    import mlx.core as mx
    from mlx_vlm import load, stream_generate
    from mlx_vlm.prompt_utils import apply_chat_template

    with _lock:
        mx.set_cache_limit(CACHE_BYTES)
        if name not in _loaded:
            _loaded.clear()
            gc.collect()
            _loaded[name] = load(str(MODELS / name), trust_remote_code=False)
        model, processor = _loaded[name]
        view = image.convert("RGB")
        if max(view.size) > MAX_SIDE[name]:
            view = view.copy()
            view.thumbnail((MAX_SIDE[name], MAX_SIDE[name]), Image.LANCZOS)
        prompt = apply_chat_template(processor, model.config, PROMPTS[name], num_images=1)
        pieces: list[tuple[str, float]] = []
        recent: list[int] = []
        for step in stream_generate(model, processor, prompt, [view], max_tokens=max_tokens, temperature=0.0):
            prob = 1.0
            if step.logprobs is not None and step.token is not None:
                prob = float(mx.exp(step.logprobs.reshape(-1)[step.token]))
            pieces.append((step.text, prob))
            recent.append(step.token)
            if len(recent) % 32 == 0 and (_looping(recent) or (should_stop and should_stop())):
                break
        mx.clear_cache()
    return _drop_loops(_words(pieces))


def plain(words: list[VlmWord]) -> str:
    out = ""
    for w in words:
        out += ("\n\n" if w.gap_before else "\n" if w.line_start else " ") + w.text if out else w.text
    return out


def _looping(tokens: list[int]) -> bool:
    tail = tokens[-240:]
    for size in range(1, 41):
        if len(tail) >= size * 6 and all(tail[-k] == tail[-k - size] for k in range(1, size * 5 + 1)):
            return True
    return False


_SYMBOLS = {"times": "x", "cdot": ".", "rightarrow": "->", "Rightarrow": "=>", "to": "->", "leftarrow": "<-", "div": "/", "pm": "+-", "leq": "<=", "geq": ">=", "neq": "!=", "approx": "~", "checkmark": "", "bullet": "-", "circ": "\u00b0", "ldots": "...", "dots": "...", "quad": "", "therefore": "", "degree": "\u00b0"}


def tidy(word: str) -> str:
    """Turn the typesetting marks this reader adds back into what is on the page."""
    if not re.search(r"[\\^_{}]", word):
        return word
    word = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"\1/\2", word)
    word = re.sub(r"\\(?:text|mathrm|mathbf|underline|overline|textbf|textit|underset|boxed)\{([^{}]*)\}", r"\1", word)
    word = re.sub(r"[\^_]\{([^{}]*)\}", r"\1", word)
    word = re.sub(r"\\([A-Za-z]+)", lambda m: _SYMBOLS.get(m.group(1), m.group(1)), word)
    word = re.sub(r"\\([%$&#_{}])", r"\1", word)
    return re.sub(r"[{}]|(?<=\w)\^(?=\w)", "", word)


def _words(pieces: list[tuple[str, float]]) -> list[VlmWord]:
    text = "".join(t for t, _ in pieces)
    probs: list[float] = []
    carry = 1.0
    for t, p in pieces:
        if not t:  # the detokeniser may hold a token back until it can be shown
            carry = min(carry, p)
            continue
        probs.extend([min(p, carry)] * len(t))
        carry = 1.0
    # Blank out markup without shifting positions.
    for pattern in (r"<[^>\n]{1,40}>", r"^```\w*|```$", r"\\[()\[\]]", r"\$(?=[^$\n]*[\\^_][^$\n]*\$)|(?<=[\\^_}])\$"):
        text = re.sub(pattern, lambda m: " " * len(m.group()), text, flags=re.M)
    words, last = [], 0
    for m in re.finditer(r"\S+", text):
        breaks = text[last : m.start()].count("\n")
        shown = tidy(m.group())
        if shown:
            words.append(VlmWord(shown, min(probs[m.start() : m.end()]), breaks > 0 or not words, breaks > 1))
        last = m.end()
    return words


def _drop_loops(words: list[VlmWord], repeats: int = 4) -> list[VlmWord]:
    """Remove a phrase repeated many times in a row, a known failure of these models."""
    for size in range(1, 13):
        i = 0
        while i + size * repeats <= len(words):
            unit = [w.text for w in words[i : i + size]]
            n = 1
            while [w.text for w in words[i + n * size : i + (n + 1) * size]] == unit:
                n += 1
            if n >= repeats and any(re.search(r"\w", w) for w in unit):
                del words[i + size : i + n * size]
            i += 1
    return words
