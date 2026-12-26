# Health OS

A personal health system you talk to. Tell your AI agent what you ate, what you lifted or what your blood test says; it logs it, keeps the totals
and answers from your own numbers. Everything is a plain file on your computer, and **every part is opt-in**.

It runs on [Claude Code](https://code.claude.com/docs) or any coding agent that reads `AGENTS.md`. The scripts need Python 3.9+ and nothing else,
on macOS or Linux.

> Not a medical device and not medical advice. Lab results out of range, symptoms and anything about medicine belong with your clinician.

## Get started

```sh
git clone https://github.com/m0hamedb3ngab5ia/health-os-template.git health-os && cd health-os
claude
```

Then say **"set me up"**. Setup asks one thing at a time, says why it asks, and lets you skip any question. It takes about 10 minutes, and you
can stop and come back.

1. **Privacy:** what stays on your computer and what your AI provider sees.
2. **Goal and units:** in your own words.
3. **Pick what you want:** nothing is on until you say yes.
4. **Details for those parts only:** say no to food tracking and you are never asked your weight for calorie targets.
5. **One real entry**, so you know how a normal day feels.

## Choose any mix

| Part | What you get | You can say |
|---|---|---|
| `food` | calories, protein, carbs, fat, fiber; targets optional | "two eggs and toast" |
| `weight` | weigh-ins and the trend | "82.4 this morning" |
| `training` | sets, cardio, your plan (or a simple starter) | "bench 3x8 at 60" |
| `coach` | today's session, fitted to sleep and energy | "what should I do today? slept 5 hours" |
| `supplements` | log, checklist, "do I need this?" from your data | "took creatine" |
| `labs` | blood tests over time, out-of-range values, goals | "here's my lab report" |
| `treatment` | dates of a recurring treatment, next to your labs | "had my injection today" |
| `progress` | waist, other measurements, photos | "waist 84" |
| `medical` | conditions, medicines, allergies, so advice fits | "I'm allergic to nuts" |
| `reminders` | nudges on your computer or phone | "remind me to weigh in" |

Change your mind any time: "turn off food", "turn on labs", or `bin/health.py off food`. A part that is off refuses to store anything.

## Your data

It lives in `data/`, which git ignores. No account, server or analytics. Your AI provider does process what you tell it: read
[docs/PRIVACY.md](docs/PRIVACY.md) before sharing lab results. It also covers backup and deleting.

Calorie targets come from published formulas, with limits built in: no estimate under 18, in pregnancy, with an eating disorder history or on a
clinician-set diet, and no weight-loss target if you are underweight. Every number and its source: [docs/EVIDENCE.md](docs/EVIDENCE.md).

## Without an agent

```sh
bin/health.py init
bin/health.py on food weight
bin/macros.py add "Oatmeal" 300 10 54 5 --fiber 8
bin/macros.py today
```

Run any script in `bin/` without arguments for usage. File formats and importing from other apps: [docs/DATA.md](docs/DATA.md).

## Make it yours

Skills in `.claude/skills/` are plain Markdown: edit the reply format, coaching rules or supplement table. Only LabCorp PDFs have an automatic
importer; for other labs the agent reads the report and you confirm the values.

## License

[MIT](LICENSE): use it, change it, share it, commercially too. Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
