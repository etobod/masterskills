"""Where `loc-init` waits: `loc/state/init.json`, so that a later run or another session goes on from there.

    {"stage": ..., "brainstorm": path or null, "questions": [path], "missing": [...],
     "drafts": {"path", "sha256"} or null, "accepted": bool, "next_action": ...}

Stages: `brainstorm` (a new project's `## Project` lines are missing), `questions` (the user's answer),
`answered` (every answer is there, not yet used), `confirm` (a new project waits for the user's `Set up`),
`write` (set up; the accepted drafts are still to be written). The stage is worked out again on every read
from the files, so it is never older than they are. `init_project.py` writes the file; `frame.py` and the
session-start hook only read it (`waiting`).
"""
import hashlib
import json
from pathlib import Path

from inbox_summary import NAME, answered

STATE = "loc/state/init.json"
DRAFTS = "loc/tmp/frame-drafts.md"
EMPTY = {"stage": "", "brainstorm": None, "questions": [], "missing": [], "drafts": None, "accepted": False,
         "next_action": ""}


def load(project: Path):
    """The recorded state, or None: no file, or one that cannot be read (it is then made again)."""
    try:
        data = json.loads((project / STATE).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return {**EMPTY, **{key: data[key] for key in EMPTY if key in data}} if isinstance(data, dict) else None


def save(project: Path, state: dict) -> None:
    path = project / STATE
    data = (json.dumps(state, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if path.is_file() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(path.name + ".new")
    new.write_bytes(data)
    new.replace(path)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def question(project: Path, number: str):
    """The question file with this number, wherever its owner mark or an answer moved it."""
    for folder in ("loc/inbox", "loc/inbox/done"):
        for path in sorted((project / folder).glob(f"{number}-*.md")):
            match = NAME.match(path.name)
            if match and match.group(3) == "question":
                return path
    return None


def is_open(project: Path, name: str) -> bool:
    path = project / name
    return path.parent.name != "done" and not answered(path.read_text(encoding="utf-8", errors="replace"))


def refreshed(project: Path, state: dict, missing=()) -> dict:
    """The state as the files stand now. `missing`: a new project's empty `## Project` lines."""
    state = dict(state)
    new = not (project / "loc" / "PRD.md").is_file()
    found = [question(project, Path(name).name.split("-")[0]) for name in state["questions"]]
    state["questions"] = [path.relative_to(project).as_posix() for path in found if path]
    state["missing"] = list(missing) if new else []
    waits = [name for name in state["questions"] if is_open(project, name)]
    drafts = state["drafts"]["path"] if state["drafts"] else None
    answers = ", ".join(state["questions"])
    if new and state["missing"]:
        stage, action = "brainstorm", (f"write what the user says into {state['brainstorm']} (`/masterskills:loc-brainstorm`), "
                                       "then `/masterskills:loc-init`")
    elif waits:
        stage, action = "questions", f"the user answers {', '.join(waits)}; then `/masterskills:loc-init`"
    elif new and state["accepted"]:
        stage, action = "confirm", "the user accepted, the setup was interrupted: run the same command with `--setup` again"
    elif new:
        stage = "confirm"
        action = f"show {drafts} and ask `Set up` or `Not yet`" if drafts else f"draft the frame into {DRAFTS} (loc-init, \"A new project\")"
        if answers:
            action = f"put the answers of {answers} into the drafts, have them checked, then {action}"
    elif state["accepted"]:
        stage = "write"
        action = (f"write the accepted {drafts} (`references/brainstorm.md`)" if drafts and (project / drafts).is_file()
                  else "the drafts are written: run `init_project.py --settled`")
    elif state["questions"]:
        stage, action = "answered", f"`references/frame.md` from §2, `Known: {answers}`"
    else:
        stage, action = "", ""
    state.update(stage=stage, next_action=action)
    return state


def waiting(project: Path):
    """What `loc-init` waits for now, or None. Writes nothing."""
    state = load(project)
    if state is None:
        return None
    from init_project import project_missing  # it imports this module
    path = project / state["brainstorm"] if state["brainstorm"] else None
    state = refreshed(project, state, project_missing(path if path and path.is_file() else None))
    return state if state["stage"] else None
