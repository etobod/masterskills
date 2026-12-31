#!/usr/bin/env python3
"""SessionStart hook: inject the core rules and the project's open inbox.

First it puts back a file left mutated by an interrupted session
(`scripts/mutate.py`), so broken code never survives into the next one.

Runs on startup, a resumed session, /clear and after compaction, so the rules come back into
context whenever it is rebuilt. Reads the hook input JSON from stdin and
prints hookSpecificOutput.additionalContext as JSON. An old `loc/` format also
gets a systemMessage, shown to the user whatever the model does with its context.
A project whose frame (PRD Goal, Core idea, Scenarios, a test command) is empty
gets that first, before the inbox: no goal, no work.
A CI check `after_push.py` left in `loc/state/ci-check.json` (a run still queued
or running) is asked for again.
"""

import json
import os
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "scripts"))

import frame  # noqa: E402
import init_project  # noqa: E402
import init_state  # noqa: E402
from inbox_summary import summarize  # noqa: E402
from migrate import FORMAT, read_format  # noqa: E402
from mutate import restore  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from after_push import pending  # noqa: E402
from plugin_commands import script_command  # noqa: E402


def read_input() -> dict:
    try:
        return json.load(sys.stdin)
    except (ValueError, OSError):
        return {}


def project_dir(hook_input: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or hook_input.get("cwd") or os.getcwd())


def inbox_section(summary: dict, project: Path) -> str:
    if init_project.is_eval(project):
        return "## Evaluation directory\nOnly `loc-eval` works here: no `loc/` but the `loc/inbox/` of its questions, and no setup of a project. Offer neither."
    if not summary["has_inbox"]:
        # OpenCode names its Python in MASTERSKILLS_PYTHON; its choice prompt is the `question` tool.
        ask = "the `question` tool" if os.environ.get("MASTERSKILLS_PYTHON") else "`AskUserQuestion`"
        return ("## No loc/ yet\nThis project has no `loc/inbox/` yet. Before any masterskills skill other than "
                f"`loc-init` runs here (unless the skill says it works without `loc/`), ask with {ask}: `Run loc-init first` (recommended) or `Do nothing`. "
                "Run: the `loc-init` skill with the argument `for <skill>`, then that skill. "
                "Do nothing: the skill does not run.")

    lines = [f"## Inbox — {len(summary['inbox'])} open"]
    for item in summary["inbox"]:
        kind = item["type"] or "?"
        empty = " — still the empty template: fill it or delete it" if item.get("template") else ""
        user = " — waits for you" if item.get("user") else ""
        if item.get("hidden"):
            user = (f" — a planning run that was cut; `/masterskills:loc-planning {item['number']}` goes on with it. "
                    "Not the active brainstorm")
        elif item["type"] == "brainstorm" and not item.get("user"):
            user = " — approved, waits for `/masterskills:loc-planning`; still the active brainstorm until everything in it is planned: a new topic goes here"
        elif item["type"] == "quick":
            user = " — an unfinished loc-debug run; `/masterskills:loc-debug` goes on with it, before other planning or building"
        elif item["type"] == "question" and item.get("quick") and not item.get("user"):
            user = f" — answered; `/masterskills:loc-debug` goes on with quick {item['quick']} at once"
        elif item["type"] in ("question", "user") and not item.get("user"):
            user = " — answered, work for a consumer"
        lines.append(f"- `{item['path']}` ({kind}) {item['title']}".rstrip() + user + empty)
    if not summary["inbox"]:
        lines.append("Nothing open.")
    if summary["state"]:
        lines.append(f"\nActive plan state: `{summary['state'][0]}`")
    lines.append(inbox_commands())
    return "\n".join(lines)


def inbox_commands() -> str:
    return (
        "\nInbox commands: run each alone in the Bash tool, from the project directory "
        "(no `cd`, `&&` or PowerShell), so they need no approval.\n"
        f'- New file from its template, time from the clock: `{script_command("scripts/next_number.py")} '
        '--type <question|deferred|...> --slug "<few words>" --title "<title>" --source "<where it came from>" '
        '--by "<who created it; for a question who recommends, e.g. architect (Triage)>"`\n'
        f'- A brainstorm/question/user ready for its consumer (drops its `U`): `{script_command("scripts/inbox_owner.py")} '
        '--number <NNN> --director`; a brainstorm open again: `--user`\n'
        "- Close a file: `mv loc/inbox/<file> loc/inbox/done/`\n"
        f'- A lost agent report (core rule 6a): `{script_command("scripts/lost_report.py")} --help`'
    )


def mutation_section(project: Path) -> str:
    try:
        code, result = restore(project)
    except (OSError, ValueError, KeyError) as error:
        code, result = 2, {"error": str(error)}
    if code != 0:
        return f"\n\n## Interrupted mutation\nRestore failed: {result['error']} Fix this before anything else."
    if result["restored"]:
        return (f"\n\n## Interrupted mutation\nRestored `{result['restored']}` from its backup "
                "after an interrupted mutation; its hash matches the original.")
    return ""


def old_format(project: Path):
    """The format `loc/` must be migrated from, or None; a new project in its brainstorm stage has nothing old."""
    if init_project.is_new(project) and not (project / "loc" / "PRD.md").is_file():
        return None
    version = read_format(project / "loc")
    return version if version is not None and version < FORMAT else None


def migration_section(project: Path) -> str:
    version = old_format(project)
    if version is None:
        return ""
    return (f"\n\n## Old loc/ format\n`loc/` is in format {version}. Before other work, run "
            f"/masterskills:loc-init without asking; it migrates loc/ to format {FORMAT}.")


def waiting_section(project: Path) -> str:
    """Where `loc-init` stopped, so that this session goes on instead of starting over."""
    state = init_state.waiting(project)
    return f"## Setup waiting\nStage `{state['stage']}`. Next: {state['next_action']}.\n\n" if state else ""


def frame_section(project: Path) -> str:
    if not (project / "loc" / "inbox").is_dir() or init_project.is_eval(project):
        return ""
    gaps = frame.missing(project)
    plans = frame.rework(project)
    rework = ("## Plans to rework\n" + ", ".join(plans) + ": written for an older loc/ format; no run takes them. "
              "Rework each with `/masterskills:loc-planning <NNN>` before running it.\n\n") if plans else ""
    if not gaps:
        return rework
    if not (project / "loc" / "PRD.md").is_file():
        # The frame comes from the project's brainstorm once the user agrees to the setup, never before it.
        return rework + ("## New project\nNo `loc/PRD.md` yet: `/masterskills:loc-brainstorm` says what the project "
                         "is for, then `/masterskills:loc-init` sets it up.\n\n")
    return rework + ("## Project frame missing\n" + ", ".join(f"`{gap}`" for gap in gaps) + ". The frame first, before "
            "any plan or other work: repair it without asking, as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/"
            "references/frame.md` says.\n\n")


def ci_section(project: Path) -> str:
    check = pending(project)
    return f"\n\n{check}" if check else ""


def version_section() -> str:
    """Claude Code restores a skill's text, after compaction, from the plugin version last used
    in the session, not the installed one; the installed root lets the model tell the copies apart."""
    if os.environ.get("MASTERSKILLS_PYTHON"):
        return ""  # OpenCode installs the skills themselves: no older copy to tell apart
    root = (os.environ.get("CLAUDE_PLUGIN_ROOT") or str(PLUGIN_ROOT)).replace("\\", "/")
    try:
        version = json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return ""
    return (f"\n\n## Plugin version\nInstalled: masterskills {version}, `{root}`. A masterskills skill text whose "
            "base directory names another directory is an older copy kept by this conversation: read "
            f"`{root}/skills/<name>/SKILL.md` and follow it instead.")


def main() -> int:
    hook_input = read_input()
    project = project_dir(hook_input).resolve()
    mutation = mutation_section(project)
    rules = (PLUGIN_ROOT / "rules" / "core.md").read_text(encoding="utf-8").strip()
    summary = summarize(project)

    context = f"{rules}\n\n{frame_section(project)}{waiting_section(project)}{inbox_section(summary, project)}{migration_section(project)}{ci_section(project)}{mutation}{version_section()}\n"
    output = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": context,
        }
    }
    version = old_format(project)
    if version is not None:
        output["systemMessage"] = (f"masterskills: loc/ is in format {version}; run /masterskills:loc-init "
                                   f"to migrate it to format {FORMAT}.")
    # ASCII-only JSON: safe whatever the console code page is on Windows.
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
