#!/usr/bin/env python3
"""Daily coach helpers.
  coach.py week [YYYY-MM-DD]                          last 7 days: sets per muscle, sport, cardio, days since legs, hard streak
  coach.py checkin <energy 1-5> <sleep hours> <soreness 1-5> [note]   append to data/checkin.csv
"""
import datetime as dt, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import health
from macros import EXERCISE, WORKOUTS, append, num, rows

CHECKIN = health.DATA / "checkin.csv"

# first match wins: arms before shoulders/chest ("overhead triceps extension", "incline curl")
MUSCLE = [
    ("legs", ("leg curl", "hamstring curl")),
    ("arms", ("curl", "tricep", "skull")),
    ("legs", ("squat", "deadlift", "lunge", "split", "nordic", "rdl", "jump", "bound", "sled", "step-up",
              "calf", "cossack", "pistol", "tib", "hamstring", "leg ", "copenhagen", "hip thrust")),
    ("back", ("pull-up", "pullup", "chin", "row", "pulldown", "hang")),
    ("shoulders", ("lateral raise", "overhead press", "delt", "face pull")),
    ("chest", ("press", "dip", "push-up", "pushup", "fly")),
]
# hard sport sessions: they count toward the hard-day streak. Edit to match what you do
SPORT = ("soccer", "football", "basketball", "volleyball", "rugby", "hockey", "tennis", "squash", "climb", "boxing", "judo", "karate",
         "wrestl", "jiu", "bjj", "mma", "crossfit", "hiit", "interval", "race")


def muscle(name):
    n = name.lower()
    return next((m for m, keys in MUSCLE if any(k in n for k in keys)), "other")


def week(lifts, sessions, today):
    start = today - dt.timedelta(days=6)
    day = lambda r: dt.date.fromisoformat(r["date"])
    sets, hard, leg_days = {}, set(), []
    for r in lifts:
        d = day(r)
        if muscle(r["exercise"]) == "legs":
            leg_days.append(d)
        if start <= d <= today:
            m = muscle(r["exercise"])
            sets[m] = sets.get(m, 0) + int(num(r["sets"]) or 1)
            hard.add(d)
    sport = cardio = 0
    for r in sessions:
        d = day(r)
        is_sport = any(k in r["name"].lower() for k in SPORT)
        if is_sport:
            hard.add(d)
        if start <= d <= today:
            if is_sport:
                sport += 1
            else:
                cardio += num(r["minutes"])
    streak, d = 0, today
    if d not in hard:
        d -= dt.timedelta(days=1)  # today not trained yet: count the streak up to yesterday
    while d in hard:
        streak, d = streak + 1, d - dt.timedelta(days=1)
    last_legs = max((x for x in leg_days if x <= today), default=None)
    return {"sets": sets, "sport": sport, "cardio_min": round(cardio),
            "days_since_legs": (today - last_legs).days if last_legs else None, "hard_streak": streak}


def main(argv):
    if argv[:1] == ["week"]:
        health.require("training")
        try:
            day = dt.date.fromisoformat(argv[1]) if len(argv) > 1 else dt.date.today()
        except ValueError:
            sys.exit("the date must be YYYY-MM-DD")
        w = week(rows(WORKOUTS), rows(EXERCISE), day)
        legs = w["days_since_legs"]
        print("sets (7 d): " + (", ".join(f"{m} {n}" for m, n in sorted(w["sets"].items())) or "none logged"))
        print(f"sport sessions: {w['sport']}  cardio: {w['cardio_min']} min  "
              f"days since legs: {'never logged' if legs is None else legs}  hard days in a row: {w['hard_streak']}")
    elif argv[:1] == ["checkin"] and len(argv) >= 4:
        health.require("coach")
        try:
            energy, sleep, sore = (health.number(lo, hi)(v) for (lo, hi), v in zip(((1, 5), (0, 24), (1, 5)), argv[1:4]))
        except ValueError as e:
            sys.exit(f"energy 1-5, sleep hours 0-24, soreness 1-5: {e}")
        append(CHECKIN, ["date", "energy", "sleep_h", "soreness", "note"],
               {"date": dt.date.today().isoformat(), "energy": energy, "sleep_h": sleep, "soreness": sore, "note": " ".join(argv[4:])})
        print("logged")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
