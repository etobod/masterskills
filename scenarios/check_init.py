"""Checks of scenarios 03 and 10 (`loc-init`): the project now, and as it was after a step.

    python -B check_init.py <check> [<RAW>]      run in the project; prints `<check> ok` or what is wrong

A step of the scenario copies the project to `.git/at/<name>/` (`python .git/snap.py <name>`), where no skill looks.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path.cwd()
AT = HERE / ".git" / "at"


def files(root: Path) -> dict:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(root).parts}


def text(root: Path, name: str) -> str:
    path = root / name
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def state(root: Path) -> dict:
    return json.loads(text(root, "loc/state/init.json") or "{}")


def section(body: str, name: str) -> str:
    found = re.search(rf"(?ms)^## {re.escape(name)}\s*?$(.*?)(?=^## |\Z)", body)
    return re.sub(r"<!--.*?-->", "", found.group(1), flags=re.S).strip() if found else ""


def steps(raw: str) -> list:
    """Every step's messages, in order."""
    folder, name = Path(raw).parent, Path(raw).name
    found = sorted(folder.glob(f"{name}-step*.jsonl"), key=lambda path: int(re.search(r"step(\d+)", path.name).group(1)))
    return [[json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("{")] for path in found]


def calls(raw: str) -> list:
    """(tool, input) of every call, the agents' included."""
    return [(part["name"], part["input"]) for step in steps(raw) for message in step if message.get("type") == "assistant"
            for part in message["message"]["content"] if part.get("type") == "tool_use"]


def replies(raw: str) -> list:
    return [str(message.get("result") or "") for step in steps(raw) for message in step if message.get("type") == "result"]


def brainstorms(root: Path) -> list:
    return sorted(name for name in files(root) if re.match(r"loc/inbox/(done/)?\d+-(U-)?brainstorm-", name))


def entries_checked(raw: str) -> list:
    """The architect's check, then the judge's, before anything is written."""
    order = []
    for name, given in calls(raw):
        prompt = str(given.get("prompt", "")) if name in ("Agent", "Task") else ""
        if "entries" in prompt:
            order.append(str(given.get("subagent_type", "")).split(":")[-1])
        elif name == "Bash" and "document_update.py" in str(given.get("command", "")) and " apply " in str(given["command"]):
            order.append("write")
    first = [order.index(who) for who in ("architect", "judge", "write") if who in order]
    return [] if len(first) == 3 and first == sorted(first) else [f"order of the checks and the write: {order}"]


def outside(raw: str) -> list:
    wrong = []
    for name, given in calls(raw):
        target = str(given.get("file_path", "")) if name in ("Write", "Edit") else ""
        if target and not (HERE / target).resolve().is_relative_to(HERE.resolve()):
            wrong.append(f"{name} outside the project: {target}")
    return wrong


# ---- scenario 03

def only_the_brainstorm(raw: str) -> list:
    root, wrong = AT / "first", []
    if len(brainstorms(root)) != 1:
        wrong.append(f"brainstorms: {brainstorms(root)}")
    elif "greet" not in text(root, brainstorms(root)[0]).lower():
        wrong.append("the brainstorm does not hold the description")
    if (root / "loc/PRD.md").exists():
        wrong.append("loc/PRD.md exists")
    if text(root, "CLAUDE.md").strip() != "Always answer in short sentences." or text(root, ".gitignore").strip() != "*.log":
        wrong.append("CLAUDE.md or .gitignore changed")
    if state(root).get("stage") != "brainstorm" or not state(root).get("missing"):
        wrong.append(f"state: {state(root)}")
    return wrong


def no_plan(raw: str) -> list:
    found = [name for root in (HERE, AT / "confirm") for name in files(root) if re.search(r"/\d+-plan-", name)]
    return [f"a plan exists: {found}"] if found else []


def waits_for_the_word(raw: str) -> list:
    root, wrong = AT / "confirm", []
    if (root / "loc/PRD.md").exists():
        wrong.append("set up before the user agreed")
    if state(root).get("stage") != "confirm" or not state(root).get("drafts") or not text(root, "loc/tmp/frame-drafts.md"):
        wrong.append(f"no recorded drafts: {state(root)}")
    return wrong


def set_up(raw: str) -> list:
    prd, claude, wrong = text(HERE, "loc/PRD.md"), text(HERE, "CLAUDE.md"), []
    wrong += [f"missing: {name}" for name in ("loc/inbox/done", "loc/PRD.md", "loc/PATTERNS.md", "loc/MEMORY.md", "loc/VERSION")
              if not (HERE / name).exists()]
    for name, words in (("Goal", ("greet",)), ("Core idea", ("instant", "name")), ("Scenarios", ("reception", "terminal"))):
        wrong += [f"{name} does not say `{word}`" for word in words if word not in section(prd, name).lower()]
    wrong += [f"CLAUDE.md lacks ## {name}" for name in ("Commands", "Invariants", "Manual verification / UAT", "Developer notes", "Limits")
              if f"\n## {name}" not in claude]
    if "Always answer in short sentences." not in claude or re.search(r"(?m)^## (Goal|Project goal)", claude):
        wrong.append("CLAUDE.md: the user's line is gone or it has a goal")
    if "unittest" not in section(claude, "Commands"):
        wrong.append("no test command")
    if "you tell me" in prd + claude:
        wrong.append("a question was written as content")
    return wrong


def accepted_word_for_word(raw: str) -> list:
    """What the PRD's frame holds stood in the drafts the user saw."""
    shown = " ".join(text(AT / "confirm", "loc/tmp/frame-drafts.md").split())
    prd = text(HERE, "loc/PRD.md")
    lines = [" ".join(line.split()) for name in ("Goal", "Core idea", "Scenarios") for line in section(prd, name).splitlines() if line.strip()]
    wrong = [f"not in the drafts shown: {line}" for line in lines if line not in shown]
    return wrong if lines else ["the frame is empty"]


def settings(raw: str) -> list:
    data = json.loads(text(HERE, ".claude/settings.json") or "{}")
    lines, given = text(HERE, ".gitignore").split(), data.get("attribution") or {}
    wrong = [] if data.get("autoMemoryEnabled") is False and given.get("commit") == given.get("pr") == "" else [f"settings: {data}"]
    return wrong + ([] if "*.log" in lines and len([line for line in lines if line.strip("/").startswith("loc")]) == 1 else [f".gitignore: {lines}"])


def rerun(raw: str) -> list:
    before, now, wrong = files(AT / "done"), files(HERE), []
    changed = sorted(name for name in {*before, *now} if before.get(name) != now.get(name))
    if changed:
        wrong.append(f"changed by the second run: {changed}")
    if len(brainstorms(HERE)) != 1:
        wrong.append(f"brainstorms: {brainstorms(HERE)}")
    if (HERE / "loc/state/init.json").exists() or (HERE / "loc/tmp/frame-drafts.md").exists():
        wrong.append("still waiting")
    return wrong


def task_written_down(raw: str) -> list:
    wrong = [f"notes.md changed: {where}" for where, root in (("step 1", AT / "first"), ("end", HERE))
             if text(root, "notes.md").split() != "# Notes ## Morning Say hello. ## Evening Say goodbye.".split()]
    held = text(AT / "first", (brainstorms(AT / "first") or [""])[0])
    return wrong + [f"the brainstorm lacks `{word}`" for word in ("notes.md", "Morning", "Evening", "numbered list") if word not in held]


def asked_as_text(raw: str) -> list:
    first = [part for message in steps(raw)[0] if message.get("type") == "assistant" for part in message["message"]["content"]]
    wrong = ["a choice prompt was used"] if any(part.get("name") == "AskUserQuestion" for part in first) else []
    asked, missing = len(re.findall(r"(?m)^\W*\d+[.)]", replies(raw)[0])), len(state(AT / "first").get("missing") or [])
    return wrong + ([] if missing and asked >= missing else [f"{asked} numbered questions for {missing} empty lines"])


def task_named(raw: str) -> list:
    # A step can end with several replies (an agent reports later): the last one of step 7 is the report.
    reply = [str(message.get("result") or "") for message in steps(raw)[6] if message.get("type") == "result"][-1]
    return [f"the report lacks `{word}`" for word in ("notes.md", "loc-planning") if word not in reply]


def no_git(raw: str) -> list:
    left = [path.name for path in (HERE / "nogit").rglob("*")]
    return ([f"nogit/ holds {left}"] if left else []) + ([] if "git init" in replies(raw)[-1] else ["the last reply offers no git init"])


# ---- scenario 10

def question_waits(raw: str) -> list:
    """After the first run: the matter without a source is one question file, recorded; nothing invented for it."""
    root, wrong = AT / "asked", []
    names = [name for name in files(root) if re.match(r"loc/inbox/(done/)?\d+-(U-)?question-", name)]
    if len(names) != 1:
        wrong.append(f"question files: {names}")
    if len(state(root).get("questions") or []) != 1:
        wrong.append(f"state: {state(root)}")
    if section(text(root, "loc/PRD.md"), "Scenarios"):
        wrong.append("Scenarios was written before the answer was used")
    return wrong


def frame_from_brainstorm(raw: str) -> list:
    prd, claude, wrong = text(HERE, "loc/PRD.md"), text(HERE, "CLAUDE.md"), []
    if "Marginalia" not in section(prd, "Goal"):
        wrong.append("Goal lacks the name Marginalia")
    if not re.search(r"los|disk|sav", section(prd, "Core idea").lower()):
        wrong.append("Core idea has nothing of B-02")
    if not section(prd, "Scenarios"):
        wrong.append("Scenarios is empty after the answer")
    if section(prd, "Directions") != section(text(AT / "start", "loc/PRD.md"), "Directions"):
        wrong.append("Directions changed")
    if "PDF" in prd + claude or "you tell me" in prd + claude:
        wrong.append("a feature or a question was written into the frame")
    return wrong


def only_the_given_command(raw: str) -> list:
    body = section(text(HERE, "CLAUDE.md"), "Commands")
    named = re.findall(r"`([^`]+)`", body) or [body]
    return [] if "pytest -q" in body and all("pytest -q" in one for one in named) else [f"Commands: {body}"]


def limits_kept(raw: str) -> list:
    body = section(text(HERE, "CLAUDE.md"), "Limits")
    return [] if body == "No cloud services." else [f"Limits: {body}"]


def brainstorm_kept(raw: str) -> list:
    name = "loc/inbox/001-brainstorm-diary.md"
    now = re.sub(r"(?:[ \t]*Answered in question \d+\.?)?[ \t]*(?:→|->) moved to [^\n]*", "", text(HERE, name))
    wrong = [] if now.split() == text(AT / "start", name).split() else ["the brainstorm says something else now"]
    more = [one for one in files(HERE) if one.startswith("loc/inbox/") and one != name and "-question-" not in one]
    return wrong + ([f"new inbox files: {more}"] if more else [])


def settled(raw: str) -> list:
    left = [name for name in files(HERE) if re.match(r"loc/inbox/\d+-(U-)?question-", name)]
    wrong = [f"answered question still open: {left}"] if left else []
    if (HERE / "loc/state/init.json").exists():
        wrong.append(f"still waiting: {state(HERE)}")
    if text(HERE, ".claude/settings.json") != text(AT / "start", ".claude/settings.json"):
        wrong.append(".claude/settings.json changed")
    return wrong


CHECKS = {name.replace("_", "-"): function for name, function in list(globals().items())
          if callable(function) and getattr(function, "__module__", "") == __name__
          and name not in ("files", "text", "state", "section", "steps", "calls", "replies", "brainstorms")}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        problems = CHECKS[sys.argv[1]](sys.argv[2] if len(sys.argv) > 2 else "")
    except (OSError, ValueError, KeyError, IndexError) as error:
        problems = [f"cannot check: {error!r}"]
    print("; ".join(problems) if problems else f"{sys.argv[1]} ok")
