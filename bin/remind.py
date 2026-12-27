#!/usr/bin/env python3
"""Optional nudges, three times a day: morning, midday, evening. Only for modules that are on.

  remind.py run [--dry]                send what is due now (--dry prints it)
  remind.py channel desktop            notifications on this computer (default)
  remind.py channel ntfy [url]         phone push through ntfy (no url: makes a private random topic); read docs/PRIVACY.md first
  remind.py detail <on|off>            off (default): a phone push says only that a check-in is waiting, no health details
  remind.py add "<title>" "<text>" <morning|midday|evening> [Mon,Wed,Fri] [every-weeks N]
  remind.py list | remove <number>
  remind.py install [9 14 20] | uninstall     schedule it (macOS launchd; prints a cron line elsewhere)
"""
import datetime as dt, json, os, platform, plistlib, secrets, shlex, subprocess, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import health
import labs
import macros as m

CONF = health.DATA / "reminders.json"
LABEL = "health-os.remind"
PLIST = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
SLOTS, DAYS = ("morning", "midday", "evening"), ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def conf():
    return {"channel": "desktop", "url": "", "detail": False, "custom": [], **(json.loads(CONF.read_text()) if CONF.exists() else {})}


def slot(now):
    return "morning" if now.hour < 12 else "midday" if now.hour < 17 else "evening"


def new_labs(now):
    """Read LabCorp PDFs added since the last import and say how the lab goals stand."""
    pdfs = list(labs.PDFS.glob("labcorp-*.pdf"))
    if not pdfs or (labs.OUT.exists() and max(p.stat().st_mtime for p in pdfs) <= labs.OUT.stat().st_mtime):
        return []
    try:
        unread = labs.import_all()
    except (SystemExit, subprocess.CalledProcessError):
        return [("New blood work", "The new PDF could not be read. Ask your agent to run bin/labs.py import.")]
    if unread:
        return [("New blood work", "Some PDFs could not be read. Ask your agent to add those results.")]
    g = labs.goal_rows(labs.load(), json.loads(labs.GOALS.read_text()) if labs.GOALS.exists() else {}, now.date())
    left = [r[0] for r in g if not r[-1]]
    return [("New blood work", "Imported." + (f" {len(g) - len(left)}/{len(g)} lab goals met." if g else "") + (f" Open: {', '.join(left)}." if left else ""))]


def messages(now, c):
    """[(title, text)] due now."""
    day, s, out, on = now.date().isoformat(), slot(now), [], health.is_on
    if on("weight") and s == "morning":
        w = m.latest_weight(day)
        if not w or w["date"] != day:
            out.append(("Weigh-in", "Same time and routine each day works best. Tell your agent the number."))
    if on("food") and s != "morning":
        t, tgt = m.totals(day), m.targets(day)
        if not any(r["date"] == day for r in m.rows(m.LOG)):
            out.append(("Nothing logged yet", "Tell your agent what you ate, rough is fine."))
        elif s == "evening":
            out.append(("Today so far", " · ".join(f"{t[k]:.0f}" + (f"/{tgt[k]}" if k in tgt else "") + u for k, u in (("kcal", " kcal"), ("protein", " g protein")))))
    if on("supplements") and s != "midday":
        todo = [n for n, taken in m.supps_due(day) if not taken]
        if todo:
            plan = json.loads(m.SUPP_PLAN.read_text())
            out.append(("Supplements", "Not logged yet: " + ", ".join(n + (f" ({plan[n]['note']})" if plan[n]["note"] else "") for n in todo)))
    if on("labs") and s == "morning":
        out += new_labs(now)
    if on("labs") and s == "morning" and now.weekday() == 0:
        n, every = labs.days_since_draw(now.date()), health.answer("labs_every_days")
        if n is not None and every and n > every:
            out.append(("Blood work", f"Last draw was {n} days ago; you set every {every}."))
    for r in c["custom"]:
        start = dt.date.fromisoformat(r["start"])
        weeks = (now.date() - start + dt.timedelta(days=start.weekday())).days // 7  # calendar weeks since the start week
        if r["slot"] == s and DAYS[now.weekday()] in r["days"] and weeks % r["every_weeks"] == 0:
            out.append((r["title"], r["text"]))
    return out


def send(msgs, c):
    if c["channel"] == "ntfy":
        if not c["detail"]:
            msgs = [("Health OS", f"{len(msgs)} check-in{'s' if len(msgs) > 1 else ''} waiting.")]
        for title, text in msgs:  # JSON publishing: titles may hold any character
            base, topic = c["url"].rsplit("/", 1)
            req = urllib.request.Request(base, data=json.dumps({"topic": topic, "title": title, "message": text}).encode())
            urllib.request.urlopen(req, timeout=10).close()
        return
    for title, text in msgs:
        if platform.system() == "Darwin":
            subprocess.run(["osascript", "-e", "on run a", "-e", "display notification (item 2 of a) with title (item 1 of a)",
                            "-e", "end run", title, text], check=True)
        else:
            subprocess.run(["notify-send", "--", title, text], check=True)


def install(hours):
    script = str(Path(__file__).resolve())
    if platform.system() != "Darwin":
        print("add this line with `crontab -e`:")
        env = f"HEALTH_OS_DATA={shlex.quote(str(health.DATA))} " if os.environ.get("HEALTH_OS_DATA") else ""
        print(f"0 {','.join(map(str, hours))} * * * {env}{shlex.quote(sys.executable)} {shlex.quote(script)} run")
        return
    job = {"Label": LABEL, "ProgramArguments": [sys.executable, script, "run"],
           "StartCalendarInterval": [{"Hour": h, "Minute": 0} for h in hours],
           "StandardErrorPath": str(Path.home() / "Library/Logs/health-os-remind.log")}
    if os.environ.get("HEALTH_OS_DATA"):
        job["EnvironmentVariables"] = {"HEALTH_OS_DATA": str(health.DATA)}
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["launchctl", "unload", str(PLIST)], capture_output=True)
    PLIST.write_bytes(plistlib.dumps(job))
    subprocess.run(["launchctl", "load", str(PLIST)], check=True)
    print(f"scheduled at {', '.join(f'{h}:00' for h in hours)}: {PLIST}")


def main(argv):
    cmd, args = (argv[0] if argv else ""), argv[1:]
    if cmd == "uninstall":  # must work after opting out
        subprocess.run(["launchctl", "unload", str(PLIST)], capture_output=True) if PLIST.exists() else None
        PLIST.unlink(missing_ok=True)
        print("schedule removed" + ("" if platform.system() == "Darwin" else "; delete the line with `crontab -e`"))
        return 0
    if cmd == "run" and not health.is_on("reminders"):
        return 0  # opted out but still scheduled: stay quiet
    health.require("reminders")
    c = conf()
    if cmd == "run":
        due = messages(dt.datetime.now(), c)
        if "--dry" in args:
            print("\n".join(f"{t}: {x}" for t, x in due) or "nothing due")
        elif due:
            send(due, c)
        return 0
    if cmd == "channel" and args == ["desktop"]:
        c["channel"] = "desktop"
    elif cmd == "channel" and args[:1] == ["ntfy"] and len(args) < 3:
        args = args if len(args) == 2 else ["ntfy", "https://ntfy.sh/" + secrets.token_urlsafe(24)]
        if not args[1].startswith("https://") or args[1].count("/") < 3 or len(args[1].rsplit("/", 1)[1]) < 16:
            sys.exit("use https://<server>/<topic> with a random topic of 16+ characters: anyone who knows the topic can read it")
        c.update(channel="ntfy", url=args[1])
        print("subscribe to this in the ntfy app, and keep it to yourself: " + args[1])
    elif cmd == "detail" and args in (["on"], ["off"]):
        c["detail"] = args == ["on"]
    elif cmd == "add" and len(args) >= 3 and args[2] in SLOTS:
        rest = args[3:]
        weeks = rest[rest.index("every-weeks") + 1] if "every-weeks" in rest[:-1] else "1"
        weeks = int(weeks) if weeks.isdigit() else 0
        days = rest[0].split(",") if rest and rest[0] != "every-weeks" else list(DAYS)
        if weeks < 1 or not set(days) <= set(DAYS):
            sys.exit(f"days are {','.join(DAYS)}; every-weeks is 1 or more")
        c["custom"].append({"title": args[0], "text": args[1], "slot": args[2], "days": days, "every_weeks": weeks,
                            "start": dt.date.today().isoformat()})
    elif cmd == "remove" and len(args) == 1 and args[0].isdigit() and 1 <= int(args[0]) <= len(c["custom"]):
        del c["custom"][int(args[0]) - 1]
    elif cmd == "install":
        if not all(h.isdigit() and int(h) < 24 for h in args):
            sys.exit("hours are whole numbers from 0 to 23, e.g. install 9 14 20")
        install([int(h) for h in args] or [9, 14, 20])
        return 0
    elif cmd != "list":
        print(__doc__)
        return 1
    if cmd != "list":
        health.write_json(CONF, c)
    print(f"channel {c['channel']}, detail {'on' if c['detail'] else 'off'}")
    for i, r in enumerate(c["custom"], 1):
        print(f"{i}. {r['title']} ({r['slot']}, {','.join(r['days'])}, every {r['every_weeks']} wk): {r['text']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
