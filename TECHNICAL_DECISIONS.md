# Technical decisions

1. **Two readers for handwriting.** Apple Vision supplies word positions and a first reading; PaddleOCR-VL supplies a
   second. Where they disagree the word is a candidate for review. Vision's own confidence is near 1.0 even when wrong,
   so it is not used to judge certainty.
2. **MLX instead of PyTorch for the detector.** Same answers, twice the speed, less memory. PyTorch stays only as the
   reference in tests.
3. **A separate worker process.** A crash or memory failure inside a model cannot take down the interface, and memory
   returns to the Mac when the worker is idle.
4. **One large model at a time.** Two at once exhaust GPU memory on this Mac.
5. **Decision limits come from human essays only**, measured by text length, and a length that fails its gate returns
   "not assessed".
6. **SQLite from the standard library**, write-ahead logging, secure delete. No ORM: there are seven tables.
7. **Own MinHash and winnowing.** The library version was too slow; the replacement is about 100 lines of NumPy.
8. **Assignment wording is discounted** from similarity, because students repeat the question on purpose.
9. **The second reader's word is always the one shown.** On development pages no rule for choosing between the readers
   beat it, and adding words only Vision saw made results worse (12.6% against 9.7%). Those words are reported as
   places where something may be missing.
10. **Qwen3-VL was dropped as a reader**, for speed and memory: about 22 seconds a page. It was compared on only eight
    pages, which is too few to call it less accurate.
11. **Page rotation comes from the direction of the text Vision finds**, which left 120 of 120 upright pages alone and
    corrected 80 of 80 turned ones. The earlier method, comparing confidence across rotations, missed upside-down pages.
12. **Transcription quality is judged by the errors expected to remain after review**, not by how many words were
    marked. The reader marks a third of correct handwritten words, so counting marks would have refused nearly every
    handwritten page however carefully it had been checked. A word the teacher changes or ticks off no longer counts.
13. **Sentence vectors are stored per document** and deleted with it. Making them for 30 documents takes about nine
    seconds; reading them back takes almost none.
14. **The worker is told its parent's process id** instead of asking for it, because the server may already have died by
    the time the worker starts.
15. **Text hidden behind a scanned picture is ignored** and the page is read again. Scanner apps add their own reading,
    which looks like exact text but is not. A page counts as a scan when one picture covers more than 60% of it.
16. **Similar meaning needs several sentences in the same order.** One alike sentence at 0.90 similarity appeared in 54%
    of unrelated essays on the same question. The rule in use (three sentences at 0.82, or two at 0.88) appeared in 5%
    when it was chosen, and in 8.6% of held-out essays.
17. **MLX's memory cache is capped** (512 MB for the detector, 1 GB for the page reader). MLX keeps freed buffers for
    reuse; with texts of many lengths the detector grew to 12 GB. With the cap it stays near 2 GB at the same speed.
18. **A test with a newer AI model is shown beside every AI result.** The held-out model in the main test is small and
    local, and the detector finds nearly all of its essays. Essays by a newer, larger model were mostly missed. Showing only
    the first figure would make "no strong indicators" look like evidence of a human writer.
19. **A page read by only one reader says so** on the text screen, in the report and in the PDF. The app keeps working
    without the second reader, but with about twice as many mistakes.
20. **Setup keeps its downloads inside the project folder**, so removing the folder removes everything.
21. **Dotted lines for silent differences.** The shown word always comes from the second reader (decision 9). Where the first
    reader disagreed and the word is not doubtful enough to highlight, a dotted line offers the other reading. Changing the
    frozen rules after seeing held-out results was not an option.
22. **Only lengths tested with reading mistakes set the AI limits** (100 and 250 words). At 150 words only clean text was
    tested, and at 400 words there were 90 held-out AI essays where 100 were required. Those texts use the limits of the next
    shorter length, which are stricter. Decided after the results were in, and then measured on its own.
