#!/usr/bin/env python3
"""Food, weight, workouts and supplements. Plain CSV in data/. Weights and loads are in your chosen unit (kg or lb).
Each command works only when its module is on (bin/health.py status).

  macros.py add "<food>" <kcal> <protein> <carbs> <fat> [--fiber g] [--sodium mg] [--added_sugar g] [--potassium mg] [--meal lunch] [--qty "1 cup"] [--date YYYY-MM-DD] [--save]
  macros.py food "<name>" [multiplier] [--meal ...]     log a saved food from data/foods.csv
  macros.py weight <n> [--date ...]                     log a weigh-in
  macros.py exercise "<name>" <minutes> [kcal] [--note ...] [--date ...]     a session or cardio
  macros.py lift "<exercise>" <sets> <reps> [load] [--session "Upper A"] [--note ...] [--date ...]   sets actually done
  macros.py supp "<name>" [dose] [--date ...]           log a supplement taken (no dose given = the one on the checklist)
  macros.py supp-plan "<name>" <every N days | off> [dose] [--note "with food"]   put it on the daily checklist, or take it off
  macros.py measure "<name>" <n> [--date ...]           waist or another measurement
  macros.py today [--date YYYY-MM-DD]                   totals vs targets, what is left, checklist
  macros.py week                                        last 7 days
  macros.py weeks [N]                                   last N weeks: food, weight, sessions, sets and volume side by side
  macros.py undo                                        drop the last food you logged (never an imported row)
  macros.py import <food|weight|exercise|workouts> <file.csv>   history from another app (columns: docs/DATA.md); safe to repeat
  macros.py import-plan <plan.xlsx|plan.csv>...         copy a training plan's exercises into data/plan.csv
"""
import argparse, csv, datetime as dt, io, json, re, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import health

DATA = health.DATA
LOG, FOODS, WEIGHT, EXERCISE = DATA / "log.csv", DATA / "foods.csv", DATA / "weight.csv", DATA / "exercise.csv"
WORKOUTS, PLAN = DATA / "workouts.csv", DATA / "plan.csv"  # workouts = what was done; plan = templates
SUPPS, MEASURE = DATA / "supplements.csv", DATA / "measurements.csv"
SUPP_PLAN = DATA / "supp-plan.json"  # {"Creatine": {"every": 1, "dose": "", "note": "", "since": "2024-01-01"}}
LOG_COLS = ["date", "time", "meal", "food", "qty", "kcal", "protein", "carbs", "fat", "fiber", "sodium", "added_sugar", "potassium", "source"]
FOOD_COLS = ["name", "qty", "kcal", "protein", "carbs", "fat", "fiber", "sodium", "added_sugar", "potassium"]
WEIGHT_COLS = ["date", "weight", "source"]
EX_COLS = ["date", "name", "minutes", "kcal", "note", "source"]
WORKOUT_COLS = ["date", "session", "exercise", "sets", "reps", "load", "note", "source"]
PLAN_COLS = ["plan", "sheet", "session", "block", "exercise", "sets", "reps", "rpe", "cue", "notes"]
SUPP_COLS = ["date", "time", "name", "dose", "source"]
MEASURE_COLS = ["date", "name", "value"]
MACROS = ["kcal", "protein", "carbs", "fat", "fiber"]  # main counters; blank counts as 0
EXTRA = {"sodium": "mg", "added_sugar": "g", "potassium": "mg"}  # added sugar only: fruit and milk count 0
NUTR = MACROS + list(EXTRA)
FISH = r"salmon|tuna|sardine|mackerel|fish|cod|tilapia|shrimp|trout|anchov"
PRODUCE = r"veg|broccoli|spinach|carrot|pepper|lettuce|salad|tomato|banana|apple|berr|orange|grape|mango|dates"
MODULE = {"add": "food", "food": "food", "undo": "food", "weight": "weight", "exercise": "training", "lift": "training",
          "import-plan": "training", "supp": "supplements", "supp-plan": "supplements", "measure": "progress"}
IMPORTS = {"food": ("food", LOG, LOG_COLS, ("date", "food", "kcal")), "weight": ("weight", WEIGHT, WEIGHT_COLS, ("date", "weight")),
           "exercise": ("training", EXERCISE, EX_COLS, ("date", "name", "minutes")),
           "workouts": ("training", WORKOUTS, WORKOUT_COLS, ("date", "exercise", "sets", "reps"))}


def supps_due(day):
    """[(name, taken)] due on day: `every` days after the last dose, so a missed dose rolls forward."""
    plan = json.loads(SUPP_PLAN.read_text()) if SUPP_PLAN.exists() else {}
    d, out = dt.date.fromisoformat(day), []
    for name, p in plan.items():
        dates = {dt.date.fromisoformat(r["date"]) for r in rows(SUPPS) if name.lower() in r["name"].lower()}
        last = max((x for x in dates if x < d), default=None)
        if d in dates or last is None or (d - last).days >= p["every"]:
            out.append((name, d in dates))
    return out


def rows(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:  # -sig: Excel puts a mark before the first column name
        return list(csv.DictReader(f))


def append(path, cols, row):
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        if new:
            w.writeheader()
        w.writerow(row)


def by_date(data):
    return sorted(data, key=lambda r: (r.get("date", ""), r.get("time") or ""))


def rewrite(path, cols, data, sort=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")  # a crash mid-write must not eat the history
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(by_date(data) if sort else data)
    tmp.replace(path)


def save_food(food):
    """Add one line to foods.csv; returns why not when the file cannot take it.
    People edit it by hand, so nothing already there is ever changed: a food saved again gets a new line, and the newest counts."""
    try:
        text = FOODS.read_bytes().decode("utf-8-sig") if FOODS.exists() else ""  # -sig: Excel puts a mark before the first column name
        head = next(csv.reader(io.StringIO(text, newline="")), FOOD_COLS)
        list(csv.reader(io.StringIO(text, newline=""), strict=True))  # a quote never closed would swallow the new line
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        return f"cannot read it ({e})"
    head = [h.strip().lower() for h in head]
    missing = [c for c, v in food.items() if c not in head and v not in (None, "")]
    if missing:
        return f"its first line has no column {', '.join(missing)}"
    end = "\r\n" if "\r\n" in text else "\r" if "\r" in text and "\n" not in text else "\n"
    out = io.StringIO(newline="")
    csv.writer(out).writerows(([] if text else [head]) + [[food.get(h, "") for h in head]])
    glue = end if text and not text.endswith(("\n", "\r")) else ""
    try:
        with FOODS.open("ab") as f:
            f.write((glue + out.getvalue().replace("\r\n", end)).encode())
    except OSError as e:  # write-protected, disk full
        return f"cannot write it ({e})"


def saved_foods():
    """Saved foods by lower-case name; the newest line of each counts. A line that does not fit the header is skipped, never guessed at."""
    number = re.compile(r"\d+\.?\d*|\.\d+|\d{1,3}(,\d{3})+(\.\d+)?")  # a comma only between thousands: "150,12,1" is a swallowed line
    def fits(r):
        cells = {c: (r.get(c) or "").strip(" \t") for c in NUTR}  # not line breaks: they mean a quote was never closed
        return bool(cells["kcal"]) and all(number.fullmatch(v) for v in cells.values() if v)
    out, bad = {}, []
    for r in rows(FOODS):
        extra = r.pop(None, None) is not None  # more cells than the header, as in 1,200 without quotes
        r = {(k or "").strip().lower(): v for k, v in r.items()}
        name = (r.get("name") or "").strip()
        if name and (extra or not fits(r)):
            bad.append(name)
        elif name:
            out.pop(name.lower(), None)
            out[name.lower()] = r
    if bad:
        print(f"{FOODS.name}: skipped damaged line(s) for {', '.join(bad)} (a stray quote or comma, or no calories?)", file=sys.stderr)
    return out


def num(x):
    try:
        return float(str(x).replace(",", "") or 0)
    except ValueError:
        return 0.0


def reps_done(r):
    """All reps in a row: '8' is per set, '8,8,7' lists the sets, '8-10' counts the low end."""
    n = [int(x) for x in re.findall(r"\d+", re.sub(r"-\s*\d+", "", r["reps"]))]
    return sum(n) if len(n) > 1 else num(r["sets"]) * n[0] if n else 0


def guess_meal(now):
    h = now.hour
    return "breakfast" if h < 11 else "lunch" if h < 15 else "dinner" if h >= 17 else "snack"


def totals(day):
    t = dict.fromkeys(NUTR, 0.0)
    for r in rows(LOG):
        if r["date"] == day:
            for m in NUTR:
                t[m] += num(r.get(m))
    return t


def latest_weight(on_or_before):
    return max((r for r in rows(WEIGHT) if r["date"] <= on_or_before), key=lambda r: r["date"], default=None)


def targets(day):
    tgt = json.loads(health.TARGETS.read_text()) if health.TARGETS.exists() else {}
    tgt.update(tgt.pop("by_weekday", {}).get(f"{dt.date.fromisoformat(day):%a}", {}))  # optional: {"by_weekday": {"Mon": {"carbs": 250}}}
    return tgt


def pretty(day):
    d = dt.date.fromisoformat(day)
    return f"{d:%a %b} {d.day}, {d.year}"


def report(day):
    """Only sections whose module is on."""
    print(pretty(day))  # weekday from the calendar; replies copy this line
    if health.is_on("food"):
        report_food(day)
    if health.is_on("training"):
        for r in rows(EXERCISE):
            if r["date"] == day:
                print(f"  exercise {r['name']} {r['minutes']} min {r['note']}".rstrip())
        for r in rows(WORKOUTS):
            if r["date"] == day:
                print(f"  lift     {r['exercise']} {r['sets']}x{r['reps']}" + (f" @ {r['load']} {health.unit()}" if r["load"] else ""))
    if health.is_on("supplements"):
        due = supps_due(day)
        extra = [r["name"] for r in rows(SUPPS) if r["date"] == day and not any(n.lower() in r["name"].lower() for n, _ in due)]
        if due or extra:
            print("  supps    " + " · ".join([("☑ " if ok else "☐ ") + n for n, ok in due] + ["☑ " + n for n in extra]))
    if health.is_on("weight") and (w := latest_weight(day)):
        print(f"  weight   {w['weight']} {health.unit()} ({'today' if w['date'] == day else 'last ' + w['date']})")


def report_food(day):
    tgt, t = targets(day), totals(day)
    for r in rows(LOG):
        if r["date"] == day:
            print(f"  {r['meal']:<9} {r['food'][:34]:<34} {num(r['kcal']):>5.0f} kcal  P{num(r['protein']):>4.0f} C{num(r['carbs']):>4.0f} F{num(r['fat']):>4.0f} Fb{num(r.get('fiber')):>3.0f}")
    print("  " + "-" * 66)
    for m in MACROS:
        line = f"  {m:<8} {t[m]:>6.0f} {'kcal' if m == 'kcal' else 'g'}"
        if tgt.get(m):
            left, pct = tgt[m] - t[m], t[m] / tgt[m] * 100
            bar = "#" * min(20, round(pct / 5)) + "." * max(0, 20 - round(pct / 5))
            line += f" / {tgt[m]:<5} [{bar}] {pct:>3.0f}%  {'left ' + format(left, '.0f') if left >= 0 else 'OVER ' + format(-left, '.0f')}"
        print(line)
    print("  extras   " + " · ".join(f"{m} {t[m]:,.0f}" + (f" / {tgt[m]:,}" if m in tgt else "") + f" {u}" for m, u in EXTRA.items()))


NUMERIC = NUTR + ["weight", "minutes", "sets", "load"]


def read_import(path, cols, need):
    """Rows of a CSV that uses our column names. Bad input stops the import before anything is written."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        rd.fieldnames = [(h or "").strip().lower().replace(" ", "_") for h in rd.fieldnames or []]
        missing = [c for c in need if c not in rd.fieldnames]
        if missing:
            sys.exit(f"{path}: missing column(s) {', '.join(missing)}. Expected: {', '.join(cols)}")
        out = [{c: (r.get(c) or "").strip() for c in cols} for r in rd]
    for i, r in enumerate(out, 2):
        try:
            if "date" in need:
                r["date"] = dt.date.fromisoformat(r["date"]).isoformat()
            for c in cols if "date" in need else ():  # a plan may say "3-4" sets; a log may not
                if c in NUMERIC and (r[c] or c in need):  # optional ones may be blank
                    r[c] = f"{amount(r[c].replace(',', '')):.10g}"
        except ValueError:
            sys.exit(f"{path} line {i}: bad date (use YYYY-MM-DD) or number. Nothing imported")
    return out


def same(row, cols):
    """What makes two rows equal: 100.0 is 100, and a row without a source counts as an import."""
    out = {c: (row.get(c) or "").strip() for c in cols}
    for c in cols:
        if c in NUMERIC and out[c]:
            try:
                out[c] = f"{float(out[c].replace(',', '')):.10g}"
            except ValueError:
                pass  # hand-edited text stays text
    out["source"] = out["source"] or "import"
    return tuple(out[c] for c in cols)


def import_csv(kind, path):
    module, dest, cols, need = IMPORTS[kind]
    health.require(module)
    new = [{**r, "source": r["source"] or "import"} for r in read_import(path, cols, need)]
    old = rows(dest)
    if kind == "weight":  # one weigh-in a day; what is already logged wins
        have = {r["date"] for r in old}
        add = [r for r in {r["date"]: r for r in new}.values() if r["date"] not in have]
    else:  # identical rows inside one file are real (two eggs, set 1 and set 2); a repeated import adds none
        left, add = {}, []
        for r in old:
            k = same(r, cols)
            left[k] = left.get(k, 0) + 1
        for r in new:
            k = same(r, cols)
            if left.get(k):
                left[k] -= 1
            else:
                add.append(r)
    if kind == "food":  # imported rows first, then what you logged, in the order you logged it: `undo` takes the last of those
        mine = [r for r in old if r.get("source") == "log"]
        rewrite(dest, cols, by_date([r for r in old if r.get("source") != "log"] + add) + mine, sort=False)
    else:
        rewrite(dest, cols, old + add)
    print(f"{kind}: {len(add)} added, {len(new) - len(add)} already there")


X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def read_xlsx(path):
    """{sheet name: [row as list of cell strings]} with the stdlib only (no openpyxl). Cached values; formulas not evaluated."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        shared = ["".join(t.text or "" for t in si.iter(X + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(X + "si")] \
            if "xl/sharedStrings.xml" in names else []
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        out = {}
        for sh in ET.fromstring(z.read("xl/workbook.xml")).iter(X + "sheet"):
            target = rels[sh.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")]
            grid = []
            for row in ET.fromstring(z.read("xl/" + target.lstrip("/").removeprefix("xl/"))).iter(X + "row"):
                cells = {}
                for c in row.iter(X + "c"):
                    col = 0
                    for ch in re.match(r"[A-Z]+", c.get("r")).group():
                        col = col * 26 + ord(ch) - 64
                    v = c.find(X + "v")
                    if c.get("t") == "inlineStr":
                        cells[col - 1] = "".join(t.text or "" for t in c.iter(X + "t"))
                    elif v is not None:
                        cells[col - 1] = shared[int(v.text)] if c.get("t") == "s" else (v.text or "")
                grid.append([cells.get(i, "") for i in range(max(cells, default=-1) + 1)])
            out[sh.get("name")] = grid
        return out


def cell(v):
    """'6.0' -> '6'; a 5-digit serial is a rep range Sheets turned into a date ('4-5' -> 45752) -> '4-5'."""
    if re.fullmatch(r"\d{5}\.0", v):
        d = dt.date(1899, 12, 30) + dt.timedelta(days=int(float(v)))
        return f"{d.month}-{d.day}"
    return re.sub(r"^(\d+)\.0$", r"\1", v)


def import_plan(path):
    """Plan/template sheets (a header row with an 'Exercise' cell) -> data/plan.csv. Replaces earlier rows from the same file.
    Exercise in column A: session titles and indented block labels are rows of their own.
    Exercise further right: Week/Workout/Day columns to its left name block and session, carried down."""
    plan, new, skipped = Path(path).stem, [], []
    if Path(path).suffix.lower() == ".csv":  # already in our columns (examples/)
        return save_plan(plan, read_import(path, PLAN_COLS[1:], ("exercise", "sets", "reps")), skipped)
    fields = (("sets", "Sets"), ("sets", "Working Sets"), ("reps", "Reps"), ("reps", "Duration"), ("rpe", "RPE"),
              ("cue", "Cue"), ("block", "Block"), ("notes", "Notes"), ("notes", "Why"))
    for sheet, grid in read_xlsx(path).items():
        head, ex, session, block = None, 0, "", ""
        for row in grid:
            if head is None or (len(row) > ex and row[ex].strip() == "Exercise"):  # first or repeated header
                if "Exercise" in (c.strip() for c in row):
                    head, ex = row, [c.strip() for c in row].index("Exercise")
                    block = head[0].strip() if ex and head[0].strip().startswith("Week") else ""
                continue
            a = row[0] if row else ""
            if ex == 0:
                if not a.strip() or a.strip().startswith("✓"):
                    continue
                if a.startswith(" "):  # indented section label, e.g. "  STRENGTH" or "  WARM-UP — why"
                    block = a.split(" — ")[0].strip()
                    continue
                if len(row) == 1 and (" — " in a or not a[0].isalnum()):  # session title, e.g. "★ DAY 1 — ... | 45 min"
                    session = re.sub(r"^\W+", "", a.split("|")[0]).strip()
                    continue
            else:
                for h, v in zip(head[:ex], row[:ex]):
                    if v.strip() and h.strip() in ("Workout", "Day"):
                        session = v.strip()
                    elif v.strip() and h.strip().startswith("Week"):
                        block = v.strip() if v.strip().startswith("Week") else block
                if len(row) <= ex or not row[ex].strip():
                    continue
            r = {"plan": plan, "sheet": sheet, "session": session, "block": block, "exercise": row[ex].strip()}
            extra = []
            for h, v in zip(head[ex + 1:], row[ex + 1:]):
                if not v.strip():
                    continue
                k = next((k for k, w in fields if h.startswith(w) or w in h), None)
                if k:
                    r[k] = cell(v.strip())
                else:
                    extra.append(f"{h}: {cell(v.strip())}")
            r["notes"] = "; ".join(filter(None, [r.get("notes", "")] + extra))
            new.append(r)
        if head is None:
            skipped.append(sheet)
    save_plan(plan, new, skipped)


def save_plan(plan, new, skipped):
    new = [{**r, "plan": plan} for r in new]
    rewrite(PLAN, PLAN_COLS, [r for r in rows(PLAN) if r["plan"] != plan] + new)
    print(f"plan {plan}: {len(new)} exercises" + (f"; skipped (no Exercise header): {', '.join(skipped)}" if skipped else ""))


def rows_if(module, path):
    return rows(path) if health.is_on(module) else []  # a part that is off isn't even read


def weekly(end_day, n):
    """Per Monday-start week, oldest first: food averaged over logged days, last weight, sessions, sets, volume (reps x load)."""
    end = dt.date.fromisoformat(end_day)
    start = end - dt.timedelta(days=end.weekday() + 7 * (n - 1))
    wk = lambda d: (dt.date.fromisoformat(d) - dt.timedelta(days=dt.date.fromisoformat(d).weekday())).isoformat()
    out = {}
    for k in range(n):
        w = (start + dt.timedelta(weeks=k)).isoformat()
        out[w] = {"week": w, "food_days": 0, "kcal": 0.0, "protein": 0.0, "weight": "", "sessions": 0, "minutes": 0.0, "sets": 0, "volume": 0.0}
    days = {}
    for r in rows_if("food", LOG):
        days.setdefault(r["date"], []).append(r)
    for d, rs in days.items():
        if wk(d) in out and d <= end_day:
            o = out[wk(d)]
            o["food_days"] += 1; o["kcal"] += sum(num(r["kcal"]) for r in rs); o["protein"] += sum(num(r["protein"]) for r in rs)
    for r in rows_if("weight", WEIGHT):
        if wk(r["date"]) in out and r["date"] <= end_day:
            out[wk(r["date"])]["weight"] = r["weight"]
    for r in rows_if("training", EXERCISE):
        if wk(r["date"]) in out and r["date"] <= end_day:
            out[wk(r["date"])]["sessions"] += 1; out[wk(r["date"])]["minutes"] += num(r["minutes"])
    for r in rows_if("training", WORKOUTS):
        if wk(r["date"]) in out and r["date"] <= end_day:
            o = out[wk(r["date"])]
            o["sets"] += int(num(r["sets"])); o["volume"] += reps_done(r) * num(r["load"])
    for o in out.values():
        if o["food_days"]:
            o["kcal"] /= o["food_days"]; o["protein"] /= o["food_days"]
    return list(out.values())


def iso(v):
    return dt.date.fromisoformat(v).isoformat()


def amount(v):
    n = float(v)
    if not 0 <= n < 100000:  # also rejects nan
        raise ValueError
    return n


def above_zero(v):
    n = amount(v)
    if not n:
        raise ValueError
    return n


def known(name, names):
    """The spelling already in use, so 'creatine' and 'Creatine' stay one thing."""
    return next((n for n in names if n.lower() == name.lower()), name)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    cmd = {n: sub.add_parser(n) for n in ("add", "food", "weight", "exercise", "lift", "supp", "supp-plan", "measure", "today",
                                          "week", "weeks", "undo", "import", "import-plan")}
    for n in ("add", "food", "weight", "exercise", "lift", "supp", "measure", "today"):
        cmd[n].add_argument("--date", type=iso)
    a = cmd["add"]; a.add_argument("food")
    for m in MACROS[:4]:
        a.add_argument(m, type=amount)
    for m in ["fiber", *EXTRA]:
        a.add_argument("--" + m, type=amount)
    a.add_argument("--save", action="store_true", help="also save to foods.csv")
    f = cmd["food"]; f.add_argument("name"); f.add_argument("mult", nargs="?", type=amount, default=1.0)
    for s in (a, f):
        s.add_argument("--meal"); s.add_argument("--qty", default="")
    cmd["weight"].add_argument("n", type=above_zero)
    e = cmd["exercise"]; e.add_argument("name"); e.add_argument("minutes", type=amount)
    e.add_argument("kcal", nargs="?", type=amount, default=0); e.add_argument("--note", default="")
    li = cmd["lift"]; li.add_argument("exercise"); li.add_argument("sets", type=lambda v: int(above_zero(v))); li.add_argument("reps")
    li.add_argument("load", nargs="?", type=amount); li.add_argument("--session", default=""); li.add_argument("--note", default="")
    s = cmd["supp"]; s.add_argument("name"); s.add_argument("dose", nargs="?", default="")
    s = cmd["supp-plan"]; s.add_argument("name"); s.add_argument("every"); s.add_argument("dose", nargs="?", default=""); s.add_argument("--note", default="")
    s = cmd["measure"]; s.add_argument("name"); s.add_argument("n", type=amount)
    cmd["weeks"].add_argument("n", nargs="?", type=int, default=8)
    s = cmd["import"]; s.add_argument("kind", choices=IMPORTS); s.add_argument("file")
    cmd["import-plan"].add_argument("files", nargs="+")
    args = p.parse_args(argv)
    now = dt.datetime.now()
    day = getattr(args, "date", None) or now.date().isoformat()
    health.load()
    if args.cmd in MODULE:
        health.require(MODULE[args.cmd])

    if args.cmd in ("add", "food"):
        if args.cmd == "food":
            saved = saved_foods()
            src = saved.get(args.name.strip().lower())
            if not src:
                sys.exit(f"no saved food '{args.name}'. Saved: {', '.join(r['name'] for r in saved.values()) or 'none'}")
            vals = {m: round(num(src.get(m)) * args.mult, 1) for m in NUTR}
            name, qty = src["name"], args.qty or f"{args.mult:g} x {src.get('qty') or ''}"
        else:
            vals = {m: getattr(args, m) for m in NUTR}
            name, qty = args.food, args.qty
        append(LOG, LOG_COLS, {"date": day, "time": now.strftime("%H:%M"), "meal": args.meal or guess_meal(now),
                               "food": name, "qty": qty, **vals, "source": "log"})
        problem = None
        if args.cmd == "add" and args.save:  # after the log line: a problem here must not lose the meal
            problem = save_food({"name": name, "qty": qty, **vals})
        report(day)
        if problem:
            print(f"meal logged, but NOT saved to {FOODS.name}: {problem}. The file is unchanged; fix it before the next --save (do not log this meal again)")
    elif args.cmd == "weight":
        rewrite(WEIGHT, WEIGHT_COLS, [r for r in rows(WEIGHT) if r["date"] != day] + [{"date": day, "weight": f"{args.n:g}", "source": "log"}])
        prev = latest_weight((dt.date.fromisoformat(day) - dt.timedelta(days=7)).isoformat())
        print(f"{day} weight {args.n:g} {health.unit()}" + (f" ({args.n - num(prev['weight']):+.1f} vs {prev['date']})" if prev else ""))
    elif args.cmd == "exercise":
        append(EXERCISE, EX_COLS, {"date": day, "name": args.name, "minutes": args.minutes, "kcal": args.kcal, "note": args.note, "source": "log"})
        print(f"{day} exercise {args.name} {args.minutes:g} min {args.note}".rstrip())
    elif args.cmd == "lift":
        append(WORKOUTS, WORKOUT_COLS, {"date": day, "session": args.session, "exercise": args.exercise, "sets": args.sets,
                                        "reps": args.reps, "load": "" if args.load is None else f"{args.load:g}", "note": args.note, "source": "log"})
        print(f"{day} lift {args.exercise} {args.sets}x{args.reps}" + (f" @ {args.load:g} {health.unit()}" if args.load is not None else ""))
    elif args.cmd == "supp":
        plan = json.loads(SUPP_PLAN.read_text()) if SUPP_PLAN.exists() else {}
        name = known(args.name, plan)
        dose = args.dose or plan.get(name, {}).get("dose", "")
        append(SUPPS, SUPP_COLS, {"date": day, "time": now.strftime("%H:%M"), "name": name, "dose": dose, "source": "log"})
        print(f"{day} supp {name} {dose}".rstrip())
    elif args.cmd == "supp-plan":
        plan = json.loads(SUPP_PLAN.read_text()) if SUPP_PLAN.exists() else {}
        name = known(args.name, plan)
        if args.every == "off":
            if plan.pop(name, None) is None:
                sys.exit(f"{args.name} is not on the checklist: {', '.join(plan) or 'it is empty'}")
        elif args.every.isdigit() and int(args.every) > 0:
            old = plan.get(name, {})
            plan[name] = {"every": int(args.every), "dose": args.dose or old.get("dose", ""), "note": args.note or old.get("note", ""),
                          "since": old.get("since", now.date().isoformat())}
        else:
            sys.exit("use a number of days (1 = daily, 2 = every other day) or off")
        health.write_json(SUPP_PLAN, plan)
        print("checklist: " + (", ".join(f"{n} {p['dose']}".rstrip() + f" every {p['every']} d" + (f" ({p['note']})" if p["note"] else "") for n, p in plan.items()) or "empty"))
    elif args.cmd == "measure":
        append(MEASURE, MEASURE_COLS, {"date": day, "name": args.name.lower(), "value": f"{args.n:g}"})
        prev = max((r for r in rows(MEASURE) if r["name"] == args.name.lower() and r["date"] < day), key=lambda r: r["date"], default=None)
        print(f"{day} {args.name} {args.n:g}" + (f" ({args.n - num(prev['value']):+.1f} vs {prev['date']})" if prev else ""))
    elif args.cmd == "today":
        report(day)
    elif args.cmd == "week":
        food, since = health.is_on("food"), (now.date() - dt.timedelta(days=6)).isoformat()
        weights = {r["date"]: r["weight"] for r in rows(WEIGHT)} if health.is_on("weight") else {}
        for k in range(6, -1, -1):
            d = (now.date() - dt.timedelta(days=k)).isoformat()
            t = totals(d) if food else {}
            print(f"{d}  " + (f"{t['kcal']:>5.0f} kcal  P{t['protein']:>4.0f} C{t['carbs']:>4.0f} F{t['fat']:>4.0f} Fb{t['fiber']:>3.0f}  " if food else "") + weights.get(d, ""))
        if food:
            names = [r["food"] for r in rows(LOG) if r["date"] >= since]
            count = lambda pat: sum(bool(re.search(pat, f, re.I)) for f in names)
            print(f"7 days: fish {count(FISH)} servings · fruit/veg {count(PRODUCE)} servings (rough, by name)")
    elif args.cmd == "undo":
        data = rows(LOG)
        i = max((i for i, r in enumerate(data) if r.get("source") == "log"), default=None)
        if i is None:
            sys.exit("nothing to undo: no food logged here (imported rows are left alone)")
        last = data.pop(i)
        rewrite(LOG, LOG_COLS, data, sort=False)
        print("removed:", last["date"], last["food"], last["kcal"], "kcal")
    elif args.cmd == "import":
        import_csv(args.kind, args.file)
    elif args.cmd == "import-plan":
        for x in args.files:
            import_plan(x)
    elif args.cmd == "weeks":
        on = {m: health.is_on(m) for m in ("food", "weight", "training")}
        show = [("food", "food_days", "days"), ("food", "kcal", "kcal/day"), ("food", "protein", "P/day"), ("weight", "weight", "weight"),
                ("training", "sessions", "sessions"), ("training", "minutes", "min"), ("training", "sets", "sets"), ("training", "volume", "volume")]
        show = [(k, h) for m, k, h in show if on[m]]
        print("week of     " + "".join(f"{h:>10}" for _, h in show))
        for o in weekly(day, args.n):
            print(f"{o['week']}  " + "".join(f"{o[k] if isinstance(o[k], str) else format(o[k], '.0f'):>10}" for k, _ in show))


if __name__ == "__main__":
    main()
