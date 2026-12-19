"""Desklib v1.01 on Apple's MLX, loaded without remote code.

The published checkpoint is DeBERTa-v3-large with mean pooling and one linear
layer. eval/detector_check.py confirms that this reproduces the model card's own
example and agrees with the reference PyTorch implementation.
"""

from __future__ import annotations

import gc
import re
import threading
import unicodedata

import numpy as np

from ..config import MODELS

NAME = "desklib/ai-text-detector-v1.01"
MAX_TOKENS = 768
CACHE_BYTES = 512 * 1024 * 1024
_lock = threading.Lock()
_state: dict = {}
_TYPOGRAPHY = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"})


def available() -> bool:
    return (MODELS / "desklib" / "model.safetensors").exists()


def normalise(text: str) -> str:
    """Remove layout and typography that could give away the writer's software."""
    text = unicodedata.normalize("NFKC", text).translate(_TYPOGRAPHY)
    text = re.sub(r"^\s{0,3}(#{1,6}|[-*+]|\d+[.)])\s+", "", text, flags=re.M)
    text = re.sub(r"(\*\*|__|`)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _load():
    from transformers import AutoTokenizer

    from .deberta_mlx import Detector

    folder = str(MODELS / "desklib")
    return AutoTokenizer.from_pretrained(folder), Detector(folder)


def unload() -> None:
    with _lock:
        if not _state:
            return
        import mlx.core as mx

        _state.clear()
        gc.collect()
        mx.clear_cache()


def logits(texts: list[str], batch_tokens: int = 4096, raw: bool = False) -> np.ndarray:
    """Raw score per text. Higher means more like the AI text the model was trained on."""
    import mlx.core as mx

    with _lock:
        # Without a limit, MLX keeps every freed buffer: 12 GB after a few thousand texts.
        mx.set_cache_limit(CACHE_BYTES)
        if not _state:
            _state["m"] = _load()
        tokenizer, model = _state["m"]
        encoded = [tokenizer(t if raw else normalise(t), truncation=True, max_length=MAX_TOKENS)["input_ids"] for t in texts]
        order = sorted(range(len(texts)), key=lambda i: len(encoded[i]))
        out = np.full(len(texts), np.nan)
        i = 0
        while i < len(order):
            j = i
            while j < len(order) and len(encoded[order[j]]) * (j - i + 1) <= batch_tokens:
                j += 1
            batch = order[i : max(j, i + 1)]
            width = (max(len(encoded[k]) for k in batch) + 31) // 32 * 32  # few distinct shapes
            ids, mask = np.zeros((len(batch), width), np.int32), np.zeros((len(batch), width), np.int32)
            for row, k in enumerate(batch):
                ids[row, : len(encoded[k])] = encoded[k]
                mask[row, : len(encoded[k])] = 1
            result = model(mx.array(ids), mx.array(mask))
            mx.eval(result)
            out[batch] = np.array(result.astype(mx.float32))
            i += len(batch)
        return out
