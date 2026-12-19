"""Measure InkDetect on your own pages.

  .venv/bin/python eval/user_samples.py [folder]

Reads manifest.json in samples/user (or the given folder). For each work it runs the app's own reader on
the pages and reports how much was read wrongly. Then it asks the AI-writing detector about the true
text and about the text as it was read, so the effect of reading mistakes shows. Nothing leaves this Mac.
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend")]
AUTHORS = ("human", "ai", "mixed", "unknown")

def pages_of(data):
    """Page images of a photo or PDF, or the exact words of a PDF that has real text."""
    from inkdetect import ingest
    if not data[:1024].lstrip().startswith(b"%PDF-"):
        yield ingest.image_frame(data, 0), None; return
    for n in range(ingest.check(data, "sample.pdf").pages):
        image, words, _ = ingest.pdf_page(data, n); yield image, words if ingest.sensible_text(words) else None

def load(folder):
    items = json.loads((folder / "manifest.json").read_text())
    for n, item in enumerate(items, 1):
        files = item.get("files") or ([item["file"]] if "file" in item else [])
        missing = [f for f in [*files, item.get("text", "")] if not f or not (folder / f).is_file()]
        if not files or missing: sys.exit(f"Entry {n} in manifest.json needs files and text that exist. Missing: {', '.join(missing) or 'files'}")
        if item.get("written_by", "unknown") not in AUTHORS: sys.exit(f"Entry {n}: written_by must be one of {', '.join(AUTHORS)}")
        yield files, item

def main():
    folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "samples" / "user"
    if not (folder / "manifest.json").exists():
        print("No samples yet. Add pages to samples/user and list them in manifest.json.\nSee samples/user/README.md for the steps."); return
    from inkdetect.detection import assess
    from inkdetect.ocr import pipeline, vlm
    from inkdetect.ocr.textmetrics import align, cer, loose, wer
    totals, read = {}, []
    for files, item in load(folder):
        truth = (folder / item["text"]).read_text().strip(); texts, words = [], []
        for f in files:
            for image, exact in pages_of((folder / f).read_bytes()):
                reading = pipeline.from_pdf_text(exact) if exact else pipeline.read_page(image)[0]
                texts.append(reading.text); words += reading.data["words"]
        text = "\n\n".join(texts); (e, n), (we, wn) = cer(truth, text), wer(truth, text); t = truth.split(); marked = wrong = 0
        for i, j in align([w["t"] for w in words], t):
            if i is not None and (j is None or loose(words[i]["t"]) != loose(t[j])): wrong += 1; marked += words[i]["u"]
        print(f"{', '.join(files)}: {100*e/max(1,n):.1f}% of characters wrong, {100*we/max(1,wn):.1f}% of words wrong; {marked} of {wrong} wrong words were marked for checking")
        k = totals.setdefault(item.get("kind", "pages"), [0, 0, 0, 0]); k[0] += e; k[1] += n; k[2] += marked; k[3] += wrong
        read.append((files[0], item.get("written_by", "unknown"), truth, text, sum(w["risk"] for w in words) / max(1, len(words))))
    print()
    for kind, (e, n, m, w) in totals.items():
        limit = 2 if kind == "printed" else 10
        print(f"All {kind}: {100*e/max(1,n):.1f}% of characters wrong (target {limit}% or less). {m} of {w} wrong words marked.")
    vlm.unload()  # one large model at a time
    print("\nAI-writing indicators. The first result is for your exact text, the second for the text as read, with nothing corrected.")
    say = lambda r: r.state.value + (f" ({', '.join(str(x.value) for x in r.reasons)})" if r.reasons else f", score {r.technical['score']:.2f}, limit {r.technical['threshold']:.2f}")
    found = {}
    for name, author, truth, text, risk in read:
        a, b = assess.assess(truth, assess.Transcription("embedded", True)), assess.assess(text, assess.Transcription("ocr", True, risk))
        print(f"{name} (written by: {author})\n  exact text: {say(a)}\n  as read:    {say(b)}"); g = found.setdefault(author, [0, 0, 0]); g[0] += 1; g[1] += a.technical is not None; g[2] += a.state.value == "INDICATORS_PRESENT"
    print()
    for author, (n, scored, hit) in found.items(): print(f"Written by {author}: {n} in total, {scored} could be assessed, {hit} with indicators present.")
    print("A handful of samples cannot show how often the detector is right. It can show what it does with writing like yours.")

if __name__ == "__main__": main()
