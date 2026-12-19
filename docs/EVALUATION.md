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
| Students wrongly flagged as AI, 100 words or more | 1% or less, range up to 2% | 0.47% [0.18, 1.20] at 100 words, 0.35% [0.12, 1.03] at 250, in the worst condition | Yes |
| The same, 50 words | 1% or less, range up to 2% | **1.29% [0.72, 2.30]** | **No, so not assessed** |
| No writer group clearly above 2% | range starts at 2% or less | highest group 0.91% [0.31, 2.63] | Yes |
| Unedited AI essays found, held-out model | 50% or more | 76% [69, 81] at 100 words and 100% [98, 100] at 250, with 5% of words misread | Yes |
| The same, 100 words with 15% of words misread | 50% or more | **36% [29, 43]** | **No, so not assessed** |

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

**Words left out** (`eval/missing_check.py`). The 5.6% of words that were left out mostly carry no mark. "Words missing here?"
appeared on 23% of the held-out pages, usually for 2 to 5 words, and only 21% of those words were really absent from the
text. Its use is to catch larger losses. The screen, Settings and the report tell the teacher to compare each line.

**Speed.** Apple Vision takes about 0.5 seconds a page. The second reader takes a median of 5.3 seconds, and 6.7 seconds
or less on 95% of pages, which often hold few words. In the app, a page of about 130 words takes about 10 seconds from start to
finish, so ten such pages take a little under two minutes. Peak memory is 3.5 GB (`eval/results/speed.json`).

What changed because of it: the transcript must be confirmed before AI-writing indicators are assessed, places where
words may be missing are pointed out, and the app states this number.

**The reader can correct spelling silently.** Of 162 words in held-out pages that are not in the dictionary (real
misspellings, names and slang), 73 were copied exactly and 69 were changed to a dictionary word. 51 of those 69 were
highlighted. So on messy handwriting, about one unusual word in ten is changed without a highlight. Where the two readers
differ but the word is not doubtful enough to highlight, it now gets a dotted line and offers the other reading. On
development pages 146 of 5,612 words were in that group; 11 of them were wrong, and in 4 of those the other reading was right.
Showing Apple Vision's spelling instead was tried for the strongest case, where both of its passes agreed on a non-word one
letter away from the dictionary word: it was right in 8 of 177 development cases, and the second reader in 154. So the second
reader's word stays.

**Poor photos.** Eight legible development pages were damaged by computer in six ways and read again. The sample is small, so
the ranges are wide. These figures can be compared with each other, but not with the main table.

| Damage | Characters wrong | Wrong words marked |
|---|---|---|
| None | 8.3% [5.8, 11.5] | 74% |
| Turned sideways | 8.3% [5.8, 11.5] | 74% |
| Tilted | 8.7% [5.8, 12.4] | 77% |
| Photographed at an angle | 9.4% [6.0, 15.1] | 69% |
| Shadow | 9.1% [6.5, 12.2] | 77% |
| Blurred | 8.7% [6.3, 11.8] | 74% |
| Grainy | 8.4% [6.0, 11.5] | 69% |

Moderate damage costs about one more character in a hundred at most. On these eight pages fewer wrong words were marked than in
the held-out test, with or without damage.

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

### Claimed and measured, side by side

| | Claimed (public benchmark) | Measured here, on essays not used for tuning |
|---|---|---|
| AI essays found, among native student writers | 99.3% | 99% [97, 100] of plain essays by three local models at 250 words |
| Students wrongly flagged, native writers | 1.7% (2 of 120) | 0.42% [0.20, 0.87] of 1,664 at 250 words, with our stricter limit |
| Students wrongly flagged, English learners | 2.5% (3 of 118) | 0.48% [0.21, 1.13] of 1,032 (ELLIPSE) and 0.15% [0.03, 0.85] of 660 (PERSUADE), with our stricter limit |
| Students wrongly flagged at the publisher's own threshold | not in the headline | **75% at 50 words, 41% at 100, 22% at 150, 9.2% at 250, 3.2% at 400** |
| Found at 50 words | 41.5% | 84% [80, 87], but too many students were flagged (1.29%), so not used |
| Found at 150 words | 67.5% | 98% [96, 99] |
| Found, newer AI model | 53.8% | **33% [19, 51] (10 of 30)** |

**What this says about the claims.** The ability to find plain AI essays was confirmed, and for the small local models used
here it was even better than claimed at short lengths. Two things were not confirmed. Used as published, the detector
flags far too many students, above all on short texts. And it misses most essays by a newer AI model, more than the benchmark
suggested. A high catch rate on one set of AI models says little about the next one.

### Limits used by the app, and the gate

| Length | Words still wrong, up to | Students wrongly flagged, worst condition | Highest writer group | Held-out AI essays found | Gate |
|---|---|---|---|---|---|
| 50 words | 5% | 1.29% [0.72, 2.30] | 2.87% [1.56, 5.19] | 89% [84, 93] | **Failed** |
| 100 words | 5% | 0.47% [0.18, 1.20] | 0.86% [0.24, 3.09] | 76% [69, 81] | Passed, shown as limited |
| 100 words | 15% | 0.47% [0.18, 1.20] | 0.86% [0.24, 3.09] | 36% [29, 43] | **Failed** |
| 250 words | 5% | 0.35% [0.12, 1.03] | 0.91% [0.31, 2.63] | 100% [98, 100] | Passed |
| 250 words | 15% | 0.35% [0.12, 1.03] | 0.79% [0.14, 4.33] | 92% [87, 95] | Passed |

The catch rate is for text with that many reading mistakes. "Limited" means that fewer than 80% of held-out AI essays were
found, a rule fixed beforehand. **Not assessed:** anything under 100 words, text of 100 to 249 words with more than 5% of words
probably still wrong, and any text with more than 15%. The app answers "Not enough reliable evidence to assess."

Two other lengths were tested but do not set limits:

- **150 words** was tested on clean text only, so its limit could not be trusted for pages read from photos.
- **400 words** had 90 held-out AI essays, and 100 were required. All 90 were found.

Such texts use the limits of the next shorter length, which are stricter. This was decided after the results were in, so it was
then measured directly, on clean text:

| Length | Limits from | Students wrongly flagged | Students with mixed signals | Held-out AI, plain | Held-out AI, student style | Rewritten by another AI model |
|---|---|---|---|---|---|---|
| 100 | 100 words | 0.24% [0.13, 0.44] of 4,197 | 4.2% | 100% [98, 100] | 79% [69, 86] | 85% [74, 92] |
| 150 | 100 words | 0.05% [0.01, 0.17] of 4,181 | 1.8% | 100% [98, 100] | 95% [88, 98] | 87% [76, 93] |
| 250 | 250 words | 0.39% [0.23, 0.66] of 3,356 | 4.5% | 100% [98, 100] | 100% [95, 100] | 100% [94, 100] |
| 400 | 250 words | 0.21% [0.08, 0.54] of 1,914 | 1.1% | 100% [96, 100] | 100% [92, 100] | 100% [89, 100] |

**Calibration.** The limits aim at 0.5% of student essays. On clean held-out essays they gave 0.24% at 100
words and 0.39% at 250, so they carry over to new topics. "Mixed signals" aims at the highest 5%.

### Newer AI models

Thirty essays of about 200 words were written by Claude, the AI model that also built InkDetect: 20 plain and 10 in a
student's style. This sample is small and not independent, since its author knew what it was for. With the app's limits,
**10 of 30 were found (33% [19, 51])**: half of the plain ones and none of those in a student's style. The app shows this
figure with every AI result. "No strong indicators" must never be read as "a person wrote this".

### Editing and reading mistakes (held-out AI model, limits for well-read text)

| AI text | Found at 100 words | Found at 250 words |
|---|---|---|
| Plain | 100% [98, 100] | 100% [98, 100] |
| Plain, lightly edited by rule | 85% [79, 89] | 100% [98, 100] |
| Plain, spelling corrected | 100% [98, 100] | 100% [98, 100] |
| Plain, 5% of words misread | 76% [69, 81] | 100% [98, 100] |
| Plain, 15% of words misread | 36% [29, 43] | 95% [91, 98] |
| Student style | 79% [69, 86] | 100% [95, 100] |
| Student style, lightly edited | 54% [43, 64] | 89% [81, 95] |
| Student style, 5% misread | 18% [11, 27] | 61% [49, 71] |
| Student style, 15% misread | 5% [2, 12] | 26% [18, 37] |
| Half student, half AI | not a fair test | 84% [78, 89] |

| Student essays | Wrongly flagged at 100 words | Wrongly flagged at 250 words |
|---|---|---|
| Clean | 0.24% [0.13, 0.44] | 0.39% [0.23, 0.66] |
| Spelling corrected | 0.23% [0.06, 0.85] | 0.35% [0.12, 1.03] |
| 5% of words misread | 0.47% [0.18, 1.20] | 0.00% [0.00, 0.45] |
| 15% misread (limits for that level) | not assessed | 0.12% [0.02, 0.66] |

**Reading mistakes hide AI text.** There was no clear sign that they make students look like AI. That is one more reason to
check the highlighted words first. In the half-and-half texts the student's part came first, so 100 words held no AI text at all.

**With pages really read by the app.** 12 student and 12 AI essays were drawn in handwriting-style fonts and read by both readers.
The detector's score stayed exactly the same for the typical essay, and moved by at most 0.5 for students and 1.4 for AI
essays. Such pages are far easier to read than real handwriting. One page was lost almost completely: an essay that
repeats one phrase for a whole page, which the app takes for a reading fault. The app marks the place as possibly missing.
Since this test, words that may be missing also count as wrong until the teacher deals with them, so such a page is not assessed.

### If the indicator appears, how often is it a student's own work?

This depends on how many students use AI, which nobody knows for a given class. Two figures in each cell: for AI text like the
held-out model's, and for AI text like the newer model's.

| Length | If 1 in 50 use AI | If 1 in 20 | If 1 in 5 |
|---|---|---|---|
| 100 words | 23% / 41% | 11% / 21% | 2% / 5% |
| 250 words | 16% / 36% | 7% / 18% | 2% / 4% |

So even with these low error rates, where few students use AI, up to four in ten flagged essays would be a student's own work.
That is why the app never calls this proof.

### Writer groups (clean text, limits for well-read text)

| Group | 100 words | 250 words |
|---|---|---|
| English learners, ELLIPSE | 0.17% [0.05, 0.61] of 1,197 | 0.48% [0.21, 1.13] of 1,032 |
| English learners, PERSUADE | 0.22% [0.06, 0.81] of 900 | 0.15% [0.03, 0.85] of 660 |
| Other writers, PERSUADE | 0.29% [0.13, 0.62] of 2,100 | 0.42% [0.20, 0.87] of 1,664 |
| Girls / boys | 0.15% / 0.32% | 0.48% / 0.30% |
| Disadvantaged / not | 0.18% / 0.32% | 0.46% / 0.31% |
| Grades 8, 9, 10, 11, 12 | 0.16, 0.24, 0.35, 0.36, 0.00% | 0.32, 0.30, 0.60, 0.39, 0.20% |
| Asian or Pacific Islander | 0.26% [0.05, 1.44] of 389 | 0.91% [0.31, 2.63] of 331 |
| Black | 0.17% [0.03, 0.96] of 588 | 0.23% [0.04, 1.28] of 437 |
| Hispanic | 0.16% [0.05, 0.46] of 1,906 | 0.33% [0.14, 0.78] of 1,505 |
| White | 0.34% [0.13, 0.87] of 1,174 | 0.41% [0.16, 1.06] of 966 |

No group is clearly above 2%, and English learners were not flagged more often than others. The smallest groups have wide
ranges, so a moderate difference for them cannot be ruled out.

### Is it more than a word counter?

| Method, same 0.5% target | Students wrongly flagged, 100 / 250 words | Held-out AI, plain | Held-out AI, student style |
|---|---|---|---|
| Surface statistics | 2.1% / 1.5% | 82% / 79% | 26% / 16% |
| Word frequencies | 5.2% / 4.7% | 99% / 99% | 5% / 0% |
| **Desklib with InkDetect's limits** | **0.24% / 0.39%** | **100% / 100%** | **79% / 100%** |

The simple methods break on new topics and on AI text that imitates students. The detector does not.

### What was cut or left out

- **AI essays that got stuck** repeating one phrase were left out where the scored part was affected, because no student would
  hand them in: 2 to 4 of about 210 phi4-mini essays up to 250 words, and 31 of 165 at 400. No figure moved by more than one
  point, and the held-out model had none. This was decided after seeing one such essay.
- **836 AI essays, not the 1,000 or more that were planned.** The user asked for a shorter run. Llama wrote 216 of 300, and one
  model instead of three rewrote essays. This was decided before any of the affected scores had been seen.
- Reading and spelling conditions used 1,600 student essays each instead of 2,400. Too few English learners were among the
  calibration part (131 to 138) to set a separate limit for them in those conditions, so only clean text had one.
- 25% of words misread was not tested, so it is not assessed.
- **AI essays copied out by hand by a student, the main use case, have not been tested on real examples.** The mistakes above
  were modeled on real handwriting, but students also change words as they copy.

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
