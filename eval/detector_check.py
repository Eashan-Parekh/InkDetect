"""Confirm the detector is loaded correctly.

Runs the model card's own example through the card's reference code, through a
plain PyTorch loader and through the app's MLX port, then compares 24 essays.
"""
import pathlib, re, sys, json
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import numpy as np, torch
import desklib_torch
from inkdetect.detection import model
card = (ROOT / "models/desklib/README.md").read_text()
ai = re.search(r'text_ai = "(.*?)"\n', card).group(1); human = re.search(r'text_human = "(.*?)"\n', card).group(1)
code = re.search(r"```python\n(.*)", card, re.S).group(1).split("def main")[0]
code = code.replace("self.init_weights()", "self.post_init()")  # the card predates transformers 5
space = {}; exec(code, space)  # the card's published reference code, read before use
tok = space["AutoTokenizer"].from_pretrained(str(ROOT / "models/desklib"))
ref = space["DesklibAIDetectionModel"].from_pretrained(str(ROOT / "models/desklib")).eval()
expected = [space["predict_single_text"](t, ref, tok, torch.device("cpu"))[0] for t in (ai, human)]; del ref
prob = lambda z: 1 / (1 + np.exp(-z))
ours = prob(model.logits([ai, human], raw=True))
print("card", np.round(expected, 5), "app", np.round(ours, 5), "match", np.allclose(expected, ours, atol=2e-3))
rows = [json.loads(l)["text"] for l in open(ROOT / "data/derived/human.jsonl")][::1300][:24]
a = model.logits(rows); model.unload(); b = desklib_torch.logits(rows)
print("largest logit difference over", len(rows), "essays:", float(np.abs(a - b).max()))
