### Gate by length and reading quality

| Length | Words wrong, up to | Limit | Conditions | Students wrongly flagged, worst condition | Highest group | Held-out AI found | Gate |
|---|---|---|---|---|---|---|---|
| 50 | 5% | 7.166 | clean | 1.29% [0.72, 2.30] (clean) | disadvantaged: Not economically disadvantaged (clean) 2.87% [1.56, 5.19] | 88.9% [83.5, 92.7] | FAILED: false positives at most 1%, upper bound at most 2%, in every condition |
| 100 | 5% | 6.932 | clean, spell, read5 | 0.47% [0.18, 1.20] (read5) | grade: 10 (read5) 0.86% [0.24, 3.09] | 75.6% [68.8, 81.3] | passed |
| 100 | 15% | 6.932 | clean, spell, read5, read15 | 0.47% [0.18, 1.20] (read5) | grade: 10 (read5) 0.86% [0.24, 3.09] | 35.6% [28.9, 42.8] | FAILED: catches at least half of unedited essays from the held-out model |
| 150 | 5% | 6.022 | clean | 0.26% [0.15, 0.47] (clean) | race: White (clean) 0.51% [0.23, 1.11] | 100.0% [97.9, 100.0] | passed |
| 250 | 5% | 3.967 | clean, spell, read5 | 0.35% [0.12, 1.03] (spell) | race: Asian/Pacific Islander (clean) 0.91% [0.31, 2.63] | 100.0% [97.7, 100.0] | passed |
| 250 | 15% | 4.581 | clean, spell, read5, read15 | 0.35% [0.12, 1.03] (spell) | grade: 9 (spell) 0.79% [0.14, 4.33] | 92.1% [86.9, 95.3] | passed |
| 400 | 5% | 2.202 | clean | 0.37% [0.18, 0.75] (clean) | grade: 9 (clean) 1.09% [0.30, 3.88] | 100.0% [95.9, 100.0] | FAILED: catches at least half of unedited essays from the held-out model |

### Against the publisher's threshold

| Length | Students | Flagged at publisher's threshold | Flagged at InkDetect's limit | Held-out AI found, publisher's | Held-out AI found, InkDetect's |
|---|---|---|---|---|---|
| 50 | 851 | 75.1% [72.1, 77.9] | 1.29% [0.72, 2.30] | 100.0% [97.9, 100.0] | 88.9% [83.5, 92.7] |
| 100 | 4197 | 41.3% [39.8, 42.8] | 0.24% [0.13, 0.44] | 100.0% [97.9, 100.0] | 100.0% [97.9, 100.0] |
| 150 | 4181 | 22.1% [20.9, 23.4] | 0.26% [0.15, 0.47] | 100.0% [97.9, 100.0] | 100.0% [97.9, 100.0] |
| 250 | 3356 | 9.2% [8.2, 10.2] | 0.39% [0.23, 0.66] | 100.0% [97.7, 100.0] | 100.0% [97.7, 100.0] |
| 400 | 1914 | 3.2% [2.5, 4.1] | 0.37% [0.18, 0.75] | 100.0% [95.9, 100.0] | 100.0% [95.9, 100.0] |

### Found, by kind of AI text (limit for well-read text)

| AI text | 50 words | 100 words | 150 words | 250 words | 400 words |
|---|---|---|---|---|---|
| all models / paraphrase | 63% [51, 74] n=60 | 85% [74, 92] n=60 | 95% [86, 98] n=60 | 100% [94, 100] n=58 | 100% [89, 100] n=31 |
| all models / plain | 84% [80, 87] n=414 | 96% [93, 97] n=414 | 98% [96, 99] n=414 | 99% [97, 100] n=387 | 100% [98, 100] n=249 |
| all models / plain + light |  | 85% [79, 89] n=180 |  | 100% [98, 100] n=164 |  |
| all models / plain + mixed |  | 0% [0, 2] n=180 |  | 84% [78, 89] n=180 |  |
| all models / plain + read15 |  | 36% [29, 43] n=180 |  | 95% [91, 98] n=164 |  |
| all models / plain + read5 |  | 76% [69, 81] n=180 |  | 100% [98, 100] n=164 |  |
| all models / plain + spell |  | 100% [98, 100] n=180 |  | 100% [98, 100] n=164 |  |
| all models / student | 64% [57, 70] n=201 | 89% [83, 92] n=201 | 97% [94, 99] n=201 | 98% [95, 99] n=191 | 100% [97, 100] n=117 |
| all models / student + light |  | 54% [43, 64] n=80 |  | 89% [81, 95] n=76 |  |
| all models / student + read15 |  | 5% [2, 12] n=80 |  | 26% [18, 37] n=76 |  |
| all models / student + read5 |  | 18% [11, 27] n=80 |  | 61% [49, 71] n=76 |  |
| all models / student + spell |  | 51% [40, 62] n=80 |  | 93% [86, 97] n=76 |  |
| held-out model (Qwen3-VL) / plain | 89% [83, 93] n=180 | 100% [98, 100] n=180 | 100% [98, 100] n=180 | 100% [98, 100] n=164 | 100% [96, 100] n=90 |
| held-out model (Qwen3-VL) / plain + light |  | 85% [79, 89] n=180 |  | 100% [98, 100] n=164 |  |
| held-out model (Qwen3-VL) / plain + mixed |  | 0% [0, 2] n=180 |  | 84% [78, 89] n=180 |  |
| held-out model (Qwen3-VL) / plain + read15 |  | 36% [29, 43] n=180 |  | 95% [91, 98] n=164 |  |
| held-out model (Qwen3-VL) / plain + read5 |  | 76% [69, 81] n=180 |  | 100% [98, 100] n=164 |  |
| held-out model (Qwen3-VL) / plain + spell |  | 100% [98, 100] n=180 |  | 100% [98, 100] n=164 |  |
| held-out model (Qwen3-VL) / student | 45% [35, 56] n=80 | 79% [69, 86] n=80 | 99% [93, 100] n=80 | 100% [95, 100] n=76 | 100% [92, 100] n=42 |
| held-out model (Qwen3-VL) / student + light |  | 54% [43, 64] n=80 |  | 89% [81, 95] n=76 |  |
| held-out model (Qwen3-VL) / student + read15 |  | 5% [2, 12] n=80 |  | 26% [18, 37] n=76 |  |
| held-out model (Qwen3-VL) / student + read5 |  | 18% [11, 27] n=80 |  | 61% [49, 71] n=76 |  |
| held-out model (Qwen3-VL) / student + spell |  | 51% [40, 62] n=80 |  | 93% [86, 97] n=76 |  |
| llama3.2 / plain | 94% [87, 97] n=94 | 100% [96, 100] n=94 | 100% [96, 100] n=94 | 100% [96, 100] n=83 | 100% [93, 100] n=48 |
| llama3.2 / student | 71% [57, 81] n=51 | 98% [90, 100] n=51 | 100% [93, 100] n=51 | 100% [92, 100] n=46 | 100% [85, 100] n=21 |
| phi4-mini / plain | 71% [63, 78] n=140 | 87% [81, 92] n=140 | 93% [87, 96] n=140 | 97% [93, 99] n=140 | 99% [95, 100] n=111 |
| phi4-mini / student | 80% [69, 88] n=70 | 93% [84, 97] n=70 | 93% [84, 97] n=70 | 94% [86, 98] n=69 | 100% [93, 100] n=54 |
| qwen3-vl>phi4-mini / paraphrase | 63% [51, 74] n=60 | 85% [74, 92] n=60 | 95% [86, 98] n=60 | 100% [94, 100] n=58 | 100% [89, 100] n=31 |

### Undecided: share in 'mixed signals' (between the two limits)

| Length | Student essays | Held-out AI, plain | Held-out AI, student style |
|---|---|---|---|
| 50 | 4.9% | 9.4% | 35.0% |
| 100 | 4.2% | 0.0% | 20.0% |
| 150 | 5.0% | 0.0% | 1.2% |
| 250 | 4.5% | 0.0% | 0.0% |
| 400 | 3.8% | 0.0% | 0.0% |

### Writer groups, clean text, limit for well-read text

| Group | 50 words | 100 words | 150 words | 250 words | 400 words |
|---|---|---|---|---|---|
| English learners (ELLIPSE) | 0.64% [0.11, 3.52] n=157 | 0.17% [0.05, 0.61] n=1197 | 0.08% [0.01, 0.48] n=1181 | 0.48% [0.21, 1.13] n=1032 | 0.47% [0.16, 1.37] n=639 |
| English learners (PERSUADE) |  | 0.22% [0.06, 0.81] n=900 | 0.44% [0.17, 1.14] n=900 | 0.15% [0.03, 0.85] n=660 | 0.00% [0.00, 1.20] n=316 |
| Other writers (PERSUADE) | 1.49% [0.78, 2.80] n=605 | 0.29% [0.13, 0.62] n=2100 | 0.29% [0.13, 0.62] n=2100 | 0.42% [0.20, 0.87] n=1664 | 0.42% [0.16, 1.07] n=959 |
| disadvantaged: Economically disadvantaged | 0.27% [0.05, 1.49] n=376 | 0.18% [0.07, 0.46] n=2237 | 0.22% [0.10, 0.53] n=2224 | 0.46% [0.24, 0.91] n=1726 | 0.55% [0.23, 1.28] n=912 |
| disadvantaged: Not economically disadvantaged | 2.87% [1.56, 5.19] n=349 | 0.32% [0.14, 0.76] n=1543 | 0.32% [0.14, 0.76] n=1540 | 0.31% [0.12, 0.79] n=1297 | 0.00% [0.00, 0.47] n=819 |
| gender: F | 0.97% [0.38, 2.48] n=411 | 0.15% [0.05, 0.43] n=2030 | 0.25% [0.11, 0.58] n=2022 | 0.48% [0.24, 0.93] n=1684 | 0.50% [0.21, 1.16] n=1007 |
| gender: M | 1.59% [0.77, 3.25] n=440 | 0.32% [0.16, 0.67] n=2167 | 0.28% [0.13, 0.61] n=2159 | 0.30% [0.13, 0.70] n=1672 | 0.22% [0.06, 0.80] n=907 |
| grade: 10 | 1.30% [0.44, 3.75] n=231 | 0.35% [0.14, 0.89] n=1152 | 0.43% [0.19, 1.01] n=1151 | 0.60% [0.26, 1.41] n=828 | 0.52% [0.14, 1.89] n=381 |
| grade: 11 | 3.33% [1.43, 7.57] n=150 | 0.36% [0.12, 1.06] n=826 | 0.36% [0.12, 1.06] n=826 | 0.39% [0.13, 1.15] n=761 | 0.35% [0.10, 1.27] n=568 |
| grade: 12 |  | 0.00% [0.00, 0.68] n=562 | 0.00% [0.00, 0.68] n=560 | 0.20% [0.04, 1.12] n=503 | 0.00% [0.00, 1.19] n=319 |
| grade: 8 | 1.09% [0.37, 3.17] n=274 | 0.16% [0.04, 0.59] n=1239 | 0.16% [0.04, 0.59] n=1226 | 0.32% [0.11, 0.95] n=929 | 0.22% [0.04, 1.22] n=462 |
| grade: 9 | 0.00% [0.00, 2.94] n=127 | 0.24% [0.04, 1.34] n=418 | 0.24% [0.04, 1.34] n=418 | 0.30% [0.05, 1.67] n=335 | 1.09% [0.30, 3.88] n=184 |
| race: Asian/Pacific Islander |  | 0.26% [0.05, 1.44] n=389 | 0.26% [0.05, 1.45] n=386 | 0.91% [0.31, 2.63] n=331 | 0.91% [0.25, 3.25] n=220 |
| race: Black/African American | 0.75% [0.13, 4.14] n=133 | 0.17% [0.03, 0.96] n=588 | 0.00% [0.00, 0.65] n=587 | 0.23% [0.04, 1.28] n=437 | 0.42% [0.07, 2.36] n=236 |
| race: Hispanic/Latino | 0.68% [0.19, 2.45] n=294 | 0.16% [0.05, 0.46] n=1906 | 0.21% [0.08, 0.54] n=1895 | 0.33% [0.14, 0.78] n=1505 | 0.24% [0.07, 0.89] n=817 |
| race: Two or more races/Other |  | 0.00% [0.00, 3.43] n=108 | 0.00% [0.00, 3.43] n=108 |  |  |
| race: White | 1.59% [0.68, 3.66] n=315 | 0.34% [0.13, 0.87] n=1174 | 0.51% [0.23, 1.11] n=1173 | 0.41% [0.16, 1.06] n=966 | 0.35% [0.10, 1.27] n=570 |

### Effect of reading mistakes on students, at the limit for well-read text

| Length | Level | Condition | Wrongly flagged | Mixed or higher |
|---|---|---|---|---|
| 50 | 5% | clean | 1.29% [0.72, 2.30] n=851 | 6.2% |
| 100 | 5% | clean | 0.24% [0.13, 0.44] n=4197 | 4.4% |
| 100 | 5% | spell | 0.23% [0.06, 0.85] n=853 | 5.7% |
| 100 | 5% | read5 | 0.47% [0.18, 1.20] n=853 | 3.6% |
| 100 | 15% | clean | 0.24% [0.13, 0.44] n=4197 | 4.4% |
| 100 | 15% | spell | 0.23% [0.06, 0.85] n=853 | 5.7% |
| 100 | 15% | read5 | 0.47% [0.18, 1.20] n=853 | 3.6% |
| 100 | 15% | read15 | 0.12% [0.02, 0.66] n=853 | 5.0% |
| 150 | 5% | clean | 0.26% [0.15, 0.47] n=4181 | 5.3% |
| 250 | 5% | clean | 0.39% [0.23, 0.66] n=3356 | 4.9% |
| 250 | 5% | spell | 0.35% [0.12, 1.03] n=852 | 5.5% |
| 250 | 5% | read5 | 0.00% [0.00, 0.45] n=852 | 5.2% |
| 250 | 15% | clean | 0.21% [0.10, 0.43] n=3356 | 1.8% |
| 250 | 15% | spell | 0.35% [0.12, 1.03] n=852 | 1.4% |
| 250 | 15% | read5 | 0.00% [0.00, 0.45] n=852 | 1.5% |
| 250 | 15% | read15 | 0.12% [0.02, 0.66] n=852 | 6.0% |
| 400 | 5% | clean | 0.37% [0.18, 0.75] n=1914 | 4.1% |

### As the app uses it: clean text, with the limits that apply at each length

| Length | Limits from | Students wrongly flagged | Students in mixed signals | Highest group | Held-out AI, plain | Held-out AI, student style | Rewritten by another model |
|---|---|---|---|---|---|---|---|
| 50 | not assessed |  |  |  |  |  |  |
| 100 | 100 words | 0.24% [0.13, 0.44] n=4197 | 4.2% | gender: M 0.32% [0.16, 0.67] | 100% [98, 100] | 79% [69, 86] | 85% [74, 92] |
| 150 | 100 words | 0.05% [0.01, 0.17] n=4181 | 1.8% | gender: M 0.09% [0.03, 0.34] | 100% [98, 100] | 95% [88, 98] | 87% [76, 93] |
| 250 | 250 words | 0.39% [0.23, 0.66] n=3356 | 4.5% | race: Asian/Pacific Islander 0.91% [0.31, 2.63] | 100% [98, 100] | 100% [95, 100] | 100% [94, 100] |
| 400 | 250 words | 0.21% [0.08, 0.54] n=1914 | 1.1% | disadvantaged: Economically disadvantaged 0.44% [0.17, 1.12] | 100% [96, 100] | 100% [92, 100] | 100% [89, 100] |

Newer AI model: {'n': 30, 'found': 10, 'ci': [0.1923, 0.5122]} 

### If the indicator appears, how often is it a student's own work? (held-out plain AI, worst false-positive condition)

| Length | 1 in 50 use AI | 1 in 20 | 1 in 5 |
|---|---|---|---|
| 100 | 23% / 41% | 11% / 21% | 2% / 5% |
| 250 | 16% / 36% | 7% / 18% | 2% / 4% |

First figure: AI text like the held-out model's. Second: like the newer model's (33% found).
