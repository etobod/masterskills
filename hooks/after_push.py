#!/usr/bin/env python3
"""PostToolUse hook: after a successful `git push`, check CI once.

When the `Bash` or `PowerShell` command was a plain `git push ...` and the
project has GitHub Actions workflows (`.github/workflows/*.yml` or `*.yaml`),
adds one instruction to the context: run `gh run list` once for the pushed
commit (branch and sha, so an older run is never taken for it), hand each failed
run to `leftover.py --ci-run`, which reads its log and makes a `stuck` inbox file
only for a failure no open file has, and do not wait for a run in progress. A commit has
one run per workflow, so all of them are listed. When
`loc/state/` exists it also writes `loc/state/ci-check.json` (branch, sha): a
final result of every run deletes it, a queued or running one leaves it, and the
next session start asks for the same check (`session_start.py`), for one day: a
push that never got a run is not asked about for ever.

PostToolUse runs only after a tool call that succeeded, so a rejected push
adds nothing. Without workflows, on a detached HEAD or for any other command
the hook prints nothing.

Reads the hook input JSON from stdin. Always exits 0.
"""

import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plugin_commands import plain, script_command  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
BRANCH = re.compile(r"[A-Za-z0-9._/-]+")
SHA = re.compile(r"[0-9a-f]{40}")
KEEP = 24 * 3600  # seconds a check waits for its result


def branch(project: Path) -> str:
    try:
        result = subprocess.run(["git", "symbolic-ref", "--short", "-q", "HEAD"], cwd=project,
                                capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    name = result.stdout.strip()
    if result.returncode != 0 or not BRANCH.fullmatch(name) or name.startswith("-"):
        return ""
    return name


def has_workflows(project: Path) -> bool:
    workflows = project / ".github" / "workflows"
    return any(workflows.glob("*.yml")) or any(workflows.glob("*.yaml"))


def head(project: Path) -> str:
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=project, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    sha = result.stdout.strip()
    return sha if result.returncode == 0 and SHA.fullmatch(sha) else ""


def context(name: str, sha: str, pending: bool) -> str:
    """The one CI check; `pending`: `loc/state/ci-check.json` records it until a final result."""
    keep = ("- Every run `completed`, whatever its conclusion, or `gh` cannot be used: run "
            "`rm loc/state/ci-check.json` alone in the Bash tool. A run not `completed`, or none yet, leaves the "
            "file: the next session start checks again.\n"
            if pending else "")
    return (
        "## CI after push\n"
        f"A push of `{name}` ({sha[:7]}) went to a project that runs GitHub Actions. Check CI once, "
        "with this command alone in the Bash tool:\n\n"
        f"gh run list --branch {name} --commit {sha} --limit 20 --json databaseId,workflowName,status,conclusion,url\n\n"
        "It lists one run per workflow; read them all.\n"
        "- Any `conclusion` of `failure`, `timed_out` or `startup_failure` → for each such run, alone in the "
        "Bash tool:\n"
        f'  `{script_command("scripts/leftover.py")} --ci-run <databaseId>`\n'
        "  It reads the run's log and compares each failing test with the open inbox files. `file` is null: every "
        "failure is already known; one sentence naming the files of `known`, no new file. Otherwise one sentence "
        "with `file` and its new tests. An `error`: say it in one sentence; the log is `gh run view <databaseId> "
        "--log-failed`.\n"
        "- Otherwise a run not `completed`, or no run yet → one sentence to the user; do not wait or poll.\n"
        "- All `completed`, none failed → one sentence with the result.\n"
        f"{keep}"
        "- `gh` missing, not logged in or no access → say so in one sentence; no inbox file."
    )


def record(project: Path, name: str, sha: str) -> bool:
    state = project / "loc" / "state"
    if not state.is_dir():
        return False
    try:
        (state / "ci-check.json").write_text(json.dumps({"branch": name, "sha": sha}) + "\n", encoding="utf-8")
    except OSError:
        return False
    return True


def pending(project: Path) -> str:
    """The check a session start repeats while `loc/state/ci-check.json` exists; "" when none or older than a day."""
    path = project / "loc" / "state" / "ci-check.json"
    try:
        if time.time() - path.stat().st_mtime > KEEP:
            path.unlink()
            return ""
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if not isinstance(data, dict):
        return ""
    name, sha = str(data.get("branch") or ""), str(data.get("sha") or "")
    if not (BRANCH.fullmatch(name) and not name.startswith("-") and SHA.fullmatch(sha)):
        return ""
    return context(name, sha, True)


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    command = (data.get("tool_input") or {}).get("command", "").strip()
    if data.get("tool_name") not in ("Bash", "PowerShell") or not command or not plain(command):
        return 0
    try:
        words = shlex.split(command)
    except ValueError:
        return 0
    if words[:2] != ["git", "push"]:
        return 0
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    if not has_workflows(project):
        return 0
    name, sha = branch(project), head(project)
    if name and sha:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": context(name, sha, record(project, name, sha)),
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
