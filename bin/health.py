#!/usr/bin/env python3
"""Setup and settings for Health OS. Everything is opt-in: a module you never turned on stores nothing.

  health.py init                       create data/config.json with every module unanswered
  health.py setup                      ask the setup questions right here, no AI needed; stop and resume any time
  health.py status                     what is on, off, and not asked yet
  health.py on <module>...             opt in          (modules: health.py status)
  health.py off <module>...            opt out; forgets answers only it used, keeps its files and lists them
  health.py set <key> <value|skip>     answer a question (keys: health.py keys)
  health.py keys                       every question, its answer, and what it is used for
  health.py targets [--write]          estimate daily calories and macros; --write saves them
  health.py target <name> <n>...       set your own numbers, e.g. target kcal 2200 protein 130
                                       (under 1200 kcal needs --clinician: only for a plan your clinician set)
  health.py doctor                     checks; exit 1 on any FAIL
"""
import csv, json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("HEALTH_OS_DATA") or ROOT / "data")
CONFIG, TARGETS, PROFILE = DATA / "config.json", DATA / "targets.json", DATA / "profile.md"

# module: (what you get, what it stores)
MODULES = {
    "food": ("log meals; count calories, protein, carbs, fat, fiber", ["log.csv", "foods.csv", "targets.json"]),
    "weight": ("log weigh-ins and see the trend", ["weight.csv"]),
    "training": ("log workouts and cardio; keep a plan", ["workouts.csv", "exercise.csv", "plan.csv"]),
    "coach": ("'what should I do today', from your plan and how you feel (needs training)", ["checkin.csv"]),
    "supplements": ("log what you take, with a daily checklist", ["supplements.csv", "supp-plan.json"]),
    "labs": ("import blood tests; see trends and out-of-range results", ["labs/", "labs.csv", "labs-manual.csv", "lab-goals.json"]),
    "treatment": ("log dates of a recurring treatment, such as an injection, and line labs up with it", ["treatment.csv"]),
    "progress": ("waist and other measurements, progress photos", ["measurements.csv", "photos/"]),
    "medical": ("conditions, medicines, allergies, injuries, so advice takes them into account", ["profile.md"]),
    "reminders": ("nudges on this computer or your phone", ["reminders.json"]),
}


def number(lo, hi):
    def check(v):
        n = float(v)
        if not lo <= n <= hi:
            raise ValueError(f"must be {lo} to {hi}")
        return int(n) if n == int(n) else n
    return check


def height(v):
    """170, or feet and inches: 5'7, 5 ft 7, 67 in. Kept in cm."""
    if m := re.fullmatch(r"(\d)\s*(?:'|ft|feet|foot)\s*(\d{1,2})?\s*(?:\"|''|in|inches)?", v.strip().lower()):
        if int(m[2] or 0) > 11:
            raise ValueError("inches go from 0 to 11")
        v = (int(m[1]) * 12 + int(m[2] or 0)) * 2.54
    elif m := re.fullmatch(r"(\d{2})\s*(?:\"|in|inches)", v.strip().lower()):
        v = int(m[1]) * 2.54
    return number(100, 250)(round(float(v), 1))


def choice(*opts):
    def check(v):
        if v.lower() not in opts:
            raise ValueError("must be one of: " + ", ".join(opts))
        return v.lower()
    return check


# key: (validator, modules that use it (empty = always asked), why it is asked)
KEYS = {
    "units": (choice("metric", "imperial"), (), "kg and cm, or lb and inches"),
    "goal_note": (str, (), "your main goal in your own words; every suggestion starts from it"),
    "safety_screen": (choice("yes", "no"), ("food",), "is any of these true: under 18, pregnant or breastfeeding, a current or past eating "
                      "disorder, or a condition where a clinician sets your diet? 'yes' stops calorie estimates; which one is never stored"),
    "goal": (choice("lose", "maintain", "gain"), ("food",), "direction for the calorie estimate"),
    "rate_pct": (number(0.1, 1), ("food",), "if losing: percent of body weight per week (default 0.5, max 1)"),
    "age": (number(1, 120), ("food",), "calorie formula"),
    "height_cm": (height, ("food",), "calorie formula"),
    "start_weight": (number(25, 500), ("food",), "calorie formula, in your units; the latest weigh-in replaces it"),
    "formula_sex": (choice("male", "female", "average"), ("food",), "the calorie formula has two versions; 'average' uses the middle"),
    "activity": (choice("sedentary", "light", "moderate", "high"), ("food",), "calorie formula: how much you move in a normal week"),
    "labs_every_days": (number(7, 3650), ("labs",), "how often your clinician wants blood work; skip = never nudge"),
}


def load():
    if not CONFIG.exists():
        sys.exit("not set up yet: say \"set me up\" to your agent, or run bin/health.py init")
    c = json.loads(CONFIG.read_text())
    c["modules"] = {m: c.get("modules", {}).get(m) for m in MODULES}
    c.setdefault("answers", {})
    return c


def save(c):
    write_json(CONFIG, c)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")  # never leave a half-written file
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def is_on(module):
    return load()["modules"].get(module) is True


def require(module):
    """Every command that stores or reads personal data goes through this."""
    if not is_on(module):
        sys.exit(f"'{module}' is off, so nothing was read or saved. To opt in: bin/health.py on {module}")


def answer(key):
    v = load()["answers"].get(key)
    return None if v == "skip" else v


def unit():
    return "lb" if answer("units") == "imperial" else "kg"


def asked_keys(c):
    """Questions that apply: general ones, plus those of modules that are on."""
    a = c["answers"]
    out = []
    for k, (_, mods, _) in KEYS.items():
        if mods and not any(c["modules"].get(m) for m in mods):
            continue
        if k != "safety_screen" and mods == ("food",) and a.get("safety_screen") != "no":
            continue  # no estimate will be made, so don't collect its inputs
        if k == "rate_pct" and a.get("goal") != "lose":
            continue
        out.append(k)
    return out


def unfinished(c):
    """What was never asked: (modules, questions)."""
    return [m for m, v in c["modules"].items() if v is None], [k for k in asked_keys(c) if k not in c["answers"]]


def status():
    c = load()
    for m, (what, _) in MODULES.items():
        print(f"{ {True: 'on ', False: 'off', None: ' ? '}[c['modules'][m]] }  {m:<12} {what}")
    todo, keys = unfinished(c)
    if todo:
        print("not asked yet (modules):", ", ".join(todo))
    if keys:
        print("not asked yet (questions):", ", ".join(keys))
    print("setup: " + ("not finished" if todo or keys else "complete"))


def switch(mods, on):
    c = load()
    bad = [m for m in mods if m not in MODULES]
    if bad or not mods:
        sys.exit(f"unknown module {', '.join(bad) or '(none given)'}. Modules: {', '.join(MODULES)}")
    for m in mods:
        c["modules"][m] = on
    if c["modules"]["coach"] and not c["modules"]["training"]:
        sys.exit("coach needs training. Nothing changed: turn training on too, or turn coach off as well")
    gone = [k for k in c["answers"] if KEYS.get(k, (0, ()))[1] and k not in asked_keys(c)]
    for k in gone:
        del c["answers"][k]
    save(c)
    for m in mods:
        print(f"{m}: {'on' if on else 'off'}")
        left = [str(DATA / f) for f in MODULES[m][1] if (DATA / f).exists()]
        if not on and left:
            print("  still on disk; delete by hand if you want them gone: " + ", ".join(left))
    if gone:
        print("forgot answers no longer needed: " + ", ".join(gone))
    if not on and (DATA / "reminders.json").exists():
        print("reminders you wrote yourself are kept; check them with: bin/remind.py list")


def has_units_data():
    """True once a number was saved in the current unit; switching then would silently relabel it."""
    for name, col in (("weight.csv", "weight"), ("workouts.csv", "load"), ("measurements.csv", "value")):
        p = DATA / name
        if p.exists():
            with p.open(newline="") as f:
                if any(r.get(col) for r in csv.DictReader(f)):
                    return True
    return False


def set_key(key, value):
    if key not in KEYS:
        sys.exit(f"unknown key {key}. Keys: {', '.join(KEYS)}")
    c = load()
    if key not in asked_keys(c):
        sys.exit(f"{key}: not needed with your current choices, so it was not saved (see: health.py keys)")
    if value.lower() == "skip":
        value = "skip"
    else:
        try:
            value = KEYS[key][0](value)
        except ValueError as e:
            sys.exit(f"{key}: {e}")
    old = c["answers"].get(key)
    if key == "units" and old in (None, "skip"):
        old = "metric"  # what unit() assumes until answered
    if key == "units" and old != value and (has_units_data() or c["answers"].get("start_weight") not in (None, "skip")):
        sys.exit(f"units: you already have numbers saved in {old} units; convert those files and start_weight first. Nothing changed")
    if key == "safety_screen" and value != "no":
        for k in ("goal", "rate_pct", "age", "height_cm", "start_weight", "formula_sex", "activity"):
            c["answers"].pop(k, None)  # only used for the estimate, so don't keep them
    c["answers"][key] = value
    save(c)
    print(f"{key} = {value}")
    if key == "safety_screen" and value != "no" and TARGETS.exists():
        TARGETS.unlink()
        print("calorie and macro targets removed; numbers from a clinician can be entered with: health.py target kcal <n> protein <n>")


QUESTIONS = {
    "units": "Kilograms or pounds? (metric / imperial)",
    "goal_note": "What do you want out of this, in your own words?",
    "safety_screen": "Is any of these true for you: under 18, pregnant or breastfeeding, a current or past eating disorder, or a condition where\n"
                     "a clinician sets your diet? You won't be asked which. (yes / no)",
    "goal": "Do you want to lose, maintain or gain weight?",
    "rate_pct": "How fast, in percent of body weight a week? 0.5 is a good start, 1 is the most.",
    "age": "How old are you?",
    "height_cm": "How tall are you? (170, or 5'7)",
    "start_weight": "What do you weigh, in your units?",
    "formula_sex": "The calorie formula has two versions. Which one? (male / female / average)",
    "activity": "How active is a normal week? (sedentary: desk job / light: exercise 1-3 days / moderate: 3-5 days / high: hard, 6-7 days)",
    "labs_every_days": "How often does your clinician want blood work, in days?",
}


NEXT = {  # what each part still needs after the questions; shown at the end of setup
    "food": 'log a meal: bin/macros.py add "Oatmeal" 300 10 54 5   (or tell your AI what you ate)',
    "weight": "log a weigh-in: bin/macros.py weight <number>",
    "training": "load a plan if you want one: bin/macros.py import-plan examples/full-body.csv",
    "supplements": 'make your checklist: bin/macros.py supp-plan "Vitamin D" 1 "<dose>"',
    "labs": 'add results: bin/labs.py add 2024-01-31 "LDL" 96 --ref 0-99',
    "treatment": 'log the last date: bin/labs.py dose "<name>" 2024-01-31',
    "progress": "log a measurement: bin/macros.py measure waist <number>   (photos: docs/PROGRESS.md)",
    "medical": "write conditions, medicines, allergies and injuries you want considered in data/profile.md",
    "reminders": "choose where they go, then schedule: bin/remind.py channel desktop, bin/remind.py install",
}


def setup(ask=input):
    """The onboarding questions without any AI, so nothing important depends on a model asking it. Saves after every answer."""
    if not CONFIG.exists():
        save({"modules": dict.fromkeys(MODULES), "answers": {}})
    print("Your data is saved as plain files on this computer: " + str(DATA) + "\nIf you use an AI with it, what you type goes to that AI's provider, "
          "unless the model runs on your computer.\nPress Enter to skip any question. Ctrl-C stops; you can carry on later.")
    if "goal_note" not in load()["answers"] and ask("OK to go on? [y/N] ").strip().lower() not in ("y", "yes"):
        print("Nothing was asked or saved. Start again any time.")
        return False
    asked = lambda k: k in load()["answers"]

    def question(k):
        while not asked(k):
            print("\n" + QUESTIONS[k])
            try:
                set_key(k, ask("> ").strip() or "skip")
            except SystemExit as e:
                print(e)

    question("goal_note")
    question("units")
    if unfinished(load())[0]:
        print("\nNow pick the parts you want. Everything stays off unless you type y.")
    for m, (what, _) in MODULES.items():
        c = load()
        if c["modules"][m] is None:
            yes = not (m == "coach" and not c["modules"]["training"]) and ask(f"  {m}: {what}? [y/N] ").strip().lower() in ("y", "yes")
            c["modules"][m] = yes
            save(c)
    while left := unfinished(load())[1]:
        question(left[0])
    if is_on("food") and answer("safety_screen") == "no" and not TARGETS.exists():
        print()
        try:
            targets(False)
            if ask("Use these numbers? You can change them later. [y/N] ").strip().lower() in ("y", "yes"):
                targets(True)
        except SystemExit as e:
            print(e)
    elif is_on("food") and answer("safety_screen") != "no":
        print("\nNo calorie targets then. You can still log food, or turn it off with: bin/health.py off food")
    print("\nThe questions are done. Change anything with bin/health.py on, off or set.")
    todo = [f"  {m}: {NEXT[m]}" for m in MODULES if m in NEXT and is_on(m)]
    if todo:
        print("Next, for the parts you picked:\n" + "\n".join(todo))
    print("Your data exists only on this computer: see Backup in docs/PRIVACY.md.")
    return True


def keys():
    c = load()
    for k in asked_keys(c):
        print(f"{k:<16} {str(c['answers'].get(k, '?')):<12} {KEYS[k][2]}")


# Sources and strength of evidence for every number below: docs/EVIDENCE.md
ACTIVITY = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "high": 1.725}
SEX = {"male": 5, "female": -161, "average": -78}
FLOOR = {"male": 1500, "female": 1200, "average": 1500}


def estimate(a, kg, trains):
    """(targets, notes) from answers and body weight in kg. Raises ValueError when no estimate should be made."""
    if a.get("safety_screen") != "no":
        raise ValueError("no calorie estimate: the safety question was answered yes, skipped or not asked. "
                         "Numbers from a clinician can be entered with: health.py target kcal <n> protein <n>")
    need = [k for k in ("age", "height_cm", "formula_sex", "activity", "goal") if a.get(k) in (None, "skip")]
    if need or not kg:
        raise ValueError("no estimate without: " + ", ".join(need + ([] if kg else ["start_weight"])) + ". Food logging works without targets")
    if a["age"] < 18:
        raise ValueError("no calorie estimate under 18: ask a clinician")
    m = a["height_cm"] / 100
    bmi = kg / m ** 2
    if a["goal"] == "lose" and bmi < 18.5:
        raise ValueError("no weight-loss estimate: this weight is already in the underweight range. Please talk to a clinician")
    tdee = (10 * kg + 6.25 * a["height_cm"] - 5 * a["age"] + SEX[a["formula_sex"]]) * ACTIVITY[a["activity"]]
    kcal, notes = tdee, [f"estimated maintenance {tdee:.0f} kcal; real needs differ from person to person, so adjust from 2-4 weeks of weigh-ins"]
    if a["goal"] == "lose":
        rate = a.get("rate_pct")
        rate = 0.5 if rate in (None, "skip") else rate
        kcal -= kg * rate / 100 * 7700 / 7
        floor = FLOOR[a["formula_sex"]]
        if kcal < floor:
            kcal = min(floor, tdee)
            notes.append(f"held at {kcal:.0f} kcal, so loss will be slower than {rate}%/week; going lower needs a clinician")
    elif a["goal"] == "gain":
        kcal *= 1.1
    per_kg = 1.6 if trains else 1.2
    if trains and a["goal"] == "lose":
        notes.append("protein is the low end of 1.6-2.4 g/kg; lean people who lift hard while losing may want more")
    protein = per_kg * min(kg, 30 * m ** 2)  # weight capped at BMI 30: protein need doesn't grow with all extra fat
    fat = kcal * 0.30 / 9
    t = {"kcal": round(kcal, -1), "protein": protein, "carbs": max(0, (kcal - protein * 4 - fat * 9) / 4), "fat": fat,
         "fiber": kcal / 1000 * 14, "sodium": 2300, "added_sugar": kcal * 0.10 / 4}
    return {k: int(round(v)) for k, v in t.items()}, notes


def current_kg(c):
    w = c["answers"].get("start_weight")
    p = DATA / "weight.csv"
    if c["modules"]["weight"] and p.exists():
        with p.open(newline="") as f:
            logged = sorted((r for r in csv.DictReader(f)), key=lambda r: r["date"])
        if logged:
            w = float(logged[-1]["weight"])
    return None if w in (None, "skip") else w * (0.45359237 if c["answers"].get("units") == "imperial" else 1)


def targets(write):
    require("food")
    c = load()
    try:
        t, notes = estimate(c["answers"], current_kg(c), bool(c["modules"]["training"]))
    except ValueError as e:
        sys.exit(str(e))
    print(" · ".join(f"{k} {v}" for k, v in t.items()))
    for n in notes:
        print("- " + n)
    if write:
        old = json.loads(TARGETS.read_text()) if TARGETS.exists() else {}
        write_json(TARGETS, {**old, **t})  # keep numbers the estimate doesn't cover
        print(f"saved to {TARGETS}")
        if old.get("by_weekday"):
            print("- your weekday overrides were kept; check that they still fit")
    else:
        print("not saved; add --write to use these")


def set_targets(args):
    require("food")
    clinician = "--clinician" in args
    args = [a for a in args if a != "--clinician"]
    ok = ("kcal", "protein", "carbs", "fat", "fiber", "sodium", "added_sugar", "potassium")
    if not args or len(args) % 2:
        sys.exit("usage: health.py target kcal 2200 protein 130")
    t = json.loads(TARGETS.read_text()) if TARGETS.exists() else {}
    for k, v in zip(args[::2], args[1::2]):
        if k not in ok:
            sys.exit(f"unknown target {k}. Use: {', '.join(ok)}")
        try:
            t[k] = number(0, 20000)(v)
        except ValueError:
            sys.exit(f"{k}: '{v}' is not a number from 0 to 20000. Nothing changed")
    if t.get("kcal", 9999) < 1200 and not clinician:
        sys.exit("under 1200 kcal a day is only safe when a clinician set it. If yours did, add --clinician. Nothing changed")
    write_json(TARGETS, t)
    print(json.dumps(t))


def doctor():
    c, bad = load(), 0

    def line(level, msg):
        nonlocal bad
        bad += level == "FAIL"
        print(f"{level:<4} {msg}")

    line("ok" if sys.version_info >= (3, 9) else "FAIL", f"Python {sys.version.split()[0]} (needs 3.9+)")
    if (ROOT / ".git").exists():
        tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "data"], capture_output=True, text=True).stdout.split()
        line("FAIL" if tracked else "ok", f"personal files tracked by git: {len(tracked)}" + (" -> git rm -r --cached data" if tracked else ""))
    todo = sum(unfinished(c), [])
    line("WARN" if todo else "ok", "setup: " + ("not asked yet: " + ", ".join(todo) if todo else "complete"))
    if c["modules"]["labs"] and not shutil.which("pdftotext"):
        line("WARN", "pdftotext missing: LabCorp PDF import won't work (brew install poppler / apt install poppler-utils); adding results by hand does")
    if c["modules"]["food"] and not TARGETS.exists() and c["answers"].get("safety_screen") == "no":
        line("WARN", "no targets set; logging works, there is just nothing to compare with")
    return 1 if bad else 0


def main(argv):
    cmd, args = (argv[0] if argv else ""), argv[1:]
    if cmd == "init":
        if CONFIG.exists():
            print(f"already set up: {CONFIG}")
        else:
            save({"modules": dict.fromkeys(MODULES), "answers": {}})
            print(f"created {CONFIG}; every module is off until you say yes")
        return status()
    if cmd == "status":
        return status()
    if cmd == "setup":
        try:
            setup()
            return
        except (EOFError, KeyboardInterrupt):
            print("\nSaved so far. Carry on with: bin/health.py setup")
            return
    if cmd in ("on", "off"):
        return switch(args, cmd == "on")
    if cmd == "set" and len(args) >= 2:
        return set_key(args[0], " ".join(args[1:]))
    if cmd == "keys":
        return keys()
    if cmd == "targets":
        return targets("--write" in args)
    if cmd == "target":
        return set_targets(args)
    if cmd == "doctor":
        return doctor()
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
