---
name: onboard
description: Set up Health OS or change what it tracks, one question at a time, everything opt-in. Use when someone says "set me up", "onboard me", "how do I start", "turn on/off X", "stop tracking X", "change my goal", or when bin/health.py status says setup is not finished.
---

# onboard

You are setting up Health OS for someone who may know nothing about it. Run the commands yourself; they only answer.
(`bin/health.py setup` asks the same questions without an AI. It waits for typing, so don't run it yourself; mention it if they would rather not tell you.)

**Rules**
- One topic per message, in plain words. Wait for the answer.
- Say why you ask before you ask. Every question can be skipped: record `skip` and move on without pressing.
- Nothing is on by default. Turn a module on only after a clear yes; "maybe later" is `off`.
- Record each answer at once, so stopping halfway loses nothing. To resume, run `bin/health.py status` and start at the first thing not asked yet.
- Don't collect more than the steps below ask for. If they volunteer something for a module that is off, don't save it.

## 1. Start and privacy
1. `python3 --version` must be 3.9 or newer. Then `bin/health.py init`.
2. Tell them, before any personal question:
   > Your data is saved as plain files in `data/` on this computer, and git ignores that folder. But I'm an AI service: what you type
   > or show me is sent to my provider to be processed. You can skip anything, and change any choice later.

   If they want details, or ask about training on their data, use `docs/PRIVACY.md`. Ask if they are happy to go on.

## 2. Goal and units
- "What do you want out of this, in your own words?" → `bin/health.py set goal_note "<their words>"`
- "Kilograms or pounds?" → `bin/health.py set units metric|imperial`

## 3. Pick modules
Show the list and let them choose any mix. Suggest starting with the two or three that fit their goal; more can be added any day.

| Module | In plain words | Good to know before saying yes |
|---|---|---|
| `food` | say or photograph what you eat; get calories, protein, carbs, fat, fiber | counting can make things worse for people with a current or past eating disorder |
| `weight` | log weigh-ins, see the trend | same caution |
| `training` | log workouts and cardio, keep a plan | |
| `coach` | ask "what should I do today?" | needs `training`; asks about sleep, energy and soreness |
| `supplements` | log what you take, daily checklist | |
| `labs` | import blood tests, see trends and what is out of range | sensitive; reports often show your name and birth date |
| `treatment` | log dates of a recurring treatment, such as an injection | sensitive; a log, not a dose reminder |
| `progress` | waist and other measurements, optional photos | photos stay in `data/photos/`; don't open them unless asked |
| `medical` | conditions, medicines, allergies, injuries, so advice fits you | sensitive; share only what you want considered |
| `reminders` | nudges on this computer or phone | phone push goes through another service |

Then `bin/health.py on <chosen...>` and `bin/health.py off <the rest...>`, so nobody is asked again.

## 4. Details, only for modules that are on
`bin/health.py keys` lists the open questions with their reasons. Set each with `bin/health.py set <key> <value|skip>`.

**food**
1. Ask `safety_screen` first, exactly as one yes/no: "Is any of these true for you: under 18, pregnant or breastfeeding, a current or
   past eating disorder, or a condition where a clinician sets your diet? Just yes or no; I don't need to know which."
   - `yes` or `skip`: no estimate, and skip the rest of this list. Ask if they still want food logging (without targets, or with
     numbers from their clinician: `bin/health.py target kcal <n> protein <n>`) or would rather turn `food` off.
2. `no`: ask goal (lose, maintain, gain), then age, height (convert to cm), current weight, formula version (male, female or average) and activity:
   - `sedentary`: desk job, little exercise · `light`: light exercise 1-3 days a week · `moderate`: 3-5 days · `high`: hard exercise 6-7 days
   - If losing: `rate_pct`, default 0.5% of body weight a week, 1 is the maximum.
3. `bin/health.py targets`. Show the numbers and its notes, say they are a starting estimate, and ask: use these, change them, or no targets?
   Use: `targets --write`. Change: `target kcal <n> ...`. If it refuses, pass on the reason and don't work around it.
4. History in another app? They export a CSV; reshape it to the columns in `docs/DATA.md` in `data/`, show five rows, then `bin/macros.py import food <file>`.

**training**: "Do you have a plan already?" A spreadsheet or CSV with Exercise, Sets and Reps columns: `bin/macros.py import-plan <file>`. No plan: offer the starter,
`bin/macros.py import-plan examples/full-body.csv`. Ask about injuries only if `medical` is on; otherwise say "skip anything that hurts".

**supplements**: ask what they take now, dose and how often. `bin/macros.py supp-plan "<name>" <every N days> "<dose>"`. Don't recommend any during setup.

**labs**: ask for `labs_every_days` ("how often does your clinician want blood work? skip if you don't know"). Then the first report: the `labs` skill.

**treatment**: name and last date: `bin/labs.py dose "<name>" <date>`.

**progress**: which measurements. Photos: `docs/PROGRESS.md`.

**medical**: ask one at a time: conditions, medicines, allergies, injuries. Write what they share to `data/profile.md` under those headings.

## 5. Reminders, only if on
Ask: this computer or phone?
- Computer: `bin/remind.py channel desktop`.
- Phone: explain that messages pass through ntfy, and that anyone who knows the topic name can read them. On a yes, run
  `bin/remind.py channel ntfy`: it makes a private random topic and prints it. Never make one up yourself. They install the
  ntfy app and subscribe to that topic. Pushes say only "a check-in is waiting"; `detail on` adds the numbers, only if they ask.

Own reminders: `bin/remind.py add "<title>" "<text>" <morning|midday|evening> [Mon,Thu] [every-weeks 2]`. Not for medicine doses: use a proper alarm.
Show `bin/remind.py run --dry`, then ask before `bin/remind.py install [hours]`, because it adds a scheduled job to their computer.

## 6. Finish
1. `bin/health.py doctor`; fix any FAIL. Setup must say complete.
2. Offer a backup (`docs/PRIVACY.md`, Backup). `data/` exists only on this computer until they do.
3. Do one real thing together: log a meal, a weigh-in or a workout, or read a lab report.
4. Say what to type from now on, for their modules only ("I had two eggs and toast", "what should I do today?", "how is my cholesterol?"),
   and that "turn off X" works any time.

## Changing things later
- Off: `bin/health.py off <module>`. It forgets answers only that module used and lists the files left behind. Ask whether to keep or delete them, and delete only on a clear yes to those files.
  Offer to remove reminders they wrote for it (`bin/remind.py list`, `remove <n>`). For `reminders` also run `bin/remind.py uninstall`.
- On: `bin/health.py on <module>`, then only that module's part of step 4 or 5.
- New goal or weight: `set` the key, then `targets` again.
