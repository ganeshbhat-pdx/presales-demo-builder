---
name: quiz-me
description: A quick quiz in the chat on the customer's industry, their words and their world, from the Instant Expert pack - five questions a round, instant feedback, a running score and a readiness score that is saved. Use when you say "quiz me", "test me", "am I ready for the demo", "practise the jargon", "how ready am I", or before rehearsing or running the demo. Anyone on the team can take it.
user-invocable: false
---

# Quiz me

Five questions at a time in the chat, from the Instant Expert pack (`04_Demo/expert/expert.json`):
the pack's own quiz, what their words mean, what goes wrong in their processes, and which measure
is which. Every wrong option comes from the pack itself, so nothing is invented. The score is
saved, so readiness grows round by round and shows in the Demo Studio.

`quiz` below means `python "<this skill's base directory>/scripts/quiz.py" --project "<project root>"`
(the base directory is printed when this skill loads). `python` is `toolchain.python` in
`.demo-builder/project.json` (normally `python`). Never `python -I`.

## Talking to them

- A friendly coach, plain words, no hype, no "Great question!". Never show question ids, JSON,
  paths or file names.
- Feedback straight after each answer, one or two lines. A running score as you go.
- Never give away the answer before they choose. Never mark a wrong answer right.

## Steps

### 1. Start

1. `quiz status`. If it says there is no pack yet: say in one line that the quiz comes from the
   Instant Expert crash course, which is not made yet, and offer to make it now (the
   instant-expert skill). Stop there if they say no.
2. Say one line from the status: "You are 46% ready (12 of the 26 core questions). Five
   questions, about two minutes." On a first go: "Five questions, about two minutes. Your score
   is saved, so you can come back any time."

### 2. One round

1. `quiz round` prints the round: `round`, then `questions`, each with `header`, `question`,
   `options` (`label` and, when the answers are long, `description`), `answerLabel`, `answer`
   and `why`. Keep it to yourself; never paste it.
2. For each question in order, one AskUserQuestion with that single question:
   `question` as given, `header` as given ("Q1 of 5"), `multiSelect: false`, and the options in
   the order given (each `label`, with its `description` when there is one). No preview.
3. Straight after each answer, one or two plain lines, then the running score:
   - Right: "Right. <why>" then "3 of 3 so far."
   - Wrong: "Not quite: it is <answer>. <why>" then "2 of 3 so far."
   - They typed their own answer (Other): if it plainly means the right answer, count it right;
     otherwise count it as skipped and give the answer and why kindly.
   Keep a list of the question ids answered right, wrong and skipped.
4. After the last question:
   `quiz record --round <round> --right <ids> --wrong <ids> --skipped <ids>`
   (leave out an empty list). It saves the answers and the readiness, and prints one line such as
   "Round 2: 4 of 5 (80%). Readiness ███████░░░ 69%: you know 18 of the 26 core questions. Best
   round 100%, last round 80%." Show that line as it is: the bar is the picture.

### 3. Another round?

One AskUserQuestion, header "Quiz":
- "Another 5 questions" (put first while readiness is under 100%): "Questions you missed come
  back, then new ones."
- "That's enough for now": "Your score is saved. Say quiz me any time."

At 100% readiness, say so plainly ("You know every core question. The rest are practice."),
then offer practice rounds the same way, or the cheat sheet in the Instant Expert page for a
last look before the demo.

## When something goes wrong

- **`quiz` says the pack has too few questions**: the crash course needs rebuilding with more
  quiz questions and words (the instant-expert skill), then try again.
- **`record` says the round is already recorded**: the round was saved earlier; run
  `quiz round` for the next one.
- **They want to start the score again**: ask once to confirm, then move
  `04_Demo/expert/quiz-history.json` into `_superseded/` as "quiz-history (vN superseded).json"
  and run `quiz status`.
- **The Studio shows an older readiness after the pack was rebuilt**: `quiz status` puts the
  saved score back.
