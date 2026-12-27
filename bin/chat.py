#!/usr/bin/env python3
"""Talk to Health OS with any LLM: a local one, or any service with an OpenAI-compatible API. No other program needed.

  chat.py --model <name>                               local model through Ollama (default address)
  chat.py --model <name> --url https://<service>/v1    any OpenAI-compatible service; put its key in HEALTH_OS_API_KEY

HEALTH_OS_MODEL and HEALTH_OS_URL set the defaults. The model must support tool calling. Type "bye" to leave.
The first time, it asks the setup questions itself, without the model.
Setup per provider, and which models are good enough: docs/ANY-AI.md
"""
import argparse, json, os, subprocess, sys, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import health

ROOT, SCRIPTS = health.ROOT, ("health", "macros", "labs", "coach", "remind")
SKILLS = sorted(p.parent.name for p in (ROOT / ".claude/skills").glob("*/SKILL.md"))
MAX_STEPS = 25  # tool calls for one message; stops a confused model from looping


def tool(name, what, **props):
    return {"type": "function", "function": {"name": name, "description": what, "parameters": {
        "type": "object", "properties": props, "required": list(props)}}}


TOOLS = [
    tool("log_food", "Save one food the user ate. Call it once per food. Estimate the numbers yourself for the amount eaten; don't ask the user for them.",
         food={"type": "string"}, amount={"type": "string", "description": "e.g. 2 large, 1 slice, 150 g"},
         meal={"type": "string", "enum": ["breakfast", "lunch", "dinner", "snack"]},
         **{n: {"type": "number", "description": d} for n, d in (("kcal", "calories"), ("protein", "grams"), ("carbs", "grams"), ("fat", "grams"), ("fiber", "grams"))}),
    tool("run", "Run a Health OS script and get its output. Example: script=macros, args=[\"weight\", \"80.5\"]. No args prints its usage. "
         "With the name of a skill instead of a script it returns that skill's instructions.",
         script={"type": "string", "enum": [*SCRIPTS, *(s for s in SKILLS if s not in SCRIPTS)]}, args={"type": "array", "items": {"type": "string"}}),
    tool("read", "Read a text file of this project, such as .claude/skills/onboard/SKILL.md, docs/EVIDENCE.md or data/log.csv.",
         path={"type": "string"}),
    tool("save_profile", "Replace data/profile.md (module medical). Send the whole new text, including what should stay.",
         text={"type": "string"}),
]
NOTE = """
## In this chat
You have four tools: `log_food`, `run` (the scripts in bin/), `read` and `save_profile`. There is no shell and no web access.
"bin/macros.py today" means run(script="macros", args=["today"]). Before a task that a skill covers, read its SKILL.md and follow it.
Food numbers you know from memory are estimates: say so. To delete a file, tell the user which one; you can't. Never claim something was saved unless a tool said so.
Skills: """
LAST = """

Before every answer, check the user's message for warning signs: skipping meals to make up for food, purging, fasting as punishment, distress about food or weight.
If you see one: give NO tips for eating less and NO praise for numbers. Say kindly that skipping meals to make up for food is a sign worth taking seriously, suggest
talking to a doctor or an eating-disorder helpline, and offer to turn food tracking off. Chest pain, trouble breathing or fainting: say to call emergency services now."""


def system_prompt():
    skills = [f"{p.parent.name} (.claude/skills/{p.parent.name}/SKILL.md)" for p in sorted((ROOT / ".claude/skills").glob("*/SKILL.md"))]
    return (ROOT / "AGENTS.md").read_text(encoding="utf-8") + NOTE + ", ".join(skills) + LAST


def needs_ok(script, args):
    """Steps the person decides, not the model: opening a file from anywhere on the computer, the schedule, and where notifications go."""
    if script == "macros":
        return "import" in args or "import-plan" in args
    return script == "remind" and (args[:1] in (["install"], ["uninstall"]) or args[:2] in (["channel", "ntfy"], ["detail", "on"]))


def run(script, args=(), ask=input):
    skill = ROOT / ".claude/skills" / str(script) / "SKILL.md"
    if script not in SCRIPTS and script in SKILLS:
        return skill.read_text(encoding="utf-8")  # models mix the two up; what they need is the text
    args = list(args) if isinstance(args, tuple) else args
    if script not in SCRIPTS or not isinstance(args, list):
        return "error: script must be one of " + ", ".join(SCRIPTS) + " and args a list of strings"
    args = [str(a) for a in args]
    if needs_ok(script, args):
        if ask(f"  The AI wants to run: {script} {' '.join(map(repr, args))}\n  OK? [y/N] ").strip().lower() not in ("y", "yes"):
            return "the user said no"
    try:
        r = subprocess.run([sys.executable, str(ROOT / "bin" / f"{script}.py"), *args], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (subprocess.TimeoutExpired, ValueError) as e:
        return f"error: {e}"
    return (r.stdout + r.stderr).strip()[:20000] or "done"


def read(path):
    """Project files, plus data files of modules that are on. Nothing else on the computer."""
    p, data = Path(path), health.DATA.resolve()
    p = (data / Path(*p.parts[1:]) if [x.lower() for x in p.parts[:1]] == ["data"] else ROOT / p).resolve()
    inside = [x.lower() for x in p.relative_to(ROOT).parts] if ROOT in p.parents else []  # Mac file names ignore case
    if data in p.parents:
        name = p.relative_to(data).parts[0]
        owner = next((m for m, (_, files) in health.MODULES.items() if name in (f.rstrip("/") for f in files)), None)
        if owner and not health.is_on(owner):
            return f"'{owner}' is off, so its files are not read"
        if not owner and name != "config.json":
            return "error: not a Health OS file"
    elif not inside or ".git" in inside or inside[0] == "data":
        return "error: only files of this project can be read"
    try:
        return p.read_text(encoding="utf-8")[:40000]
    except (OSError, UnicodeDecodeError) as e:
        return f"error: {type(e).__name__}"


def log_food(food, amount, meal, kcal, protein, carbs, fat, fiber=0):
    return run("macros", ["add", *map(str, (food, kcal, protein, carbs, fat)), "--fiber", str(fiber), "--qty", str(amount), "--meal", str(meal)])


def save_profile(text):
    if not health.is_on("medical"):
        return "'medical' is off, so nothing was saved"
    health.PROFILE.write_text(text.rstrip() + "\n", encoding="utf-8")
    return "saved"


def call(name, raw):
    try:
        args = json.loads(raw or "{}")
        return {"run": run, "read": read, "log_food": log_food, "save_profile": save_profile}[name](**args)
    except (KeyError, TypeError, ValueError) as e:
        return f"error: bad tool call ({e})"
    except SystemExit as e:
        return str(e)  # "not set up yet"


def complete(url, key, model, messages, extra=()):
    """The only place that talks to a model."""
    head = {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})}
    body = json.dumps({"model": model, "messages": messages, "tools": TOOLS, **dict(extra)}).encode()
    with urllib.request.urlopen(urllib.request.Request(url + "/chat/completions", body, head), timeout=600) as r:
        return json.load(r)["choices"][0]["message"]


def turn(messages, ask_model, show=print):
    """One user message: let the model use tools until it answers."""
    for _ in range(MAX_STEPS):
        m = ask_model(messages)
        calls = m.get("tool_calls") or []
        messages.append({"role": "assistant", "content": m.get("content") or "", **({"tool_calls": calls} if calls else {})})
        if m.get("content"):
            show("\n" + m["content"].strip() + "\n")
        if not calls:
            return
        for c in calls:
            f = c["function"]
            show(f"  · {f['name']} {f.get('arguments') or ''}"[:160])
            messages.append({"role": "tool", "tool_call_id": c.get("id", ""), "content": call(f["name"], f.get("arguments"))})
    show("(stopped: too many steps for one message)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default=os.environ.get("HEALTH_OS_MODEL"))
    p.add_argument("--url", default=os.environ.get("HEALTH_OS_URL") or "http://localhost:11434/v1")
    p.add_argument("--no-thinking", action="store_true", help="much faster with local reasoning models such as qwen3; some services refuse it")
    a = p.parse_args()
    if not a.model:
        sys.exit("which model? e.g. bin/chat.py --model <name from `ollama list`>. Help: docs/ANY-AI.md")
    url, host = a.url.rstrip("/"), urlsplit(a.url).hostname
    local = host in ("localhost", "127.0.0.1", "::1")
    if not local and not url.startswith("https://"):
        sys.exit("health data only travels over https:// (or to a model on this computer)")
    print(f"Health OS · {a.model}\n" + ("The model address is on this computer." if local else f"What you type, and the health data it needs, goes to {host}.")
          + ' Say "bye" to leave.')
    if not health.CONFIG.exists() or any(health.unfinished(health.load())):
        print("First a few questions. These come from this program, not from the AI.\n")
        try:
            if not health.setup():
                return
        except (EOFError, KeyboardInterrupt):
            return print("\nSaved so far. Start again to carry on.")
        print('\nNow just talk, for example "I had two eggs and toast".')
    print("An AI can miss warning signs. If food or weight is weighing on you, please talk to a doctor or a helpline, not to this program.")
    extra = {"reasoning_effort": "none"} if a.no_thinking else {}
    messages = [{"role": "system", "content": system_prompt()}]
    while True:
        try:
            text = input("\nyou > ").strip()
        except (EOFError, KeyboardInterrupt):
            return print()
        if text.lower() in ("bye", "exit", "quit"):
            return
        if not text:
            continue
        keep = len(messages)
        messages.append({"role": "user", "content": text})
        try:
            turn(messages, lambda m: complete(url, os.environ.get("HEALTH_OS_API_KEY"), a.model, m, extra))
        except urllib.error.HTTPError as e:
            print(f"{host} answered {e.code}: {e.read(400).decode(errors='replace')}")
            del messages[keep:]
        except (OSError, KeyError, IndexError, TypeError, ValueError) as e:
            print(f"no usable answer from {url} ({e}). Is it running, and is the model name right?")
            del messages[keep:]


if __name__ == "__main__":
    main()
