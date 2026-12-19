# Known issues

## Accuracy
- **Most writing by newer AI models is missed.** Only 10 of 30 essays by a newer model were found, and none of the 10 in a
  student's style. The app shows this with every AI result.
- **Reading mistakes hide AI text.** With 5% of words misread, 18% of 100-word AI essays in a student's style were found.
- **Short and badly read texts are not assessed for AI:** anything under 100 words, 100 to 249 words with more than 5% of words
  probably still wrong, and any text with more than 15%.
- Where few students use AI, up to four in ten flagged essays could be a student's own work.
- **Handwriting misses its target.** 11.5% of characters are wrong on held-out legible pages, against a target of 10%.
  The text has to be confirmed before AI-writing indicators are assessed.
- **The reader can quietly correct a misspelling.** On held-out handwriting, about one in ten words that are not in the
  dictionary was changed to a dictionary word without being highlighted. Where the two readers differ, the other
  reading is offered, and the word has a dotted line. One planted misspelling on the demo page ("insted") goes this way, so
  `test_every_misspelling_survives_reading` is listed as an expected failure. Trusting Apple Vision's spelling instead was
  tried on development pages: where both its passes agreed on a non-word one letter away, it was right in 8 of 177 cases.
- **Skipped words are seldom pointed out.** 5.6% of the words on held-out handwritten pages were left out, and nearly all of
  those places carry no mark. "Words missing here?" mostly appears where the two readers disagree about the order. It does
  catch a page or paragraph that was lost. The text screen and the report say this.
- **A third of correct handwritten words are highlighted too.** That is the price of catching 86% of the wrong ones.
- Price lists, tables and notes in two columns are often read in the wrong order.
- One planted 12-word copied passage in 80 was missed in testing.
- About 9 in 100 unrelated student essays get a "similar meaning" match with another essay on the same question. Reports
  say so whenever such a match appears.
- Similarity precision (97.6%) was measured on a test set with many planted copies. With few real copies, the share of
  false matches would be higher.

## Not tested
- **AI-written essays copied out by hand.** This is the main use case and no real example was available.
- Teachers using the interface. Every check was made by the developer and by automated tests.
- Handwriting by young children, languages other than English, and pages with heavy crossing out.
- Macs other than this one.
