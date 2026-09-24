# FE Lock-In

An all-in-one study platform for the **NCEES FE Electrical and Computer** exam,
built around a 20-day plan ending on exam day, **Wednesday, October 14, 2026**.
No build step, no server: open `index.html` in a browser.

## What's inside

| Area | What you get |
|---|---|
| **Today** | Countdown, the morning message, today's blocks with one-click start, a catch-up list when you fall behind, and a readiness bar for every knowledge area |
| **Study plan** | Day-by-day schedule covering all 17 areas of the E&C spec, front-loaded by exam weight. Weekly quiz every Sunday, a half-length checkpoint mock on Oct 3, a full mock on Oct 10, final review Oct 12, a light exam eve Oct 13. One click rebuilds it from today if you slip |
| **Lessons** | 35 lesson blocks (about 75-90 minutes each with practice) across Math, Prob & Stats, Ethics, Econ, Materials, Circuits, Linear Systems, Signal Processing, Electronics, Power, EM, Controls, Comms, Networks, Digital, Computer Systems, Software. Each has worked examples, exam traps, the handbook chapter to use, and a "know this cold" formula |
| **Practice** | 400+ hand-written problems with worked solutions, plus 64 generators that produce fresh numeric variants every time. Instant feedback, a handbook search keyword for every question, custom sets by topic, weakest-topic sets, and an error log you redo until each miss is fixed |
| **Weekly quizzes** | 20 questions on exactly what that week covered, at exam pace (58 minutes), answers revealed at the end |
| **Mock exams** | Full 110-question mock (5 h 20 min, two sections of 55, optional 25-minute break, section 1 locks after you submit, like the real CBT) and a 55-question half mock. Questions are allocated by the NCEES ranges |
| **Equation sheet** | 310 formulas grouped by area, searchable, with a quiz-yourself mode that hides each formula until you tap it |
| **Textbooks** | Official NCEES material, free open textbooks and MIT OpenCourseWare courses per topic, and the standard references, plus an exam-day checklist |
| **Progress** | Score history for quizzes and mocks, accuracy per area, and a "where the points are" ranking (exam weight × miss rate) |

Progress saves in the browser. In the hosted Claude artifact it also syncs to
your private copy on your account, so phone and laptop stay in step. Export and
import a JSON backup from Settings.

## Morning reminders

- **Claude routine**: a message at 7:00 AM Pacific every day, sent as a phone
  notification and email, with that day's topics, the formula to know cold, and a push.
- **Calendar backup**: `reminders.ics` has a 7:00 AM event and alert for every
  day of the plan. Import it into Google Calendar, Apple Calendar, or Outlook.
  Regenerate it with `node fe-study/tools/reminders.js` if you change dates.

## The exam, in numbers

110 questions in 5 hours 20 minutes of exam time inside a 6-hour appointment,
about 2 minutes 55 seconds per question. The only reference allowed is the
NCEES FE Reference Handbook, shown on screen as a searchable PDF. Download your
free copy from MyNCEES and practice with it open.

## Developing

```sh
node fe-study/tools/validate.js --plan   # content checks, generator fuzzing, plan print-out
node fe-study/tools/build.js              # one self-contained file: fe-study/dist/fe-lock-in.html
node fe-study/tools/reminders.js --text   # the daily reminder messages
```

`validate.js` checks every problem (unique ids, valid answers, distinct
choices), runs each generator over 400 seeds, and, if the `katex` npm package is
available (`NODE_PATH=... node ...`), parses every formula in strict mode.

| Path | Contents |
|---|---|
| `js/data/spec.js` | Knowledge areas, NCEES question ranges, study-unit order, mock allocation |
| `js/data/lessons-*.js` | Lesson text (HTML with `\( \)` / `\[ \]` math) |
| `js/data/problems-*.js` | Static problem bank |
| `js/data/generators.js` | Parametric problem generators |
| `js/data/equations.js`, `library.js` | Equation sheet, references, exam-day checklist |
| `js/plan.js` | Plan builder, morning messages, calendar export (works in Node too) |
| `js/app.js` | The app: views, practice and exam engine, stats, storage and sync |

The knowledge areas and question ranges follow the NCEES FE Electrical and
Computer specification in effect since July 2020. Check ncees.org for the
current version before exam day.
