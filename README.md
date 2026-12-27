> ⭐ **If Health OS helps you, please leave a star.** It helps other people find it.

# Health OS

**Turn the AI you already use into a health coach that remembers your numbers.**

Your meals are in one app, your lifts in another, your blood tests in a PDF you opened once. Health OS puts them in one place and lets you just
talk to it:

> **You:** two eggs, toast and a coffee with milk
> **Health OS:** Logged: 355 kcal, 17 g protein. 1,275 kcal and 107 g protein left today.
>
> **You:** slept 5 hours, legs are sore. what should I do today?
> **Health OS:** Upper body, kept short: two lifts, 20 minutes. Legs can wait for tomorrow.
>
> **You:** here's my blood test
> **Health OS:** One result is out of range: glucose 104 (70-99). Here are two questions to ask your doctor.

**What it can do, and you pick which parts:**

🍳 calories and macros from a sentence or a photo · 🎯 targets built around your goal · ⚖️ weight trend · 🏋️ workouts, cardio and your plan ·
🧭 "what should I do today?" coaching · 🩸 blood tests over time · 💊 supplements and a daily checklist · 💉 treatment dates next to your labs ·
📏 waist and progress photos · 🩺 allergies, conditions and injuries taken into account · 🔔 reminders

**Why not another app?** No account, no subscription of its own, no ads. Your records are plain files on your computer that you can open, move or
delete. Nothing is on until you say yes.

**Works with** Claude Code, Codex, Gemini CLI, Cursor, Copilot, local models, or any chatbot you can paste into. [Pick yours](docs/ANY-AI.md).

> Not a medical device and not medical advice. Lab results out of range, symptoms and anything about medicine belong with your clinician.

## Get started

**Just want to try it?** Paste [this prompt](docs/CHATBOT.md) into ChatGPT, Claude, Gemini or any chatbot. Nothing to install, works on a phone.

**The full version** keeps your files and history for you. You need Python 3.9+, macOS or Linux, and an AI agent:

```sh
git clone https://github.com/m0hamedb3ngab5ia/health-os-template.git health-os && cd health-os
claude        # or: codex, gemini, your editor's agent, or bin/chat.py --model <any model>
```

Then say **"set me up"**. It takes about 10 minutes, asks one thing at a time, says why it asks, and lets you skip any question or stop and come back.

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

It lives in `data/`, which git ignores. No account, server or analytics. Your AI provider does process what you tell it, unless you run a
[local model](docs/ANY-AI.md): read
[docs/PRIVACY.md](docs/PRIVACY.md) before sharing lab results. It also covers backup and deleting.

Calorie targets come from published formulas, with limits built in: no estimate under 18, in pregnancy, with an eating disorder history or on a
clinician-set diet, and no weight-loss target if you are underweight. Every number and its source: [docs/EVIDENCE.md](docs/EVIDENCE.md).

## Without any AI

```sh
bin/health.py setup      # the same questions, asked by the program
bin/macros.py add "Oatmeal" 300 10 54 5 --fiber 8
bin/macros.py today
```

Run any script in `bin/` without arguments for usage. File formats and importing from other apps: [docs/DATA.md](docs/DATA.md).

## Make it yours

Skills in `.claude/skills/` are plain Markdown: edit the reply format, coaching rules or supplement table. Only LabCorp PDFs have an automatic
importer; for other labs the agent reads the report and you confirm the values.

## License

[MIT](LICENSE): use it, change it, share it, commercially too. Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
