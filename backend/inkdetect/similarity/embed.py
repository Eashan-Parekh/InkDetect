"""Sentence embeddings from bge-small-en-v1.5 on the CPU."""

from __future__ import annotations

import gc
import threading

import numpy as np

from ..config import MODELS

NAME = "bge-small-en-v1.5"
_lock = threading.Lock()
_state: dict = {}


def available() -> bool:
    return (MODELS / "bge-small" / "model.safetensors").exists()


def unload() -> None:
    with _lock:
        _state.clear()
        gc.collect()


def embed(texts: list[str], batch: int = 64) -> np.ndarray:
    import torch
    from transformers import AutoModel, AutoTokenizer

    with _lock:
        if not _state:
            folder = str(MODELS / "bge-small")
            _state["t"] = AutoTokenizer.from_pretrained(folder)
            _state["m"] = AutoModel.from_pretrained(folder).eval()
        order = np.argsort([len(t) for t in texts])
        out = np.zeros((len(texts), 384), np.float32)
        with torch.inference_mode():
            for i in range(0, len(texts), batch):
                part = order[i : i + batch]
                enc = _state["t"]([texts[k] for k in part], padding=True, truncation=True, max_length=256, return_tensors="pt")
                out[part] = torch.nn.functional.normalize(_state["m"](**enc)[0][:, 0], dim=-1).numpy()
        return out
