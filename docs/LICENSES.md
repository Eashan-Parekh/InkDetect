# Licenses and provenance

Checked 2026-12-18 against each publisher's own page. Dated copies of the dataset statements are in
[license-evidence](license-evidence). The archived GNHK page is kept on the development Mac only. Model file checksums are in [model-checksums.txt](model-checksums.txt).

InkDetect runs on one Mac. Its source code is in a public repository, which has no license of its own yet. Models, datasets
and student essays are not in it: setup downloads the models from their publishers. The repository does include the Atkinson
Hyperlegible Next typeface and the design skills in `.claude/skills`, each with its license file, and the dataset authors' short
README files as evidence.

## Models

| Model | Used for | Pinned revision | License | Where it was checked |
|---|---|---|---|---|
| Apple Vision (macOS) | Primary page reading | part of macOS 26.6.2 | macOS license | System framework |
| `mlx-community/PaddleOCR-VL-1.8-6bit` | Second page reader | `1dd76e1d0dcf768898c3b7fc362ffe949bd7c8d2` | Apache-2.0 | Publisher card (PaddlePaddle, commit 7ce6ff8e) and the conversion's card |
| `desklib/ai-text-detector-v1.01` | AI-writing indicators | `5fdea974cd4287c61674951ec78803aa274e2fb7` | MIT | Publisher card. The publisher's GitHub repository has no LICENSE file |
| `BAAI/bge-small-en-v1.5` | Similar-meaning search | `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` | MIT | Publisher card |
| `en_core_web_sm` 3.8.0 | Sentence and grammar parsing | wheel hash in `requirements.lock` | MIT | Package metadata. Explosion lists some training sources as commercially licensed to them |
| `mlx-community/Phi-4-mini-instruct-4bit` | Evaluation only: writes AI test essays | `ac1c269cb4222a4e136a3d09edad301056c1f36a` | MIT | Publisher card (Microsoft, commit cfbefacb) |
| `mlx-community/Qwen3-VL-4B-Instruct-4bit` | Evaluation only: candidate reader, held-out essay writer | `2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b` | Apache-2.0 | Publisher card |
| Llama 3.2 3B (already in the user's Ollama) | Evaluation only: writes AI test essays | `llama3.2:3b` | Llama 3.2 Community License | Full text read through Ollama |

No model runs with remote code enabled. Desklib's card suggests custom code; InkDetect uses its own loader, checked
against the card's published example (see [EVALUATION.md](EVALUATION.md)).

**Llama.** Section 1.b.i asks for "Llama" in the name of any *distributed* model trained or improved with its output.
InkDetect trains nothing on Llama output. Decision limits are set from human essays only; AI essays are used to
measure how many are caught.

## Datasets (evaluation only, never shipped)

| Dataset | License | Evidence and notes |
|---|---|---|
| PERSUADE 2.0 (25,982 essays used) | CC BY 4.0 | See below |
| ELLIPSE (5,315 essays used) | CC BY 4.0 | Stated in the authors' README. Downloaded from the authors' GitHub repository |
| GNHK (687 pages) | CC BY 4.0 | Stated in the authors' GitHub README and on the archived 2023 official page. The official page now shows an unrelated home page and its folders list no files, so the images come from `radhakrishnadeshpande/gnhk-pagelevel@0189a76ad06a7df77f21b1fb6fb1fd12414b00f3`. Its 515 + 172 pages match the published split |

### The PERSUADE discrepancy

Mirrors disagree: two Hugging Face copies (`realbenpope`, `introvoyz041`) are tagged MIT. The authors state CC BY 4.0
in the READMEs of both PERSUADE 1.0 and 2.0, and The Learning Agency Lab's page says the 2024 dataset "is licensed
under CC BY 4.0". The authors' statement governs, so the MIT tags are treated as wrong. InkDetect used only the
authors' own download links.

Limits of this finding: the authors' repository has no separate LICENSE file, and the Kaggle competition's rules page
could not be read without signing in. CC BY 4.0 allows this use with attribution:

> Crossley, S. A., Baffour, P., Tian, Y., Franklin, A., Benner, M., Boser, U. (2024). PERSUADE 2.0.
> Crossley, S. A., Tian, Y., Baffour, P., Franklin, A., Kim, Y., Morris, W., Benner, M., Picou, A., Boser, U. ELLIPSE.
> Lee, A. W. C., Chung, J., Lee, M. (2021). GNHK: A Dataset for English Handwriting in the Wild. ICDAR 2021.

Essays carry writer information. Only grade, English-learner status, gender, broad group and disadvantage status are
kept, for fairness checks. No attempt is made to identify any writer.

### Not used

IAM and its copies (non-commercial terms, registration), MELD's official weights (restricted access), and the full RAID
set (16.7 GB). Desklib's developers trained on RAID.

## Main libraries

| Library | License |
|---|---|
| FastAPI, python-multipart, Uvicorn | MIT, Apache-2.0, BSD-3-Clause |
| NumPy, SciPy, scikit-learn | BSD-3-Clause |
| OpenCV, pypdfium2 | Apache-2.0, BSD-3-Clause or Apache-2.0 |
| Pillow, RapidFuzz, PyObjC, MLX, mlx-lm, mlx-vlm, spaCy | MIT or MIT-CMU |
| PyTorch, Transformers, safetensors, SentencePiece, huggingface_hub | BSD-3-Clause and Apache-2.0 |
| ReportLab | BSD |
| pillow-heif | BSD-3-Clause, but its wheel bundles codecs under LGPL and possibly GPL terms. Fine for private use. Check again before giving anyone a packaged copy |
| React, Vite, Tailwind CSS, Vitest, Testing Library | MIT |
| TypeScript, Playwright | Apache-2.0 |
| wouter | Unlicense |
| Lucide icons | ISC |
| axe-core (tests only) | MPL-2.0 |
| Atkinson Hyperlegible Next typeface | SIL Open Font License 1.1, included in `backend/inkdetect/report/fonts/OFL.txt` |

Every other installed package was listed with its own license metadata on 2026-12-18. All are MIT, BSD, Apache-2.0, ISC, PSF,
Zlib, CC0, BlueOak, Unlicense, CNRI or OFL, except four under MPL-2.0: certifi, tqdm, axe-core and Lightning CSS (build only).

PyMuPDF is not used, because of its AGPL license. Exact versions are in `requirements.lock`.

## Design skills (development only, in `.claude/skills`)

| Skill | Source and commit | License | Left out |
|---|---|---|---|
| frontend-design | anthropics/skills `c82f95bc` | Apache-2.0 | Nothing |
| ui-ux-pro-max | nextlevelbuilder/ui-ux-pro-max-skill `babcba75` | MIT | Nothing; scripts use only the Python standard library |
| impeccable | pbakaus/impeccable `e27f603e` | Apache-2.0 | A launcher that downloads a compiled program, and hooks that run on every edit |
| design-taste-frontend | Leonxlnx/taste-skill `bada7b70` | MIT | A Stop hook, Node scripts and 117 MB of images |
