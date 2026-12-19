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
