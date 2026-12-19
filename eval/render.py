"""Rendered test pages with known text: printed fonts and handwriting-style fonts.

Text is real student writing, plus common misspellings planted on purpose, so
that silent "corrections" can be counted. Pages get mild camera effects.

  python eval/render.py run dev|test vision|vision-lc|paddleocr-vl|all
  python eval/render.py score dev|test
"""
import json, pathlib, random, re, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import splits
F = "/System/Library/Fonts/"
PRINTED = {"Times": F + "Supplemental/Times New Roman.ttf", "Arial": F + "Supplemental/Arial.ttf", "Courier": F + "Supplemental/Courier New.ttf", "Georgia": F + "Supplemental/Georgia.ttf"}
SCRIPT = {"Bradley": F + "Supplemental/Bradley Hand Bold.ttf", "Noteworthy": F + "Noteworthy.ttc", "Marker": F + "MarkerFelt.ttc", "Chalkboard": F + "Supplemental/Chalkboard.ttc"}
MISSPELL = {"because": "becuase", "believe": "beleive", "their": "thier", "friend": "freind", "definitely": "definately", "different": "diffrent", "really": "realy", "which": "wich", "people": "poeple", "school": "shcool", "would": "woud", "should": "shoud", "student": "studant", "students": "studants", "before": "befor", "government": "goverment", "until": "untill", "important": "importent", "sometimes": "somtimes", "always": "allways", "through": "thruogh", "beautiful": "beatiful", "tomorrow": "tommorow", "experience": "experiance", "know": "knwo", "could": "coud", "every": "evrey", "something": "somthing", "another": "anouther", "favorite": "favorit", "interesting": "intresting", "business": "buisness", "separate": "seperate", "opinion": "opinon", "reason": "reson", "problem": "problam", "better": "beter", "with": "whith", "they": "thay", "when": "wen", "having": "haveing", "driving": "driveing", "using": "useing", "phones": "fones", "activities": "activites", "teacher": "teecher", "teachers": "teechers", "learning": "lerning", "information": "infomation", "example": "exampel", "going": "goin", "think": "thnik", "things": "thigns"}

def pages(split, per_font=6):
    rows = [r for r in splits.human() if r["split"] == ("cal" if split == "dev" else "test") and r["words"] > 170 and r["text"].isascii()]
    rng = random.Random(5 if split == "dev" else 6); rng.shuffle(rows); n = 0
    for group, fonts in (("printed", PRINTED), ("script", SCRIPT)):
        for name, path in fonts.items():
            for k in range(per_font):
                words = rows[n]["text"].replace("\t", " ").split()[:150]; n += 1; planted = []
                for i, w in enumerate(words):
                    core = re.sub(r"\W", "", w)
                    if core in MISSPELL and rng.random() < .6 and w.startswith(core): words[i] = w.replace(core, MISSPELL[core], 1); planted.append(MISSPELL[core])
                yield dict(id=f"{group}-{name}-{k}", group=group, truth=" ".join(words), planted=planted, image=draw(words, path, rng))

def draw(words, path, rng):
    import cv2
    size = rng.choice([30, 34, 38]); font = ImageFont.truetype(path, size); W = 1500; img = Image.new("RGB", (W, 2000), (252, 251, 247)); d = ImageDraw.Draw(img); x0, y, line = 110, 120, ""
    for w in words:
        if d.textlength(line + " " + w, font) > W - 2 * x0: d.text((x0, y), line, font=font, fill=(35, 38, 60)); y += int(size * 1.6); line = w
        else: line = (line + " " + w).strip()
    d.text((x0, y), line, font=font, fill=(35, 38, 60)); img = img.crop((0, 0, W, min(2000, y + 160))); a = np.array(img); h, w = a.shape[:2]; npr = np.random.default_rng(rng.randrange(10**9))
    a = cv2.warpAffine(a, cv2.getRotationMatrix2D((w / 2, h / 2), float(npr.uniform(-1.5, 1.5)), 1), (w, h), borderValue=(250, 249, 245))
    a = cv2.GaussianBlur(a, (0, 0), float(npr.uniform(.4, 1.0))); a = a * np.linspace(1, float(npr.uniform(.75, .95)), w)[None, :, None]
    return Image.fromarray(np.clip(a + npr.normal(0, 4, a.shape), 0, 255).astype(np.uint8))

def run(split, engine):
    from inkdetect.ocr import geometry, preprocess, vision, vlm
    out = ROOT / "eval/work/render" / split; out.mkdir(parents=True, exist_ok=True)
    for p in pages(split):
        f = out / f"{p['id']}.{engine}.json"
        if f.exists() and json.loads(f.read_text())["truth"] == p["truth"]: continue  # otherwise the reading belongs to an older page
        prep = preprocess.prepare(preprocess.load_upright(p["image"]), ("perspective", "deskew")); t = time.time(); rec = dict(id=p["id"], group=p["group"], truth=p["truth"], planted=p["planted"], sharpness=prep.sharpness)
        if engine.startswith("vision"): rec["lines"] = [[l.text, l.box, l.confidence, [[w.text, w.box] for w in l.words]] for l in vision.recognize(prep.image, language_correction=engine.endswith("lc"))]
        else: rec["vlm"] = [[w.text, w.prob, w.line_start, w.gap_before] for w in vlm.transcribe(prep.image, engine)]
        rec["seconds"] = time.time() - t; f.write_text(json.dumps(rec))
    print("render", split, engine, "done", flush=True)

def combined(split):
    from inkdetect.ocr import merge, pipeline, vision
    from inkdetect.ocr.vlm import VlmWord
    folder = ROOT / "eval/work/render" / split
    L = lambda rec: [vision.Line(t, tuple(b), c, [vision.Word(w, tuple(x)) for w, x in ws]) for t, b, c, ws in rec["lines"]]
    for f in sorted(folder.glob("*.paddleocr-vl.json")):
        s = json.loads(f.read_text()); a, b = (json.loads((folder / f"{s['id']}.{e}.json").read_text()) for e in ("vision-lc", "vision"))
        if not s["truth"] == a["truth"] == b["truth"]: raise SystemExit(f"{s['id']}: the readers saw different pages; run them again")
        first = pipeline.primary_words(L(a), L(b)); second = [VlmWord(*w) for w in s["vlm"]]
        yield s, first, second, merge

def score(split):
    from inkdetect.ocr.textmetrics import cer, loose
    import collections
    result = {}
    for mode in ("merged", "Vision", "Vision uncorrected", "second"):
        S = collections.defaultdict(lambda: dict(e=0, n=0, planted=0, kept=0, changed_marked=0, changed=0, u=0, words=0, pages=0, e_list=[], n_list=[]))
        for s, first, second, merge in combined(split):
            words = merge.combine(first, second, s["sharpness"])[0] if mode == "merged" else None
            text = " ".join(w.t for w in words) if words else " ".join(w.text if mode != "Vision uncorrected" else (w.raw or w.text) for w in first) if mode.startswith("Vision") else " ".join(w.text for w in second)
            r = S[s["group"]]; e, n = cer(s["truth"], text); r["e"] += e; r["n"] += n; r["pages"] += 1; r["e_list"].append(e); r["n_list"].append(n)
            have = collections.Counter(map(loose, text.split())); want = collections.Counter(map(loose, s["planted"])); r["planted"] += sum(want.values()); r["kept"] += sum(min(v, have[k]) for k, v in want.items())
            if words: r["u"] += sum(w.u for w in words); r["words"] += len(words); r["changed"] += 0
        from ocr_score import boot
        for g, r in S.items():
            c = boot(r["e_list"], r["n_list"]); result[f"{mode} / {g}"] = dict(pages=r["pages"], cer=[round(float(v) * 100, 2) for v in c], planted=r["planted"], preserved=round(100 * r["kept"] / max(1, r["planted"]), 1), marked=round(100 * r["u"] / r["words"], 1) if r["words"] else None)
            print(f"{mode:20s} {g:8s} pages {r['pages']} CER {c[0]*100:.2f} [{c[1]*100:.2f},{c[2]*100:.2f}] misspellings kept {r['kept']}/{r['planted']} = {100*r['kept']/max(1,r['planted']):.1f}%" + (f" marked {100*r['u']/r['words']:.1f}%" if r["words"] else ""))
    return result

if __name__ == "__main__":
    what, split = sys.argv[1:3]
    if what == "run":
        for e in (["vision", "vision-lc", "paddleocr-vl"] if sys.argv[3] == "all" else [sys.argv[3]]): run(split, e)
    else: (ROOT / "eval/results").mkdir(exist_ok=True); (ROOT / "eval/results" / f"render_{split}.json").write_text(json.dumps(score(split), indent=1))
