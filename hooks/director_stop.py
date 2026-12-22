#!/usr/bin/env python3
"""Stop hook: keep the director going while its course is open.

Reads loc/PRD.md `## Course` (`scripts/course.py`). While `**State:** open` and
neither the time limit (`until <time>`, checked here, not by the model) nor the
step cap is reached, it blocks the end of the turn, naming the next step. Steps
are counted by `course.py next` when a plan starts, not here, so waiting costs none;
the cap is reached once the last counted plan is done (`done` resets `Next`). When this
hook already made the model go on (`stop_hook_active`) and it stops again, the
turn ends only while `Next` names a started step: it is waiting, e.g. for a background
agent that resumes it. With no step started it blocks again, at most `REPEATS` times in a
row with the same `Next` (counted in `loc/state/director-stop.json`). The time limit waits
for a plan still running, as the cap does. A reached limit sets `stopping — <reason>` and blocks once more
for the stop report; the next stop closes the course. Without a PRD, a course,
or an open one, it prints nothing: the turn ends as usual.

Reads the hook input JSON from stdin. Always exits 0.
"""

import datetime
import json
import os
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "scripts"))

from course import OPEN, PLAN, STEPS, TIME, UNTIL, fields, join, now, set_field, split  # noqa: E402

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


def decide(section: list, active: bool = False):
    """(new section, reason to block or None)."""
    info = fields(section)
    state = info.get("State", "")
    if state.startswith("stopping"):
        reason = state.partition("—")[2].strip() or "limit"
        return set_field(section, "State", f"closed {now()} — {reason}"), None
    steps = STEPS.match(info.get("Steps", ""))
    if state != "open" or not steps:
        return section, None
    done, cap = int(steps[1]), int(steps[2])
    until = UNTIL.match(info.get("Limit", ""))
    limit = None
    running = info.get("Next", "") and not info["Next"].startswith(OPEN)
    if until and datetime.datetime.now() >= datetime.datetime.strptime(until[1], TIME) and not running:
        # 029 #1: a running task, planning included, is finished first.
        limit = "time limit"
    elif done > cap or (done >= cap and not PLAN.search(info.get("Next", ""))):
        # `next` counts a plan when it starts: the cap is reached once no plan is running.
        limit = "step cap"
    if limit:
        stop = script_command("scripts/course.py")
        return set_field(section, "State", f"stopping — {limit}"), (
            f"The course reached its {limit}. Finish no new task. Give the stop report (Done / Skipped / Left, "
            f'and the command to resume), then run `{stop} stop --reason "{limit}"`.')
    if active and info.get("Next", "") and not info.get("Next", "").startswith(OPEN):
        return section, None
    next_step = info.get("Next", "") or OPEN
    return section, (
        f"The director's course in loc/PRD.md is open ({done} of {cap} plans executed). Next: {next_step}. "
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
        new, reason = decide(section, hook_input.get("stop_hook_active") is True)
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
