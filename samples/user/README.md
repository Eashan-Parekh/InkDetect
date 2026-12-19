# Your own samples

Put pages here that you wrote yourself, or that you have permission to use. They stay on this Mac and out of Git. They
show how InkDetect does on handwriting and writing like your students'.

The most useful sample is the one no public collection has: **an essay written by AI and copied out by hand.** InkDetect
has never been tested on a real one.

1. Add the page as a photo, scan or PDF. Use one file for each page, or one PDF.
2. Add a plain text file with the **exact** words on the page, including every spelling mistake.
3. List both in `manifest.json`. Copy `manifest.example.json` to start.

| Field | What to put |
|---|---|
| `files` | The pages of one piece of work, in order |
| `text` | The file with the exact text |
| `kind` | `handwritten` or `printed` |
| `written_by` | Who made up the words, not who held the pen: `human`, `ai` or `mixed` |

Then run this from the InkDetect folder, with InkDetect closed:

```bash
.venv/bin/python eval/user_samples.py
```

It prints how much of each page was read wrongly, and what the AI-writing detector says about the exact text and about the
text as it was read. Texts under about 100 words are not assessed.
