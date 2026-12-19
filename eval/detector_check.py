"""Confirm the detector is loaded correctly: run the model card's example text
through the card's own reference code and through ours, and compare."""
import pathlib, re, sys, time, json
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
import numpy as np, torch
from inkdetect.detection import model
card = (ROOT / "models/desklib/README.md").read_text()
ai = re.search(r'text_ai = "(.*?)"\n', card).group(1); human = re.search(r'text_human = "(.*?)"\n', card).group(1)
code = re.search(r"```python\n(.*)", card, re.S).group(1).split("def main")[0]
# transformers 5 needs post_init() where the card (written for 4.48) calls init_weights().
code = code.replace("self.init_weights()", "self.post_init()")
space = {}; exec(code, space)  # the model card's published reference code, read before use
tok = space["AutoTokenizer"].from_pretrained(str(ROOT / "models/desklib"))
ref = space["DesklibAIDetectionModel"].from_pretrained(str(ROOT / "models/desklib")).eval()
expected = [space["predict_single_text"](t, ref, tok, torch.device("cpu"))[0] for t in (ai, human)]
del ref
ours = 1 / (1 + np.exp(-model.logits([ai, human], raw=True)))
print("reference", expected, "ours", ours.tolist(), "match", np.allclose(expected, ours, atol=2e-3))
rows = [json.loads(l) for l in open(ROOT / "data/derived/human.jsonl")][::400][:64]
t = time.time(); s = model.logits([r["text"] for r in rows]); dt = time.time() - t
print("human sample: median logit", np.median(s), "share p>0.5", np.mean(s > 0), f"{len(rows)/dt:.1f} texts/s", f"mps {torch.mps.driver_allocated_memory()/1e9:.1f} GB")
