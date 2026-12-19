"""Download the GNHK page-level copy (CC BY 4.0, see docs/LICENSES.md), pinned by commit."""
import os, pathlib, shutil
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
from huggingface_hub import snapshot_download
d = snapshot_download("radhakrishnadeshpande/gnhk-pagelevel", repo_type="dataset", revision="0189a76ad06a7df77f21b1fb6fb1fd12414b00f3", local_dir=ROOT / ".cache" / "gnhk", allow_patterns=["data/*", "README.md"])
out = ROOT / "data" / "raw" / "gnhk"; out.mkdir(parents=True, exist_ok=True)
for f in pathlib.Path(d, "data").glob("*.parquet"): shutil.move(f, out / f.name)
print("ok")
