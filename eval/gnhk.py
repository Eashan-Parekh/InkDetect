"""GNHK handwriting data with a fixed split and a fixed definition of "legible".

Split: the original GNHK *test* folder is the held-out set. The original *train*
folder is the development set. Nothing is tuned on the held-out set.

"Legible" was defined from the annotations alone, before any engine was run:
  * at least 20 handwritten words;
  * fewer than 5% of handwritten tokens marked %NA% (annotators could not read them);
  * fewer than 10% marked %math%;
  * median word height of at least 22 pixels in the supplied photo.
"""
import io, json, pathlib
import numpy as np, pyarrow.parquet as pq
from PIL import Image, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "gnhk"
FILES = {"dev": ["train-00000-of-00002", "train-00001-of-00002"], "test": ["test-00000-of-00001"]}

def polygon(p):
    if isinstance(p, dict):
        return np.array([[p[f"x{i}"], p[f"y{i}"]] for i in range(4)], float)
    return np.array(p, float).reshape(-1, 2)

def pages(split, images=True):
    for f in FILES[split]:
        table = pq.ParquetFile(RAW / f"{f}.parquet")
        cols = ["filename", "text", "annotations"] + (["image"] if images else [])
        for batch in table.iter_batches(batch_size=8, columns=cols):
            for row in batch.to_pylist():
                tokens = json.loads(row["annotations"])
                for t in tokens:
                    t["poly"] = polygon(t["polygon"])
                page = {"id": row["filename"].rsplit(".", 1)[0], "tokens": tokens}
                page["truth"] = truth_lines(tokens)
                page["legible"] = legible(tokens)
                if images:
                    page["image"] = Image.open(io.BytesIO(row["image"]["bytes"]))
                yield page

def special(t):
    return t["text"].startswith("%") and t["text"].endswith("%")

def truth_lines(tokens):
    lines = {}
    for t in tokens:
        if t["type"] == "H" and not special(t):
            lines.setdefault(t["line_idx"], []).append(t)
    return [" ".join(t["text"] for t in sorted(l, key=lambda t: t["poly"][:, 0].mean())) for _, l in sorted(lines.items())]

def legible(tokens):
    hand = [t for t in tokens if t["type"] == "H"]
    words = [t for t in hand if not special(t)]
    if len(words) < 20:
        return False
    na = sum(t["text"] == "%NA%" for t in hand) / len(hand)
    math = sum(t["text"] == "%math%" for t in hand) / len(hand)
    height = np.median([np.ptp(t["poly"][:, 1]) for t in words])
    return bool(na < 0.05 and math < 0.10 and height >= 22)

def ignore_regions(tokens):
    """Areas with printed, scribbled, unreadable or maths content: not scored."""
    return [t["poly"] for t in tokens if t["type"] != "H" or special(t)]
