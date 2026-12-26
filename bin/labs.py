#!/usr/bin/env python3
"""Blood work and recurring treatments. Everything stays in data/. Not medical advice.

  labs.py import                       read LabCorp PDFs in data/labs/ (named labcorp-YYYY-MM-DD*.pdf, collection date; needs pdftotext)
  labs.py add <date> "<test>" <value> [--unit u] [--ref 70-99] [--flag High] [--panel p]   any other lab, one result at a time
  labs.py latest                       each test's latest value, flag, and how often it was measured
  labs.py trend <test>                 one test over time (part of the name is enough)
  labs.py flags [N]                    out-of-range results in the last N draws (default 3)
  labs.py goal "<test>" "<" 100        a goal agreed with your clinician (or: goal "<test>" off)
  labs.py goals                        latest value vs each goal; older than a year does not count as met
  labs.py due                          days since the last draw
  labs.py dose "<treatment>" [date]    log a dose of a recurring treatment (module: treatment)
  labs.py doses                        last dose of each treatment, and days since
  labs.py cycle "<treatment>" <test>...   each draw's days since the last dose, next to the tests you name
"""
import argparse, csv, datetime as dt, json, re, shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import health
from macros import append, iso, known, rewrite, rows

DATA = health.DATA
PDFS, OUT, MANUAL = DATA / "labs", DATA / "labs.csv", DATA / "labs-manual.csv"  # OUT is rebuilt from PDFs; MANUAL is yours
GOALS, DOSES = DATA / "lab-goals.json", DATA / "treatment.csv"
COLS = ["date", "panel", "test", "value", "unit", "ref", "flag", "file"]
ALIAS = {  # same test, different LabCorp names over the years; add your own
    "Vitamin D, 25-Hydroxy, Serum": "Vitamin D, 25-Hydroxy",
    "TSH-ICMA": "TSH",
    "Ferritin, Serum": "Ferritin",
}
PDFTOTEXT = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"  # scheduled jobs don't see Homebrew's PATH

FLAG = re.compile(r"^(High|Low|Abnormal|Critical|Alert|H|L|A)$")
VALUE = re.compile(r"^([<>]=?\s*)?-?\d[\d.,]*$|^(Negative|Positive|Not Detected|Detected|Reactive|Non Reactive|Nonreactive|Normal|Abnormal)$", re.I)
RANGE = re.compile(r"^([<>]=?\s*)?-?[\d.]+(\s*-\s*[\d.]+)?$|^Not Estab\.$|^(Negative|Non Reactive|Nonreactive|Not Detected)$", re.I)
DATE = re.compile(r"^\d\d/\d\d/\d{4}$")
LABCODE = re.compile(r"^([A-Z],\s*)?0\d$")
HEADER = re.compile(r"^\s+(Test\s+Current Result|TESTS\s+RESULT|TEST\s+RESULT)")
STOP = re.compile(r"^\s*(Icon Legend|Disclaimer|Previous Result|Comments:|Performing Labs|Patient Details|General Comments|Date Created|©)")
INLINE = re.compile(r"^\s+(.+?) \(0\d\) (\S+)\s{2,}(\S+)\s*(.*)$")  # format with the unit before the value: "Test Name (01) mg/L   12"


def fields(line):
    """(start column, text) for each run separated by 2+ spaces."""
    return [(m.start(), m.group()) for m in re.finditer(r"\S+(?: \S+)*", line)]


def clean_name(s):
    return re.sub(r"\s+(?:[A-Z],\s*)?0\d$", "", s).strip()


def parse_result(rest):
    """rest = fields after the test name -> (value, flag, unit, ref) or None."""
    rest = [t for _, t in rest]
    while rest and LABCODE.match(rest[0]):
        rest.pop(0)
    if rest and LABCODE.match(rest[-1]):  # old format: trailing lab column
        rest.pop()
    if not rest or not VALUE.match(rest[0]):
        return None
    value, rest = rest[0], rest[1:]
    flag = rest.pop(0) if rest and FLAG.match(rest[0]) else ""
    for i, t in enumerate(rest):  # drop "previous value, previous date"
        if DATE.match(t):
            rest = rest[:max(i - 1, 0)] + rest[i + 1:]
            break
    ref = rest.pop() if rest and RANGE.match(rest[-1]) else ""
    unit = rest[-1] if rest else ""
    return value, flag, unit, re.sub(r"\s*-\s*", "-", ref)


def parse(text):
    out, panel, pending, active = [], "", None, False
    for line in text.splitlines():
        if not line.strip():
            continue
        if HEADER.match(line):
            active, pending = True, None
            continue
        if STOP.match(line):  # page footer or notes: stay active, results continue on the next page
            pending = None
            continue
        m = INLINE.match(line)
        if m and VALUE.match(m.group(3)):
            out.append([panel, m.group(1).strip(), m.group(3), "", m.group(2), m.group(4).strip()])
            continue
        fs = fields(line)
        start = fs[0][0]
        if not active and not (start == 0 and ":" not in line and len(line.strip()) < 60):
            continue  # before the first results header only a panel heading matters
        if start == 0:  # panel heading, or a one-test panel with its result on the line ("Sample Test   12 ...")
            r = parse_result(fs[1:])
            if r:
                out.append([panel, clean_name(fs[0][1]), *r])
            elif ":" not in line and len(line.strip()) < 60:  # skip page headers ("DOB: ...") and prose
                panel = re.sub(r" \(Cont\.\)$", "", line.strip())
            pending = None
            continue
        if start <= 8:  # test name, maybe with its result on the same line
            name = clean_name(fs[0][1])
            r = parse_result(fs[1:])
            if r:  # a name wrapped over two lines: "Made Up Long" / "Name 01  7"
                out.append([panel, f"{pending} {name}" if pending else name, *r])
                pending = None
            elif len(fs) <= 2 and len(name) < 45:
                pending = (pending + " " + name) if pending else name
            else:
                pending = None
        elif pending:  # wrapped line: result under the name above
            r = parse_result(fs)
            if r:
                out.append([panel, pending, *r])
                pending = None
        # deeper-indented lines (reference text, comments) are ignored
    return out


def import_all():
    """Rebuild labs.csv from the PDFs. Returns the names of PDFs that gave no results."""
    pdfs, out, old, unread = sorted(PDFS.glob("labcorp-*.pdf")), [], rows(OUT), []
    if not pdfs:
        sys.exit(f"no labcorp-YYYY-MM-DD*.pdf in {PDFS}. Other labs: labs.py add")
    if not Path(PDFTOTEXT).exists():
        sys.exit("pdftotext is missing: brew install poppler / apt install poppler-utils, or use labs.py add")
    for pdf in pdfs:
        try:
            date = iso(pdf.name[8:18])
        except ValueError:
            sys.exit(f"{pdf.name}: name it labcorp-YYYY-MM-DD.pdf with the collection date. Nothing changed")
        text = subprocess.run([PDFTOTEXT, "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
        got = [g for g in parse(text) if re.match(r"[A-Za-z]", g[1]) and ":" not in g[1]]  # drop chart labels
        for panel, test, value, flag, unit, ref in got:
            out.append(dict(date=date, panel=panel, test=ALIAS.get(test, test), value=value, unit=unit, ref=ref, flag=flag, file=pdf.name))
        if not got:  # never let a parser problem erase results that were read before
            unread.append(pdf.name)
            kept = [r for r in old if r["file"] == pdf.name]
            out += kept
            print(f"{pdf.name}: layout not recognised; " + (f"kept the {len(kept)} results read earlier" if kept else "add them with labs.py add"))
            continue
        print(f"{pdf.name}: {len(got)} results")
    rewrite(OUT, COLS, out)
    print("compare a few values with the PDF before relying on them")
    return unread


def load():
    return sorted(rows(OUT) + rows(MANUAL), key=lambda r: r["date"])


def to_float(v):
    try:
        return float(v.lstrip("<>= ").replace(",", ""))
    except ValueError:
        return None  # "Negative", "Not Detected"


def flag_for(value, ref):
    """High, Low, Abnormal or '' (inside the range); None when it can't be told, so nobody reads silence as fine.
    Reads ranges like 70-99, <5, >=60, "> OR = 60" and Negative."""
    ref = re.sub(r"\s*OR\s*", "", ref.upper()).replace(" ", "").replace(",", "").replace("\u2264", "<=").replace("\u2265", ">=")
    value = value.strip()
    if ref and not re.search(r"\d", ref):
        return None if re.search(r"\d", value) else "" if value.upper().replace(" ", "") == ref else "Abnormal"
    v, n = to_float(value), r"(-?\d+(?:\.\d+)?)"
    if m := re.fullmatch(n + "-" + n, ref):
        lo, hi, edge = float(m[1]), float(m[2]), True
    elif m := re.fullmatch(r"([<>])(=?)" + n, ref):
        lo, hi, edge = (None, float(m[3]), bool(m[2])) if m[1] == "<" else (float(m[3]), None, bool(m[2]))
    else:
        return None
    if v is None:
        return None
    high = hi is not None and (v > hi or (v == hi and not edge))
    low = lo is not None and (v < lo or (v == lo and not edge))
    if value[0] == "<":  # below what the lab can measure: only certain at the ends
        return "Low" if lo is not None and v <= lo and lo > 0 else "" if (lo or 0) <= 0 and hi is not None and v <= hi else None
    if value[0] == ">":
        return "High" if hi is not None and v >= hi else "" if hi is None and not low else None
    return "High" if high else "Low" if low else ""


def show(r, end=""):
    print(f"{r['date']}  {r['test'][:34]:34} {r['value']:>8} {r['unit']:10} {r['ref']:14} {r['flag']:5} {end}".rstrip())


def latest():
    by = {}
    for r in load():
        by.setdefault(r["test"], []).append(r)
    for test in sorted(by, key=lambda t: (by[t][-1]["panel"], t)):
        show(by[test][-1], f"n={len(by[test])}")


def flags(n):
    data = load()
    dates = sorted({r["date"] for r in data})[-n:]
    for r in data:
        if r["date"] in dates and r["flag"]:
            show(r)


def days_since_draw(today=None):
    data = load()
    return ((today or dt.date.today()) - dt.date.fromisoformat(data[-1]["date"])).days if data else None


OPS = {">=": float.__ge__, ">": float.__gt__, "<=": float.__le__, "<": float.__lt__}


def goal_rows(data, goals, today=None):
    """(test, latest date, value, op, target, met) per goal; value None if never measured; older than a year = not met."""
    today, out = today or dt.date.today(), []
    for test, (op, target) in goals.items():
        r = next((r for r in reversed(data) if r["test"].lower() == test.lower()), None)
        v = to_float(r["value"]) if r else None
        fresh = bool(r) and (today - dt.date.fromisoformat(r["date"])).days <= 365
        out.append((test, r["date"] if r else "", v, op, target, fresh and v is not None and OPS[op](v, float(target))))
    return out


def goals():
    g = json.loads(GOALS.read_text()) if GOALS.exists() else {}
    if not g:
        print('no lab goals: labs.py goal "<test>" "<" 100')
    for test, d, v, op, t, met in goal_rows(load(), g):
        print(f"{'done' if met else 'open':4}  {test[:30]:30} {'-' if v is None else v:>6} (goal {op} {t})  {d}")


def cycle_rows(data, doses, tests):
    """Per draw date: (date, days since the previous dose or None, {test: value}). A draw on a dose day ends the cycle before it."""
    given = sorted(dt.date.fromisoformat(d) for d in doses)
    by = {}
    for r in data:
        for t in tests:
            if t.lower() in r["test"].lower():
                by.setdefault(r["date"], {})[t] = r["value"] + ("*" if r["flag"] else "")
    out = []
    for d in sorted(by):
        day = dt.date.fromisoformat(d)
        prev = [g for g in given if g < day]
        out.append((d, (day - prev[-1]).days if prev else None, by[d]))
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    cmd = {n: sub.add_parser(n) for n in ("import", "add", "latest", "trend", "flags", "goal", "goals", "due", "dose", "doses", "cycle")}
    a = cmd["add"]; a.add_argument("date", type=iso); a.add_argument("test"); a.add_argument("value")
    for o in ("unit", "ref", "flag", "panel"):
        a.add_argument("--" + o, default="")
    cmd["trend"].add_argument("test", nargs="+")
    cmd["flags"].add_argument("n", nargs="?", type=int, default=3)
    g = cmd["goal"]; g.add_argument("test"); g.add_argument("op", choices=[*OPS, "off"]); g.add_argument("n", nargs="?", type=float)
    d = cmd["dose"]; d.add_argument("name"); d.add_argument("date", nargs="?", type=iso, default=dt.date.today().isoformat())
    c = cmd["cycle"]; c.add_argument("name"); c.add_argument("tests", nargs="+")
    args = p.parse_args(argv)
    if args.cmd in ("dose", "doses", "cycle"):
        health.require("treatment")
    if args.cmd not in ("dose", "doses"):
        health.require("labs")

    if args.cmd == "import":
        import_all()
    elif args.cmd == "add":
        ref = re.sub(r"\s*[-\u2013]\s*", "-", args.ref.strip())
        flag = args.flag or flag_for(args.value, ref)
        r = dict(date=args.date, panel=args.panel, test=args.test, value=args.value, unit=args.unit, ref=ref,
                 flag=flag or "", file="manual")
        if r in rows(MANUAL):
            sys.exit("already there; nothing added")
        append(MANUAL, COLS, r)
        show(r)
        if flag is None:
            print("range not given or not readable: compare it by hand, and add --flag High or Low if it is out")
    elif args.cmd == "latest":
        latest()
    elif args.cmd == "trend":
        for r in load():
            if " ".join(args.test).lower() in r["test"].lower():
                show(r)
    elif args.cmd == "flags":
        flags(args.n)
    elif args.cmd == "goal":
        saved = json.loads(GOALS.read_text()) if GOALS.exists() else {}
        test = known(args.test, saved)
        if args.op == "off":
            if saved.pop(test, None) is None:
                sys.exit(f"no goal for {args.test}. Goals: {', '.join(saved) or 'none'}")
        elif args.n is None:
            sys.exit('usage: labs.py goal "<test>" "<" 100')
        else:
            saved[test] = [args.op, args.n]
        health.write_json(GOALS, saved)
        goals()
    elif args.cmd == "goals":
        goals()
    elif args.cmd == "due":
        n, every = days_since_draw(), health.answer("labs_every_days")
        print("no results yet" if n is None else f"last draw {n} days ago" + (f" (you set every {every})" if every else ""))
    elif args.cmd == "dose":
        name = known(args.name, [r["name"] for r in rows(DOSES)])
        append(DOSES, ["date", "name"], {"date": args.date, "name": name})
        print(f"{args.date} {name}")
    elif args.cmd == "doses":
        for name in sorted({r["name"] for r in rows(DOSES)}):
            last = max(r["date"] for r in rows(DOSES) if r["name"] == name)
            print(f"{name}: last {last}, {(dt.date.today() - dt.date.fromisoformat(last)).days} days ago")
    elif args.cmd == "cycle":
        print("draw        days since dose  " + "  ".join(args.tests) + "   (* = out of range)")
        for day, n, vals in cycle_rows(load(), [r["date"] for r in rows(DOSES) if r["name"].lower() == args.name.lower()], args.tests):
            print(f"{day}  {'?' if n is None else n:>15}  " + "  ".join(f"{vals.get(t, '-'):>{len(t)}}" for t in args.tests))


if __name__ == "__main__":
    main()
