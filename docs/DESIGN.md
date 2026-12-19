# InkDetect design system

## Idea: page and margin

A teacher reads a page and writes in its margin. InkDetect does the same. The student's page is always the main object
on screen, and findings sit beside the passage they refer to. Nothing floats free of its evidence.

- **The page is white, the desk is not.** Student work sits on a white sheet. Everything else rests on a cool
  grey-green desk, like a blotter. That single change of surface replaces stacks of cards.
- **Marks belong to the page.** Uncertain words get highlighter. Similar passages get a line under the words. Both are
  drawn the way a teacher would draw them.
- **Four findings, never one score.** They are written as sentences, each with its own heading. There is no gauge, dial,
  ring or total.

Considered and rejected: a three-card dashboard, a dark "AI console", cream paper with a serif headline, red and green
verdict colors. Each is either a default look or suggests a verdict.

## Type

**Atkinson Hyperlegible Next** (Braille Institute, OFL), self-hosted, one family for everything. Its letters were drawn
so that I, l and 1, or O and 0, cannot be confused, which is what checking a transcription needs.

| Role | Size and weight |
|---|---|
| Screen title | 28 / 600 |
| Section heading | 20 / 600 |
| Student text | 17, line height 1.75, at most 68 characters |
| Interface text | 15 |
| Notes | 13.5 |

Sentence case everywhere. No all-capital labels. Numbers that line up use tabular figures.

## Color

| Name | Hex | Use |
|---|---|---|
| Ink | `#16233B` | Text |
| Graphite | `#566070` | Notes and secondary text (5.9:1 on the sheet, 5.1:1 on the desk) |
| Royal blue | `#2346A0` | Actions, links, focus and selection only |
| Desk | `#E9EEEB` | App background |
| Sheet | `#FFFFFF` | Student work and forms |
| Rule | `#CBD2DA` | Hairlines |
| Highlighter | `#FFE985` | Words to check |
| Teal | `#0B6460` | Similar passages |
| Amber | `#80540A` | Mixed signals, warnings |
| Plum | `#8A2C5C` | Indicators present |
| Brick | `#A3281E` (pressed `#84201A`) | Errors and deletion only, never a finding about a student |

Findings never use red or green. Color is never the only signal: each state has its own shape and its own words, and the
three kinds of similarity use a solid, dashed or dotted line.

## State marks

| State | Mark |
|---|---|
| Not enough evidence | Dashed square, and the whole finding sits in a dashed outline with no score |
| No strong indicators | Open circle |
| Mixed signals | Two overlapping circles |
| Indicators present | Solid diamond |

They are four different shapes on purpose, so they do not read as steps on a scale.

## Layout and behavior

- Assignments are a list grouped by what the teacher needs to do next, not a grid of cards.
- Checking text: page image on the left, text on the right. Selecting a word moves the image to that word.
- Reports: findings in the left margin and the page on the right, as on ruled paper. Below 1024 px the findings come first
  and the page follows.
- Corners: 6 px on controls, 3 px on sheets. One soft shadow, used only for things above the page.
- Motion: 120 to 200 ms, only to show what changed. When the system asks for reduced motion nothing moves or
  pulses, but color changes and a plain fade for dialogs stay, so a change is still seen.
- Focus: a 3 px royal blue ring with a white gap, on every control.
- Touch targets are at least 36 px with a mouse and 44 px on small screens. Links and marks inside running text follow the
  line height. `e2e/helpers.ts` checks both on every screen.

## Screens

| Address | Screen | The one thing it is for |
|---|---|---|
| `/` | Assignments | What needs me next? Grouped as text to check, could not be read, being read, reports |
| `/new` | Add an assignment | Put pages in order, name the work, paste the question |
| `/a/:id` | Reading | Which page is being read, how long is left, stop |
| `/a/:id/text` | Check the text | Compare each doubtful word with the page |
| `/a/:id/report` | Report | Four findings in sentences, limits, fair next steps, with the marked page beside them |
| `/a/:id/ai`, `/similarity`, `/writing` | One finding in depth | Evidence, how it was tested, ordinary explanations |
| `/history` | History | Find old work; see what is stored and until when |
| `/references` | References | What new work is compared with |
| `/settings` | Settings | How long images stay, what is installed, how accurate it is |

### The loupe

The one memorable element. When a doubtful word is selected, the strip of the page it came from is magnified directly
above the box where its text is typed, with the word outlined. The teacher compares ink with type in one glance instead
of searching the photo. Everything else on the screen stays quiet so that this works. Keys: Return keeps the word and
moves on, typing replaces it, and the arrow keys (all four) move between words.

Two marks appear in the text. A **highlight** means the reading is doubtful. A **dotted line** means the two readers saw
different words but one is very likely right; selecting it shows the other reading, so nothing is replaced silently. A dashed
"Words missing here?" chip stands where one reader saw ink that the other skipped.

### The margin

On a report, each finding sits in the margin at the height of the passage it refers to, like a teacher's note, joined by
the same number. Findings about the whole text come first, at the top.

## Words

Plain verbs, sentence case. Buttons say what happens. Errors say what went wrong and what to do next. Required result
wording lives in `backend/inkdetect/states.py` and nowhere else. Never used: cheating, caught, proof of, percent AI.

## Reviews

Two complete visual passes were made in a real browser at four sizes (375, 820, 1280 and 1680 px wide), each followed by
fixes. A code audit then followed the method in `impeccable`. Its bundled scanner was not run, because it is a downloaded
program; the checks were made by reading the code and with Playwright and axe.

| Area | Score (0 to 4) | What was found and done |
|---|---|---|
| Accessibility | 4 | No axe violations on 17 screens at two sizes, or in open panels and dialogs. Reduced motion used to cut every transition; it now keeps fades |
| Performance | 4 | 329 KB of script (102 KB compressed), served from this Mac. Page images have a reserved size, so nothing jumps |
| Theming | 4 | Four colors were written outside the token list; they are tokens now. One light theme on purpose: the app is for comparing with white paper |
| Small screens | 4 | Page buttons, one disclosure and the dialog close button were under 44 px on phones; fixed and now tested |
| Integrity | 4 | One unused animation removed |

The scores are the developer's own and no teacher has tested the interface yet.

## Sources of method

`frontend-design` (ground the look in the subject, spend boldness once), `impeccable` (operate mode and craft floor),
`design-taste-frontend` (start inside the task, pair answers with evidence), `ui-ux-pro-max` (accessibility and focus
rules). Its suggested navy palette with Garamond was not used: it is a default for legal services.
