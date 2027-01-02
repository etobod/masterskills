#!/usr/bin/env python3
"""Stop hook: keep the director going while its course is open.

Reads loc/PRD.md `## Course` (`scripts/course.py`). While `**State:** open` and
neither the time limit (`until <time>`, checked here, not by the model) nor the
step cap is reached, it blocks the end of the turn, naming the next step. Steps
are counted by `course.py done`, not here, so waiting costs none. When this
hook already made the model go on (`stop_hook_active`) and it stops again, the
turn ends only while `Next` names a started step: it is waiting, e.g. for a background
agent that resumes it. With no step started it blocks again, at most `REPEATS` times in a
row with the same `Next` (counted in `loc/state/director-stop.json`). A limit, and
the user's own stop, wait for the step still running. A quick that can go on, or a file of the
course handed over without its facts (`director_work.py`), is named and also blocks the second stop,
unless it is that running step. With no step started, no work that can run and questions put aside, it blocks so that
they are asked now; once every one was asked (`director_work.py asked`) the turn ends and the course waits open for the
answers. A reached limit sets `stopping — <reason>` and blocks once more
for the stop report; the next stop closes the course. Without a PRD, a course,
or an open one, it prints nothing: the turn ends as usual.

Reads the hook input JSON from stdin. Always exits 0.
"""

import json
import os
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "scripts"))

import director_work  # noqa: E402
from course import OPEN, STEP, STEPS, close, fields, join, reached, set_field, split, started  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plugin_commands import script_command  # noqa: E402

REPEATS = 3


def repeated(project: Path, active: bool, next_step: str) -> bool:
    """029 #8: whether this is past `REPEATS` blocks in a row with no step started; a stop the hook did not
    cause, or a new `Next`, starts the count again."""
    path = project / "loc" / "state" / "director-stop.json"
    try:
        seen = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    count = seen.get("count", 0) + 1 if active and seen.get("next") == next_step else 1
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"next": next_step, "count": count}), encoding="utf-8")
    except OSError:
        return False
    return count > REPEATS


def decide(project: Path, section: list, active: bool = False):
    """(new section, reason to block or None)."""
    info = fields(section)
    state = info.get("State", "")
    running = started(section)
    stop = script_command("scripts/course.py")
    if state.startswith("stopping"):
        reason = state.partition("—")[2].strip() or "limit"
        if not STEP.search(running):
            return close(project, section, reason), None
        return section, None if active else (
            f"The course is stopping ({reason}) and {running} still goes on. Finish it, run `{stop} done`, start nothing "
            f'new, give the stop report, then run `{stop} stop --reason "{reason}"`.')
    if state != "open" or not STEPS.match(info.get("Steps", "")):
        return section, None
    limit = None if running else reached(section)
    work = {} if running else director_work.status(project)
    if limit == "step cap" and work.get("resume"):
        limit = None  # going on with a paused plan after its answer is no new step
    if limit:
        return set_field(section, "State", f"stopping — {limit}"), (
            f"The course reached its {limit}. Finish no new task. Give the stop report (Done / Skipped / Left, "
            f'and the command to resume), then run `{stop} stop --reason "{limit}"`.')
    left = director_work.unfinished(project)
    waits = active and any("(active)" in line for line in left)  # another session's quick: `wait` runs in the background
    if waits:
        left = [line for line in left if "(active)" not in line]
    going_on = director_work.numbers(running)
    ours = [line for line in left if not director_work.numbers(line.split(" ", 1)[0]) & going_on]
    if active and (running or waits) and not ours:
        return section, None
    if not running and not ours and not work["runnable"] and work["waiting"]:
        if not work["present"]:
            return section, None
        return section, (
            f"The director's course in loc/PRD.md is open and only questions are left. Ask them now, each from its file, "
            f"with one blocking prompt: {', '.join(work['present'])}. Right before it run "
            f"`{script_command('scripts/director_work.py')} asked --question <NNN>` for each. Then the course waits for the "
            "answers; never stop it for them.")
    return section, (
        f"The director's course in loc/PRD.md is open ({info['Steps']} steps done). Next: {running or info.get('Next') or OPEN}. "
        + (f"Before any other work: {'; '.join(ours)}. " if ours else "") +
        "Carry on with loc-director: write each next step with course.py next before starting it, and never ask "
        "the user whether to continue. Stop only by the skill's stop rules, with course.py stop.")


def main() -> int:
    try:
        hook_input = json.load(sys.stdin)
    except (ValueError, OSError):
        hook_input = {}
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or hook_input.get("cwd") or os.getcwd())
    path = project / "loc" / "PRD.md"
    try:
        before, section, after = split(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return 0
    if section is None:
        return 0
    try:
        new, reason = decide(project, section, hook_input.get("stop_hook_active") is True)
    except ValueError:  # a course the hook cannot read switches it off
        return 0
    if new != section:
        path.write_text(join(before, new, after), encoding="utf-8")
    if reason and fields(new).get("State", "") == "open" and repeated(
            project, hook_input.get("stop_hook_active") is True, fields(new).get("Next", "")):
        return 0
    if reason:
        print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
