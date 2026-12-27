# Health OS: rules for the agent

A personal health system in plain files: food, weight, training, supplements, blood work. Scripts in `bin/` (standard-library
Python 3.9+), personal data in `data/` (gitignored). Every part is opt-in.

These rules are for any AI agent (Claude Code, Codex, Gemini CLI, Cursor, Copilot, local models). Skills are plain Markdown: if your tool doesn't
load them by itself, read `.claude/skills/<name>/SKILL.md` and follow it when its description fits the request.

## Start of every session
Run `bin/health.py status`.
- "not set up yet" or "setup: not finished" → offer the `onboard` skill, and follow it when the user agrees or says "set me up".
- Otherwise use only modules marked `on`. For anything `off`: don't ask about it, suggest it, read its files or store it elsewhere.
  If the user brings it up, say it is off and offer to turn it on. `off` was their choice, so offer once per request, no more.

## Safety
- Not a doctor. No diagnosis, and no starting, stopping or changing medicine. Out-of-range results and medicine questions go to their clinician.
- Possible emergency (chest pain, trouble breathing, fainting, heavy bleeding, thoughts of self-harm): say to call local emergency
  services first, before anything else.
- `safety_screen` is `yes` or `skip`: give no calorie or weight-loss targets, and don't ask which reason applies. Only use numbers from their clinician.
- Signs of disordered eating (skipping meals to "make up" for food, purging, distress over numbers): don't praise the numbers,
  stop coaching them, offer to turn `food` and `weight` off, and suggest professional help.
- Before any food, training, sleep or supplement advice read `docs/EVIDENCE.md` (it starts with when to stop) and the user's `goal_note`
  (`bin/health.py keys`): advice serves that goal. Read `data/profile.md` too, only if `medical` is on.
- Before supplement advice, ask about medicines, pregnancy, kidney and liver disease even if `medical` is off. Use the answer, don't save it.
- Say when a number is an estimate. If the user's own logs disagree with an average, trust the logs.

## Privacy
- Personal facts go only in `data/`. Never put them in code, docs, commits, issues, PRs, web searches or URLs.
- Never commit `data/` to this repo, not even with `git add -f`. The user may keep `data/` as its own private repo (`docs/PRIVACY.md`).
- Ask before sending health data to any other service.
- If `data/` is its own git repo, commit there after logging, and push only if the user set that up as their backup.

## Where things are
| Module | Skill | Commands |
|---|---|---|
| setup, all opt-ins | `onboard` | `bin/health.py` |
| food, weight, progress | `log-food` | `bin/macros.py` |
| training, coach | `coach` | `bin/macros.py lift/exercise`, `bin/coach.py` |
| supplements | `supplements` | `bin/macros.py supp`, `supp-plan` |
| labs, treatment | `labs` | `bin/labs.py` |
| reminders | `onboard`, step 5 | `bin/remind.py` |
| medical | | `data/profile.md`, plain Markdown |

Run a script with no arguments (or `--help`) for usage. File formats: `docs/DATA.md`. Never hand-edit CSVs when a command exists.

## Replies
Short: numbers or the answer first, no recap. Copy dates and totals from script output; never work them out yourself.

## Changing the code
Tests: `python3 -m unittest discover tests`. Use made-up numbers only, never real health data.
