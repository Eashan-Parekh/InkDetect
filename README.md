# InkDetect

InkDetect helps a teacher review student writing. It reads photos, scans and PDFs of assignments, lets you correct the
text, and reports four separate things:

1. **AI-writing indicators**: whether some patterns resemble AI-generated text
2. **Similarity**: passages shared with your references and with other assignments
3. **Writing**: plain measurements such as sentence length and repeated phrases
4. **Transcription**: how well the page could be read

Every finding is an indicator for you to review. None of them is proof of misconduct, and InkDetect never gives an
overall score. It runs entirely on this Mac, costs nothing and sends nothing anywhere.

## Start

```bash
./start.sh
```

Or double-click `InkDetect.command` in Finder. Your browser opens at http://127.0.0.1:8765, or the next free port. Press
Control-C in the Terminal window to stop.

On a new Mac, install first (Apple silicon, macOS 15 or later, Python 3.13 and Node 24, about 5 GB):

```bash
./scripts/setup.sh
```

## Use

1. **Add** photos, scans or a PDF. Paste the assignment question if you have it, so that repeating the question is not
   counted as similarity.
2. **Check the text.** Words the reader was unsure about are highlighted, beside the place on the page they came from.
   This matters: reading mistakes change every other result.
3. **Read the report**, and export it as a PDF if you want a copy.

Add web pages, handouts or past work under References to compare against them. InkDetect does not search the internet.

Original images are deleted after 7 days unless you change that in Settings. See [docs/PRIVACY.md](docs/PRIVACY.md).

## How accurate is it?

In short, on pages and essays kept apart for testing:

- **Printed pages** are read almost perfectly. On real handwriting, 11.5% of characters were wrong before checking, which misses
  the 10% target. 86% of the wrong words were highlighted.
- **AI-writing indicators** wrongly marked about 4 in 1,000 student essays. They found nearly all unedited essays by a small AI
  model, but only 10 of 30 by a newer one. Finding nothing does not show that a person wrote it.
- **Texts under 100 words** are never assessed for AI writing, and neither are badly read pages.
- **AI essays copied out by hand** have not been tested on real examples.

All measured results, including the poor ones, are in [docs/EVALUATION.md](docs/EVALUATION.md). To measure it on your own
pages, follow [samples/user/README.md](samples/user/README.md).

## Develop

```bash
./scripts/test.sh
```

That is the fast suite: backend, interface logic and types, in about half a minute. The full suite adds the browser tests
with accessibility checks, and the complete path with the real models for every kind of file:

```bash
./scripts/test.sh full
```

Browser tests need their own browser once: `cd frontend && PLAYWRIGHT_BROWSERS_PATH=../.browsers npx playwright install chromium`.
To repeat the accuracy evaluation (several hours): `./eval/run_all.sh`.

| Folder | Contents |
|---|---|
| `backend/inkdetect` | Server, worker, page reading, detection, similarity, writing measures, PDF |
| `frontend` | Interface (React, TypeScript, Tailwind) |
| `eval` | Evaluation scripts and results |
| `models`, `data`, `var` | Models, test data and your assignments. Never committed |

Design: [docs/DESIGN.md](docs/DESIGN.md). Decisions: [TECHNICAL_DECISIONS.md](TECHNICAL_DECISIONS.md). Open problems:
[KNOWN_ISSUES.md](KNOWN_ISSUES.md). Licenses: [docs/LICENSES.md](docs/LICENSES.md).
