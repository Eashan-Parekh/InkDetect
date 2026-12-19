"""DeBERTa-v3 encoder with a mean-pooled linear head, in MLX.

A direct port of the parts of the architecture this checkpoint uses. It exists
because PyTorch's MPS backend is slow on DeBERTa's gather-heavy relative
attention. eval/detector_check.py compares it with the reference PyTorch model.
"""

from __future__ import annotations

import json
import math

import mlx.core as mx
import numpy as np


def _relative_index(length: int, bucket: int = 256, max_position: int = 512) -> np.ndarray:
    position = np.arange(length)
    rel = position[:, None] - position[None, :]
    half = bucket // 2
    magnitude = np.abs(rel)
    with np.errstate(divide="ignore"):
        log = np.ceil(np.log(np.maximum(magnitude, 1) / half) / math.log((max_position - 1) / half) * (half - 1)) + half
    return np.where(magnitude < half, rel, np.sign(rel) * log).astype(np.int64)


class Detector:
    def __init__(self, folder: str, dtype=mx.float16):
        config = json.load(open(f"{folder}/config.json"))
        self.layers, self.heads, self.hidden = config["num_hidden_layers"], config["num_attention_heads"], config["hidden_size"]
        self.eps = config["layer_norm_eps"]
        # float16 cannot represent 1e-7, so normalisation runs in float32.
        self.w = {k: v.astype(dtype) for k, v in mx.load(f"{folder}/model.safetensors").items() if "position_ids" not in k}
        self.dtype = dtype
        expected = {"classifier.weight", "classifier.bias", "model.embeddings.word_embeddings.weight", "model.encoder.rel_embeddings.weight", "model.encoder.LayerNorm.weight"}
        if not expected <= self.w.keys() or f"model.encoder.layer.{self.layers - 1}.output.dense.weight" not in self.w or any("conv" in k for k in self.w):
            raise RuntimeError("Detector weights do not match the expected architecture")
        mx.eval(self.w)

    def _norm(self, x, name):
        return mx.fast.layer_norm(x.astype(mx.float32), self.w[name + ".weight"].astype(mx.float32), self.w[name + ".bias"].astype(mx.float32), self.eps).astype(self.dtype)

    def _linear(self, x, name):
        return x @ self.w[name + ".weight"].T + self.w[name + ".bias"]

    def _split(self, x):
        return x.reshape(*x.shape[:-1], self.heads, -1).swapaxes(-2, -3)

    def __call__(self, ids: mx.array, mask: mx.array) -> mx.array:
        batch, length = ids.shape
        rel = _relative_index(length)
        c2p = mx.array(np.clip(rel + 256, 0, 511))[None, None]
        p2c = mx.array(np.clip(-rel + 256, 0, 511))[None, None]
        shape = (batch, self.heads, length, length)
        c2p, p2c = mx.broadcast_to(c2p, shape), mx.broadcast_to(p2c, shape)
        relative = self._norm(self.w["model.encoder.rel_embeddings.weight"], "model.encoder.LayerNorm")
        keep = mask[:, None, None, :].astype(mx.bool_)
        x = self._norm(self.w["model.embeddings.word_embeddings.weight"][ids], "model.embeddings.LayerNorm") * mask[..., None].astype(self.dtype)
        scale = 1 / math.sqrt(self.hidden // self.heads * 3)
        for i in range(self.layers):
            p = f"model.encoder.layer.{i}."
            q = self._split(self._linear(x, p + "attention.self.query_proj"))
            k = self._split(self._linear(x, p + "attention.self.key_proj"))
            v = self._split(self._linear(x, p + "attention.self.value_proj"))
            pos_k = self._split(self._linear(relative, p + "attention.self.key_proj"))
            pos_q = self._split(self._linear(relative, p + "attention.self.query_proj"))
            q = q * scale
            scores = q @ k.swapaxes(-1, -2)
            scores = scores + mx.take_along_axis(q @ pos_k.swapaxes(-1, -2), c2p, axis=-1)
            scores = scores + mx.take_along_axis((k * scale) @ pos_q.swapaxes(-1, -2), p2c, axis=-1).swapaxes(-1, -2)
            scores = mx.where(keep, scores, mx.array(-1e4, self.dtype))
            out = mx.softmax(scores.astype(mx.float32), axis=-1).astype(self.dtype) @ v
            out = out.swapaxes(1, 2).reshape(batch, length, self.hidden)
            x = self._norm(self._linear(out, p + "attention.output.dense") + x, p + "attention.output.LayerNorm")
            h = self._linear(x, p + "intermediate.dense")
            h = h * 0.5 * (1 + mx.erf(h.astype(mx.float32) / math.sqrt(2))).astype(self.dtype)
            x = self._norm(self._linear(h, p + "output.dense") + x, p + "output.LayerNorm")
        m = mask[..., None].astype(mx.float32)
        pooled = (x.astype(mx.float32) * m).sum(1) / mx.maximum(m.sum(1), 1)
        return (pooled @ self.w["classifier.weight"].T.astype(mx.float32) + self.w["classifier.bias"].astype(mx.float32))[:, 0]
