"""Reference PyTorch loader for Desklib, used only to check the MLX port.

The published checkpoint uses a small custom head on DeBERTa-v3-large: mean
pooling over tokens, then one linear layer. `verify_loading` in
eval/detector_check.py confirms this reproduces the model card's own example.
"""


import gc
import re
import threading
import unicodedata

import numpy as np

import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
from inkdetect.config import MODELS

NAME = "desklib/ai-text-detector-v1.01"
MAX_TOKENS = 768
_lock = threading.Lock()
_state: dict = {}


def available() -> bool:
    return (MODELS / "desklib" / "model.safetensors").exists()


def normalise(text: str) -> str:
    """Remove layout and typography that could give away the writer's software."""
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"}))
    text = re.sub(r"^\s{0,3}(#{1,6}|[-*+]|\d+[.)])\s+", "", text, flags=re.M)
    text = re.sub(r"(\*\*|__|`)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _load():
    import torch
    from safetensors.torch import load_file
    from torch import nn
    from transformers import AutoConfig, AutoModel, AutoTokenizer

    class Detector(nn.Module):
        def __init__(self, config):
            super().__init__()
            self.model = AutoModel.from_config(config)
            self.classifier = nn.Linear(config.hidden_size, 1)

        def forward(self, input_ids, attention_mask):
            hidden = self.model(input_ids, attention_mask=attention_mask)[0]
            mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
            return self.classifier(pooled).squeeze(-1)

    folder = str(MODELS / "desklib")
    tokenizer = AutoTokenizer.from_pretrained(folder)
    model = Detector(AutoConfig.from_pretrained(folder))
    missing, unexpected = model.load_state_dict(load_file(f"{folder}/model.safetensors"), strict=False)
    missing = [m for m in missing if "position_ids" not in m]
    if missing or unexpected:
        raise RuntimeError(f"Detector weights do not match: missing={missing[:3]} unexpected={unexpected[:3]}")
    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    return tokenizer, model.float().eval().to(device), device


def unload() -> None:
    import torch

    with _lock:
        _state.clear()
        gc.collect()
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()


def logits(texts: list[str], batch_tokens: int = 6144, raw: bool = False) -> np.ndarray:
    """Raw logit per text. Higher means more like the AI text the model was trained on."""
    import torch

    with _lock:
        if not _state:
            _state["m"] = _load()
        tokenizer, model, device = _state["m"]
        encoded = [tokenizer(t if raw else normalise(t), truncation=True, max_length=MAX_TOKENS)["input_ids"] for t in texts]
        order = sorted(range(len(texts)), key=lambda i: len(encoded[i]))
        out = np.full(len(texts), np.nan)
        i = 0
        with torch.inference_mode():
            while i < len(order):
                longest, j = 0, i
                while j < len(order) and max(longest, len(encoded[order[j]])) * (j - i + 1) <= batch_tokens:
                    longest = max(longest, len(encoded[order[j]]))
                    j += 1
                j = max(j, i + 1)
                batch = order[i:j]
                width = max(len(encoded[k]) for k in batch)
                width = (width + 31) // 32 * 32  # few distinct shapes keeps MPS memory flat
                ids = torch.zeros((len(batch), width), dtype=torch.long)
                mask = torch.zeros_like(ids)
                for row, k in enumerate(batch):
                    ids[row, : len(encoded[k])] = torch.tensor(encoded[k])
                    mask[row, : len(encoded[k])] = 1
                out[batch] = model(ids.to(device), mask.to(device)).float().cpu().numpy()
                i = j
        return out
