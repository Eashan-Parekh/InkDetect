"""Run one OCR configuration over GNHK pages and cache the raw output.

  python eval/ocr_run.py --split dev --engine vision --steps orient,deskew --limit 120 --shard 0/4
"""
import argparse, json, pathlib, sys, time, zlib
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import gnhk
from inkdetect.ocr import geometry, preprocess, vision, vlm

def degrade(image, kind, seed):
    import cv2
    rng = np.random.default_rng(seed)
    a = np.array(image.convert("RGB")); h, w = a.shape[:2]
    if kind == "blur": a = cv2.GaussianBlur(a, (0, 0), max(h, w) / 1100)
    elif kind == "shadow":
        x = np.linspace(0, 1, w)[None, :, None]; y = np.linspace(0, 1, h)[:, None, None]
        a = (a * (0.35 + 0.65 / (1 + np.exp(-12 * (x * .7 + y * .5 - .55))))).astype(np.uint8)
    elif kind == "rotate":
        ang = float(rng.choice([-1, 1]) * rng.uniform(4, 9)); m = cv2.getRotationMatrix2D((w/2, h/2), ang, .88)
        a = cv2.warpAffine(a, m, (w, h), borderValue=(90, 80, 70))
    elif kind == "sideways": a = np.ascontiguousarray(np.rot90(a, int(rng.integers(1, 4))))
    elif kind == "perspective":
        d = rng.uniform(.03, .10, (4, 2)) * [w, h]
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]]); sgn = np.float32([[1, 1], [-1, 1], [-1, -1], [1, -1]])
        a = cv2.warpPerspective(a, cv2.getPerspectiveTransform(src, np.float32(src + sgn * d)), (w, h), borderValue=(90, 80, 70))
    elif kind == "noise": a = np.clip(a + rng.normal(0, 22, a.shape), 0, 255).astype(np.uint8)
    from PIL import Image
    return Image.fromarray(a)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--split", default="dev"); p.add_argument("--engine", default="vision")
    p.add_argument("--steps", default=""); p.add_argument("--correction", type=int, default=0)
    p.add_argument("--degrade", default=""); p.add_argument("--limit", type=int, default=0)
    p.add_argument("--shard", default="0/1"); p.add_argument("--legible", type=int, default=0)
    a = p.parse_args()
    steps = tuple(s for s in a.steps.split("+") if s); k, n = map(int, a.shard.split("/"))
    name = "-".join(x for x in (a.engine, "lc" if a.correction else "", "+".join(steps), a.degrade) if x)
    out = ROOT / "eval" / "work" / "ocr" / a.split / name; out.mkdir(parents=True, exist_ok=True)
    count = 0
    for page in gnhk.pages(a.split):
        if a.legible and not page["legible"]: continue
        count += 1
        if a.limit and count > a.limit: break
        if count % n != k or (out / f"{page['id']}.json").exists(): continue
        original = preprocess.load_upright(page["image"])
        source_size = page["image"].size
        if a.degrade: original = degrade(original, a.degrade, zlib.crc32(page["id"].encode()))
        t = time.time()
        prep = preprocess.prepare(original, steps)
        t_prep = time.time() - t; t = time.time()
        rec = {"id": page["id"], "legible": page["legible"], "applied": prep.applied, "sharpness": prep.sharpness, "contrast": prep.contrast, "size": prep.image.size, "source_size": source_size, "original_size": prep.original_size}
        if a.engine == "vision":
            lines = vision.recognize(prep.image, language_correction=bool(a.correction))
            rows = geometry.reading_rows(lines)
            rec["rows"] = [[{"text": l.text, "conf": l.confidence, "box": l.box, "alt": l.alternatives,
                             "words": [{"t": w.text, "b": w.box, "o": geometry.map_box(w.box, prep.to_original, prep.image.size, prep.original_size)} for w in l.words]} for l in r.lines] for r in rows]
        else:
            found = vlm.transcribe(prep.image, a.engine); rec["text"] = vlm.plain(found); rec["vlm"] = [[w.text, round(w.prob, 4), w.line_start, w.gap_before] for w in found]
        rec["seconds"] = [t_prep, time.time() - t]
        (out / f"{page['id']}.json").write_text(json.dumps(rec))
    print(name, a.shard, "done")

if __name__ == "__main__":
    main()
