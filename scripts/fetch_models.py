"""Download the pinned models into models/. Usage: fetch_models.py [name ...]

Every entry is pinned to a commit. Licences are recorded in docs/LICENSES.md.
"""
import os, sys, shutil, pathlib, concurrent.futures as cf
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
from huggingface_hub import HfApi, snapshot_download

MODELS = {  # name: (repo, revision, file patterns, needed at runtime)
    "desklib": ("desklib/ai-text-detector-v1.01", "5fdea974cd4287c61674951ec78803aa274e2fb7", ["*.json", "*.safetensors", "*.model", "README.md"], True),
    "paddleocr-vl": ("mlx-community/PaddleOCR-VL-1.8-6bit", "1dd76e1d0dcf768898c3b7fc362ffe949bd7c8d2", ["*.json", "*.safetensors", "*.jinja", "LICENSE", "README.md"], True),
    "qwen3-vl": ("mlx-community/Qwen3-VL-4B-Instruct-4bit", "2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b", ["*.json", "*.safetensors", "*.jinja", "*.txt", "README.md"], False),
    "bge-small": ("BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a", ["config.json", "tokenizer*", "vocab.txt", "special_tokens_map.json", "model.safetensors", "README.md"], True),
    "phi4-mini": ("mlx-community/Phi-4-mini-instruct-4bit", "ac1c269cb4222a4e136a3d09edad301056c1f36a", ["*.json", "*.safetensors", "*.jinja", "*.txt", "README.md"], False),
}
MIN_FREE = 20e9
MAX_SIZE = 5e9

def fetch(name):
    repo, rev, pats, _ = MODELS[name]
    info = HfApi().model_info(repo, revision=rev, files_metadata=True)
    import fnmatch
    size = sum(s.size or 0 for s in info.siblings if any(fnmatch.fnmatch(s.rfilename, p) for p in pats))
    free = shutil.disk_usage(ROOT).free
    if size > MAX_SIZE or free - size < MIN_FREE:
        return f"{name}: REFUSED size={size/1e9:.2f}GB free={free/1e9:.1f}GB"
    snapshot_download(repo, revision=info.sha, allow_patterns=pats, local_dir=ROOT / "models" / name)
    return f"{name}: ok {repo}@{info.sha} {size/1e9:.2f}GB"

if __name__ == "__main__":
    names = sys.argv[1:] or [n for n, m in MODELS.items() if m[3]]
    with cf.ThreadPoolExecutor(3) as pool:
        for line in pool.map(fetch, names):
            print(line, flush=True)
