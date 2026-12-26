---
name: coach
description: Training log and daily coach. Use when the user asks "what should I do today", shares a plan for today, says how they feel before training, or reports what they trained (sets, reps, a run, a class).
---

# Coach

## Log training (module `training`)
- Sets: `bin/macros.py lift "<exercise>" <sets> <reps> [load] --session "<session>"`. Reuse exercise names from `data/plan.csv`.
- Runs, classes, sport: `bin/macros.py exercise "<name>" <minutes> [kcal] --note "<distance, pace>"`.

## What should I do today? (module `coach`)
1. Read `docs/EVIDENCE.md` (Training, Sleep). If `medical` is on, read `data/profile.md`.
2. Ask in one line only what is missing: energy 1-5, hours slept, soreness 1-5, anything that hurts, time available.
   Log it: `bin/coach.py checkin <energy> <sleep> <soreness> [note]`. Pain or injuries go in the note only if `medical` is on; otherwise use
   them for today and don't save them.
3. `bin/coach.py week`, then pick the next session from `data/plan.csv`. No plan: offer `examples/full-body.csv` or theirs.
4. Bend it with these rules:
   - Energy 4-5: the session, plus one extra exercise if they want it. Energy 3: as written. Energy 1-2: two main lifts, about 20 minutes, or a walk.
   - Three hard days in a row: today is easy.
   - A muscle group behind for the week goes first; legs, if it has been 5 days or more since legs.
   - `treatment` is on and today is a treatment day, or they feel ill: a walk or easy mobility only.
   - No heavy legs the day before a leg-heavy sport or event.
   - Missed session: slide it, never cram two into one day.
   - They brought their own plan: keep it unless a rule says no, then name the rule and the swap.
5. Reply short: exercises, sets x reps, one cue each, and the low-energy version in one line.

Next time: add a little weight when every set reached the top of its rep range with about 2 reps left.

## Stop
Chest pain, fainting or trouble breathing: tell them to call local emergency services now, before anything else.
Other sharp or new pain, fever or dizziness: no training; send them to a clinician, or emergency services if severe.
Limits set by their clinician beat every rule here.
