"""Measure InkDetect on your own pages.

  .venv/bin/python eval/user_samples.py

Reads samples/user/manifest.json, runs the app's own reader on each page and
prints how many characters and words it got wrong. Nothing leaves this Mac.
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend")]
FOLDER = ROOT / "samples" / "user"

def main():
    manifest = FOLDER / "manifest.json"
    if not manifest.exists():
        print("No samples yet. Add pages to samples/user and list them in manifest.json.\nSee samples/user/README.md for the steps."); return
    from inkdetect import ingest
    from inkdetect.ocr import pipeline
    from inkdetect.ocr.textmetrics import align, cer, loose, wer
    totals = {}
    for item in json.loads(manifest.read_text()):
        truth = (FOLDER / item["text"]).read_text().strip(); reading, _ = pipeline.read_page(ingest.image_frame((FOLDER / item["image"]).read_bytes(), 0))
        (e, n), (we, wn) = cer(truth, reading.text), wer(truth, reading.text); words = reading.data["words"]
        marked = wrong = 0
        for i, j in align([w["t"] for w in words], truth.split()):
            if i is not None and (j is None or loose(words[i]["t"]) != loose(truth.split()[j])): wrong += 1; marked += words[i]["u"]
        print(f"{item['image']}: {100*e/max(1,n):.1f}% of characters wrong, {100*we/max(1,wn):.1f}% of words wrong; {marked} of {wrong} wrong words were marked for checking")
        t = totals.setdefault(item.get("kind", "pages"), [0, 0, 0, 0]); t[0] += e; t[1] += n; t[2] += marked; t[3] += wrong
    print()
    for kind, (e, n, m, w) in totals.items():
        limit = 2 if kind == "printed" else 10
        print(f"All {kind}: {100*e/max(1,n):.1f}% of characters wrong (target {limit}% or less). {m} of {w} wrong words marked.")

if __name__ == "__main__": main()
