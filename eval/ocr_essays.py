"""Read whole essays from rendered pages with the app's own pipeline, then compare detector scores.

  python eval/ocr_essays.py read      # 40 student and 40 AI essays, handwriting-style fonts
  python eval/ocr_essays.py compare   # paired score shift, clean text against text read from the page
"""
import json, pathlib, random, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import numpy as np
FILE = ROOT / "eval/work/ocr_essays.json"

def chosen():
    import splits
    from detector_score import essays
    rng = random.Random(21)
    human = [r for r in splits.human() if r["split"] == "test" and 260 <= r["words"] <= 420]; ai = [r for r in essays("ai") if r["split"] == "test" and r["condition"] == "plain" and 200 <= r["words"] <= 480]
    return rng.sample(human, 40) + rng.sample(ai, min(40, len(ai)))

def read():
    import render
    from inkdetect.ocr import pipeline
    have = json.loads(FILE.read_text()) if FILE.exists() else {}; fonts = list(render.SCRIPT.values())
    for n, r in enumerate(chosen()):
        if r["id"] in have: continue
        words = r["text"].split(); rng = random.Random(n); text = []
        for k in range(0, len(words), 260): text.append(pipeline.read_page(render.draw(words[k:k + 260], fonts[n % 4], rng))[0].text)
        have[r["id"]] = "\n".join(text); FILE.write_text(json.dumps(have))
    print(len(have), "essays read")

def compare():
    from detector_score import score
    from inkdetect.ocr.textmetrics import cer
    have = json.loads(FILE.read_text()); rows = [r for r in chosen() if r["id"] in have]
    clean, ocr = score([r["text"] for r in rows]), score([have[r["id"]] for r in rows]); d = np.array(ocr) - np.array(clean); human = np.array([r["id"][0] != "A" for r in rows])
    errors = [cer(r["text"], have[r["id"]]) for r in rows]; out = {"essays": len(rows), "cer": round(sum(e for e, _ in errors) / sum(n for _, n in errors), 4)}
    for name, m in (("student", human), ("ai", ~human)): out[name] = dict(n=int(m.sum()), median_shift=round(float(np.median(d[m])), 3), largest_shift=round(float(np.abs(d[m]).max()), 3), clean_median=round(float(np.median(np.array(clean)[m])), 3))
    (ROOT / "eval/results/real_ocr_shift.json").write_text(json.dumps(out, indent=1)); print(out)

if __name__ == "__main__": {"read": read, "compare": compare}[sys.argv[1]]()
