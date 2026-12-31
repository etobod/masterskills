#!/usr/bin/env python3
"""PreToolUse (`Skill`) and UserPromptSubmit hook: a new project works only on its brainstorm.

024 B-12: a project without `loc/PRD.md` has not been set up yet (`loc-init` starts it with a
brainstorm, `scripts/init_project.py`). Until it is, every skill of the plugin but `loc-init`,
`loc-brainstorm` and `loc-eval` (which needs no project) is refused, whether the model calls it (`Skill`) or the user types it
(`/masterskills:loc-planning`), with a reason that points to the brainstorm.
In a directory `loc-eval` works in, only `loc-eval` runs.

035 B-14: `loc-qa` is a step of a plan's run, never a command of its own. Typed, it is always
refused; called, it needs exactly `plan <NNN>` and a `loc/state/<NNN>.json` in `phase: qa`.
OpenCode's skill tool has no arguments (its plugin sends `args: null`): there any plan in that
phase will do.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from init_project import is_eval, plugin_skills, project_brainstorm  # noqa: E402

ALLOWED = {"loc-init", "loc-brainstorm", "loc-eval"}
TYPED = re.compile(r"^\s*/(?:masterskills:)?(loc-[\w-]+)")


def skill_name(hook_input: dict) -> str:
    """The plugin skill this call starts, or ""."""
    if hook_input.get("hook_event_name") == "UserPromptSubmit":
        match = TYPED.match(str(hook_input.get("prompt") or ""))
        name = match.group(1) if match else ""
    else:
        if hook_input.get("tool_name") != "Skill":
            return ""
        full = str((hook_input.get("tool_input") or {}).get("skill") or "")
        prefix, _, name = full.rpartition(":")
        if prefix not in ("", "masterskills"):
            return ""
    return name if name in plugin_skills() else ""


def reason(project: Path, name: str) -> str:
    if is_eval(project):
        return (f"masterskills: `{name}` does not run here: this directory belongs to `loc-eval`. "
                "Open the project's own directory for it.")
    here = f"`{project.as_posix()}`, the directory this session was opened in, has no `loc/PRD.md`"
    inside = ", ".join(f"`{path.parent.parent.name}`" for path in sorted(project.glob("*/loc/PRD.md")))
    if inside:
        return (f"masterskills: `{name}` does not run: {here}. A project is set up in its subdirectory {inside}, but the "
                "plugin works only in the directory the session was opened in, and nothing in the session changes that. "
                f"Open a session in {inside}, or set up this directory with `loc-init` and work here.")
    brainstorm = project_brainstorm(project)
    where = f"`{brainstorm.relative_to(project).as_posix()}`" if brainstorm else "a brainstorm"
    return (f"masterskills: `{name}` waits until the project is set up: {here}. Describe the project in {where} "
            "(`loc-brainstorm`), then run `loc-init`, which sets it up once the brainstorm says what it is for, "
            "who uses it and how, what it stands on, what it is built with and what to build first.")


def qa_refused(project: Path, hook_input: dict) -> str:
    """Why this start of `loc-qa` is not the QA step of a running plan, or ""."""
    given = hook_input.get("tool_input") or {}  # none when typed
    plan = re.fullmatch(r"plan (\d{3,})", str(given.get("args") or "").strip())
    states = [project / "loc" / "state" / f"{plan.group(1)}.json"] if plan else []
    if "args" in given and given["args"] is None:
        states = sorted((project / "loc" / "state").glob("[0-9]*.json"))
    if any(phase(path) == "qa" for path in states):
        return ""
    return ("masterskills: `loc-qa` runs only within `loc-orchestrate`, as the QA step of its plan "
            "(`plan <NNN>`, state `phase: qa`). A plan stopped in that step goes on with `loc-orchestrate`; "
            "a bug outside a plan goes to `loc-debug`; a change without a plan is checked by running the tests it can break.")


def phase(state: Path) -> str:
    try:
        data = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return str(data.get("phase") or "") if isinstance(data, dict) else ""


def main() -> int:
    try:
        hook_input = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    name = skill_name(hook_input)
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or hook_input.get("cwd") or os.getcwd())
    allowed = {"loc-eval"} if is_eval(project) else ALLOWED
    if not name or name in allowed:
        return 0
    if not (project / "loc" / "PRD.md").exists():
        text = reason(project, name)
    else:
        text = qa_refused(project, hook_input) if name == "loc-qa" else ""
    if not text:
        return 0
    if hook_input.get("hook_event_name") == "UserPromptSubmit":
        print(json.dumps({"decision": "block", "reason": text}))
    else:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
