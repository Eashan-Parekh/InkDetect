"""Measure which letters and words the two-reader pipeline gets wrong on development pages."""
import collections, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import ocr_merge as M
from rapidfuzz.distance import Levenshtein
from inkdetect.ocr.textmetrics import loose
index = M.page_index("dev"); kinds, per, rep, ins = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter(); miss = total = bad = 0
for p in M.pages_for("dev", index):
    out, _ = M.merged("dev", p["id"], p); truth = " ".join(p["truth"]).split(); wrong, target, missing = M.label(out, truth); miss += missing; total += len(truth); bad += sum(wrong)
    for w, t, b in zip(out, target, wrong):
        if not b or not t: continue
        a, c = loose(t), loose(w.t); ops = Levenshtein.editops(a, c)
        if not a or len(ops) > max(3, len(a) * .7): continue
        per[min(len(ops), 4)] += 1
        for o in ops:
            kinds[o.tag] += 1
            if o.tag == "replace": rep[a[o.src_pos]][c[o.dest_pos]] += 1
            elif o.tag == "insert": ins[c[o.dest_pos]] += 1
(ROOT / "eval/work/confusions.json").write_text(json.dumps(dict(edit_kinds=kinds, edits_per_word=[per[i] for i in range(1, 5)], replace=rep, insert=ins, missing_share=miss / (miss + bad), word_error=(miss + bad) / total)))
print("word error", (miss + bad) / total, "missing share", miss / (miss + bad), kinds, per)
