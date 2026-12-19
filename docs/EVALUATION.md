# Evaluation

Measured on 2026-12-18 on this Mac. Settings were chosen on development data only. Ranges in brackets are 95%
confidence intervals from resampling pages or essays.

| Gate | Target | Result | Met |
|---|---|---|---|
| Printed text, characters wrong | 2% or less | 0.01% [0.00, 0.02], on rendered pages | Yes |
| Legible handwriting, characters wrong | 10% or less | **11.5% [9.0, 14.1]** | **No** |
| Wrong words marked for checking | 80% or more | 85.6% [80.3, 89.1] | Yes |
| Planted misspellings kept | 95% or more | 99.8% (441 of 442), on rendered pages | Yes |
| Copied passages of 12 words or more found | 95% or more | 98.8% (79 of 80) | Yes |
| Lightly edited passages found | 85% or more | 96.2% (77 of 80) | Yes |
| Similarity reports that were right | 90% or more | 97.6% (327 of 335) | Yes |

## 1. Reading handwriting

**Data.** GNHK: photos of real handwritten notes by many writers. The original training folder was used for development
(515 pages) and the original test folder was held out (172 pages, 123 of them legible). "Legible" was defined from the
dataset's own annotations before any reader ran: at least 20 handwritten words, under 5% marked unreadable, under 10%
math, and a median word height of at least 22 pixels.

**Held-out result, run once with frozen settings:**

| Pages | n | Characters wrong | Words wrong or extra | Words missing | Wrong words marked | Correct words also marked |
|---|---|---|---|---|---|---|
| Legible | 123 | **11.5% [9.0, 14.1]** | 14.6% | 5.6% | 85.6% [80.3, 89.1] | 33.5% |
| Legible, continuous prose | 24 | 10.8% [7.4, 14.7] | 12.9% | 4.9% | 86.4% [79.6, 91.1] | 38.2% |
| All pages | 172 | 14.0% [11.2, 17.0] | 16.3% | 6.1% | 87.3% [83.6, 90.2] | 33.8% |
| Apple Vision alone, legible | 123 | 24.5% [19.4, 29.8] | 32.3% | 15.6% | 87.7% | 51.7% |

**The 10% target was missed.** The typical page is better than the average: the median legible page has 5.8% of
characters wrong, and 65% of pages are within 10%. Price lists, tables and two-column notes cost the most, partly
because their reading order is ambiguous. On development pages the same settings scored 9.7%, so the held-out result is
also a reminder that tuning flatters.

**Where the mistakes come from.** Of the 14.6% of words on legible pages that are wrong or extra, just under half (6.6% of
all words) were invented or put in the wrong place, and the rest (7.9%) were misread.

**Speed.** Apple Vision takes about 0.5 seconds a page. The second reader takes a median of 5.3 seconds, and 6.7 seconds
or less on 95% of pages.

What changed because of it: the transcript must be confirmed before AI-writing indicators are assessed, places where
words may be missing are pointed out, and the app states this number.

**The reader can correct spelling silently.** Of 162 words in held-out pages that are not in the dictionary (real
misspellings, names and slang), 73 were copied exactly and 69 were changed to a dictionary word. 51 of those 69 were
highlighted. So on messy handwriting, about one unusual word in ten is changed without a highlight. Where the two readers
differ but the word is not doubtful enough to highlight, it now gets a dotted line and offers the other reading. On
development pages 146 of 5,612 words were in that group; 11 of them were wrong, and in 4 of those the other reading was right.

**If the second reader is missing or fails**, the page is read by Apple Vision alone, which is the last row of the table:
about twice as many mistakes. The text screen, the report and the PDF all say so.

## 2. Printed pages and misspellings

**Data.** 48 held-out pages drawn from real student text in four printed and four handwriting-style fonts, with slight
rotation, blur, uneven light and noise. 442 common misspellings were planted on purpose.

| Pages | n | Characters wrong | Misspellings kept | Words marked |
|---|---|---|---|---|
| Printed fonts | 24 | 0.01% [0.00, 0.02] | 190 of 191 | 1.5% |
| Handwriting-style fonts | 24 | 0.08% [0.02, 0.15] | 251 of 251 | 1.7% |
| Apple Vision alone, printed | 24 | 0.20% | 177 of 191 | |

These pages are clean and regular. They show that the reader can keep misspellings when the writing is clear, not that it
does so on real handwriting, where section 1 shows it sometimes does not.

*Correction made while testing:* the first scoring run paired the new readings with Apple Vision results cached from an
older set of pages, which showed Vision at 77% wrong. The stale results were redone and the script now refuses
mismatched pages. No setting changed, and the figures for shown text were the same both times.

### Choices made on development pages

| Reader or setting | Characters wrong |
|---|---|
| Apple Vision, no language correction (515 pages) | 23.9% |
| Apple Vision with language correction | 22.4% |
| with straightening | 22.1% |
| with page-edge correction | 22.0% |
| with contrast boosting | 24.0%, not used |
| PaddleOCR-VL with Vision for positions (80 legible pages) | **9.7%** |
| Qwen3-VL-4B | 10.4% on 8 pages, against 8.3% for PaddleOCR-VL on the same pages. Four times slower, so stopped early |

- Mixing the two readers' words never beat showing the second reader's word. Adding words that only Vision saw made
  results worse (12.6%).
- Rotation: 120 of 120 upright pages left alone, and 80 of 80 turned pages corrected.
- Vision reports near-certainty even when wrong. The marks come from 22 signals, mainly disagreement between readers,
  the second reader's own probabilities, and whether the word is in a dictionary.

## 3. AI-writing detection

### What was claimed, and why it could mislead

The claims come from one public benchmark, `monperrus/comparison-llm-detectors`. Reading its code and method showed:

- Each group had about 120 human essays, so a false-positive rate near 1% to 2.5% rests on one to three essays.
- Its decision limits were set on the same human texts they were then tested on (by cross-fitting), so they suit those
  texts better than new ones.
- AI essays came straight from a prompt. None had been edited, reworded or copied out by hand.
- Its own results drop sharply for short texts and for some newer models, which the headline figures do not show.
- Desklib was trained partly on public collections (RAID, and sources such as Wikipedia and arXiv). Overlap with the
  benchmark's essays cannot be ruled out. Nor can it be ruled out for ours: PERSUADE and ELLIPSE are public.

### Our test

- **Student essays:** 7,114 essays from PERSUADE 2.0 and ELLIPSE, all written before ChatGPT, with duplicates removed.
  2,914 essays on 18 topics set the limits. 4,200 essays on 28 other topics measure them, and 2,100 of those are by
  English learners.
- **AI essays:** written on the same assignments by three local models. One of them, Qwen3-VL, was held out completely.
- **Nothing shared:** no topic, essay or rewritten version appears on both sides.
- **The limits use student essays only.** They are set so that at most 0.5% of calibration essays exceed them in the
  strictest writer group and reading condition.
- **Loading was checked** against the publisher's example (0.9974 and 0.4245, both matched) and against a PyTorch
  reference on 24 essays (largest difference 0.011).

### Result at 250 words

| | n | Result |
|---|---|---|
| Student essays wrongly flagged at InkDetect's limit | 3,356 | **0.39% [0.23, 0.66]** |
| The same essays at the publisher's own threshold | 3,356 | **9.2% [8.3, 10.2]** |
| Unedited essays from the held-out AI model found | 164 | 100% [97.7, 100] |
| AI essays "in the style of a student", held-out model | 76 | 100% [95.2, 100] |

The gate is met at this length for clean text. Other lengths and conditions follow.

## 4. Similarity

**Data.** Passages from held-out student essays were planted in other essays on the same topic. Each was compared with
its true source and 24 unrelated essays answering the same question, which are the hardest ones to tell apart. 80 cases
of each kind, run once. Only topics without a shared reading passage were used, because on the others students
really do copy from the same article.

| Planted passage | Found | Target |
|---|---|---|
| Word for word, 12 words | 79 of 80 (98.8%) | 95% |
| Word for word, 30 words | 80 of 80 | 95% |
| Lightly edited, 40 words | 77 of 80 (96.2%) | 85% |
| With reading mistakes in 18% of words | 79 of 80 (98.8%) | none |

Of 335 passages reported, 327 were right (97.6%, target 90%). All 175 labeled "same wording" were right. The share
depends on how many real copies there are: in a class with no copying, any match that appears is more likely to be chance.

**Similar meaning** is weaker evidence and is labeled so. Essays on one question naturally say similar things: one alike
sentence turned up in 54% of unrelated calibration essays. InkDetect therefore needs several sentences that follow a
source in the same order, which happened in 5% (4 of 80 essays, each compared with 20 others).

**Held-out test of similar meaning, run once.** Another AI model rewrote 60 AI essays completely in different words. 36 of them
were on topics with at least 20 student essays to compare with.

| Question | Result |
|---|---|
| Rewritten essay matched to its true source by meaning | 34 of 36 (94% [82, 98]) |
| The same, by wording alone | 10 of 36 (28% [16, 44]) |
| Rewritten essay matched to an unrelated student essay | 0 of 36 (0% [0, 10]) |
| Student essay matched to an unrelated one among 19 on the same question | **13 of 152 (8.6% [5.1, 14.1])** |

So it finds complete rewrites well, but about one unrelated student essay in twelve also gets such a match. That is more
than the 5% seen when the rule was chosen. The rule was not changed afterwards. Reports state this number whenever a
similar-meaning match appears.
