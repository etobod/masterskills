#!/usr/bin/env python3
"""Commit what a plan or a `loc-debug` run changed, once, at its end. Never pushes.

The files are those changed between the plan's first snapshot
(`milestones[0].start` in the state file) and the working tree now, `loc/`
left out. Work the user had uncommitted before the plan and the plan did not
touch stays uncommitted. A file both the user and the plan changed is
committed whole. Git hooks run as usual; a commit they reject is an error.

A new top-level directory git tracks nothing in (e.g. `data/` written by a
manual check) is never committed by default: the run stops until each such
directory is named with `--add <dir>` (the plan's own work) or `--leave <dir>`
(left on disk, uncommitted, listed in `left`).

    commit_plan.py --state loc/state/018.json --message "feat(export): add CSV export"
    commit_plan.py --state loc/state/018.json --message "feat(kb): sources" --add src --leave data
    commit_plan.py --state loc/state/018.json --skip "CLAUDE.md: the user commits"
    commit_plan.py --state loc/state/018.json --message "feat(export): add CSV export" --unmet "AC-03,AC-05"

    commit_plan.py --quick 031 --message "fix(export): keep the last row"

`--quick`, after `quick_debug.py close`: the same for one `loc-debug` run, from the snapshot its quick took at the
start (`**Start:**`); refused when the user declined the commit or the quick is not finished.

    commit_plan.py --state loc/state/018.json --message "NOT APPROVED: feat(export): add CSV export"
                   --unmet "AC-03" --hot loc/inbox/019-U-user-plan-018.md

`--unmet` names the acceptance criteria the plan closed without meeting: the commit's
body gets the line `Unmet: AC-03, AC-05`, so `git log` shows them. After loc-qa's NOT APPROVED
(`passed` false in the state's `qa` gate) the subject starts with `NOT APPROVED: `, and only then;
`--hot`, once per file, names the inbox files that hold what is unresolved: `Hot files: …` in the body.
Such a commit is a checkpoint on the working branch, never a release.

Records `commit` in the state file (`**Commit:**` in a quick): the new hash (HEAD, with "already": true, when
the plan's changes were committed during the plan), "none" when the plan changed
no file outside `loc/`, "skipped: <reason>", or, for a plan, "failed: <reason>" when a hook refused the
commit or git failed. A failed commit is never tried again: the plan stays closed, its changes uncommitted.

Prints JSON {"ok", "commit", "files", "left"} or {"ok": false, "error"}, with "uncommitted" (the plan's
changed files, null when git could not list them) when no commit could be made.
Exit 0 on success, 1 for a rejected message or an undecided new directory, 2 when git or the state file fails.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from snapshot import git, snapshot  # noqa: E402

CONVENTIONAL = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([\w./-]+\))?!?: \S")
NOT_APPROVED = "NOT APPROVED: "
HOT = re.compile(r"^loc/inbox/\d{3,}-[^/]+\.md$")
AI_MENTION = re.compile(r"co-authored-by|\bclaude\b|anthropic|\bai\b|\bllms?\b|generated (by|with)|chatgpt|openai|"
                        r"\bcopilot\b|\bgpt-?\d", re.IGNORECASE)
AI_FILES = re.compile(r"\bCLAUDE(\.local)?\.md\b|(?<!\w)\.claude\b")


def ai_mention(message: str) -> str:
    """The words of the message that mention AI, or ""; the names CLAUDE.md and .claude are files."""
    found = AI_MENTION.search(AI_FILES.sub("", message))
    return found.group(0) if found else ""


def load_quick(path: Path) -> dict:
    """What a closed quick says, in the shape of a state file."""
    head = dict(re.findall(r"(?m)^\*\*(Start|Commit|Status):\*\*[ \t]*(.*)$", path.read_text(encoding="utf-8")))
    if not head.get("Status", "").startswith(("done", "abandoned")):
        raise ValueError(f"{path.name} is not closed yet (quick_debug.py close)")
    if head.get("Commit") != "yes":
        raise ValueError(f"{path.name}: **Commit:** {head.get('Commit')}: no commit")
    start = head.get("Start", "none")
    return {"milestones": [{"start": None if start == "none" else start}]}


def record(state_path: Path, data: dict, value: str) -> None:
    data["commit"] = value
    if state_path.suffix == ".md":
        text = re.sub(r"(?m)^\*\*Commit:\*\*.*$", lambda _: f"**Commit:** {value}", state_path.read_text(encoding="utf-8"), count=1)
        state_path.write_bytes(text.encode("utf-8"))
        return
    state_path.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def message_problem(message: str, hot: list, data: dict, project: Path) -> str:
    """Why the commit may not be made with this message and these hot files, or ""."""
    if not CONVENTIONAL.match(message.removeprefix(NOT_APPROVED)):
        return ("the message must follow Conventional Commits, e.g. 'feat(export): add CSV export', "
                f"after NOT APPROVED '{NOT_APPROVED}feat(export): add CSV export'")
    if ai_mention(message):
        return "the message must not mention AI, a model or Co-authored-by"
    gates = data.get("gates")
    qa = gates.get("qa") if isinstance(gates, dict) else None
    passed = qa.get("passed") if isinstance(qa, dict) else None
    if passed is False and not message.startswith(NOT_APPROVED):
        return f"loc-qa's verdict is NOT APPROVED: the subject must start with '{NOT_APPROVED}'"
    if passed is True and message.startswith(NOT_APPROVED):
        return f"loc-qa's verdict is APPROVED: the subject must not start with '{NOT_APPROVED}'"
    wrong = [path for path in hot if not HOT.match(path) or not (project / path).is_file()]
    return f"--hot: no open inbox file {', '.join(wrong)}" if wrong else ""


def new_directories(files: list, project: Path) -> dict:
    """Top-level directory -> its changed files, for each directory git tracks no file in yet."""
    found = {}
    for name in files:
        top = name.split("/", 1)[0]
        if "/" in name and (top in found or not git(["ls-files", "--", top], project)):
            found.setdefault(top, []).append(name)
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path,
                        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    whose = parser.add_mutually_exclusive_group(required=True)
    whose.add_argument("--state", type=Path, help="state file, e.g. loc/state/018.json")
    whose.add_argument("--quick", metavar="NNN", help="the number of a closed quick of loc-debug")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--message", help="Conventional Commits message in English")
    group.add_argument("--skip", help="why the plan is not committed (the project's CLAUDE.md says so)")
    parser.add_argument("--add", action="append", default=[], metavar="DIR",
                        help="a new directory that is the plan's own work: commit it")
    parser.add_argument("--leave", action="append", default=[], metavar="DIR",
                        help="a new directory the plan did not make, e.g. manual-check data: do not commit it")
    parser.add_argument("--unmet", default="", metavar="AC-NN,...",
                        help="acceptance criteria not met: the commit body says 'Unmet: AC-03, AC-05'")
    parser.add_argument("--hot", action="append", default=[], metavar="FILE",
                        help="an open loc/inbox/ file with unresolved work, once per file: the body says 'Hot files: …'")
    args = parser.parse_args()

    project = args.project.resolve()
    try:
        if args.quick:
            found = [path for folder in ("inbox", "inbox/done") for path in (project / "loc" / folder).glob(f"{args.quick}-quick-*.md")]
            if not found:
                raise ValueError(f"no quick {args.quick} in loc/inbox/ or loc/inbox/done/")
            state_path = found[0]
            data = load_quick(state_path)
        else:
            state_path = args.state if args.state.is_absolute() else project / args.state
            data = json.loads(state_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        print(json.dumps({"ok": False, "error": f"{'quick' if args.quick else 'state file'}: {error}"}))
        return 2

    if args.skip is not None:
        if not args.skip.strip():
            print(json.dumps({"ok": False, "error": "--skip needs a reason"}))
            return 1
        record(state_path, data, f"skipped: {args.skip.strip()}")
        print(json.dumps({"ok": True, "commit": data["commit"], "files": []}))
        return 0

    message = args.message.strip()
    if problem := message_problem(message, args.hot, data, project):
        print(json.dumps({"ok": False, "error": problem}))
        return 1

    start = (data.get("milestones") or [{}])[0].get("start")
    if not start:
        print(json.dumps({"ok": False, "error": "no snapshot from the start is recorded (milestones[0].start, or **Start:** in a quick)"}))
        return 2
    files, committing = None, []
    try:
        # --no-renames: a renamed file lists its old path too, so its deletion is committed.
        files = git(["diff", "--name-only", "--no-renames", start, snapshot(project), "--", ".", ":!loc"],
                    project).splitlines()
        # A file untracked at the start and gone now (renamed or deleted) has nothing to commit.
        # Paths go to git on stdin or are filtered here: a big plan exceeds the command line limit.
        tracked = set(git(["ls-files"], project).splitlines()) if files else set()
        files = [name for name in files if name in tracked or (project / name).exists()]
        if str(data.get("commit")).startswith("failed: "):
            print(json.dumps({"ok": False, "error": f"{data['commit']} (recorded before, never tried again)",
                              "uncommitted": files}, indent=2))
            return 2
        new = new_directories(files, project)
        leave = {name.strip("/\\") for name in args.leave}
        undecided = sorted(set(new) - leave - {name.strip("/\\") for name in args.add})
        if undecided:
            listed = ", ".join(f"{name}/ ({len(new[name])} files)" for name in undecided)
            print(json.dumps({"ok": False, "error": (
                f"new directories git tracks nothing in: {listed}. Run again with --add <dir> for the plan's "
                "own work, --leave <dir> for files the plan did not make (e.g. data from a manual check)")}))
            return 1
        left = [name for top in sorted(new) if top in leave for name in new[top]]
        files = [name for name in files if name not in left]
        if not files:
            record(state_path, data, "none")
            print(json.dumps({"ok": True, "commit": "none", "files": [], "left": left}))
            return 0
        pathspec = "\n".join(files) + "\n"
        git(["add", "-A", "--pathspec-from-file=-"], project, stdin=pathspec)
        if not set(git(["diff", "--cached", "--name-only", "--no-renames"], project).splitlines()) & set(files):
            # Already committed during the plan (e.g. by the user): record that commit, not "none".
            commit = git(["rev-parse", "HEAD"], project)
            record(state_path, data, commit)
            print(json.dumps({"ok": True, "commit": commit, "files": [], "left": left, "already": True}))
            return 0
        unmet = [name.strip() for name in args.unmet.split(",") if name.strip()]
        body = ["-m", "Unmet: " + ", ".join(unmet)] if unmet else []
        body += ["-m", "Hot files: " + ", ".join(args.hot)] if args.hot else []
        committing = ["commit", "-q", "-m", message, *body, "--pathspec-from-file=-"]
        git(committing, project, stdin=pathspec)
        commit = git(["rev-parse", "HEAD"], project)
    except (RuntimeError, OSError) as error:
        # One line, without the long command: the state file and the report quote it.
        text = str(error).replace(" ".join(committing), "commit") if committing else str(error)
        reason = " ".join(text.split())[:500]
        if args.state:
            record(state_path, data, f"failed: {reason}")
        print(json.dumps({"ok": False, "error": reason, "uncommitted": files}, indent=2))
        return 2
    record(state_path, data, commit)
    print(json.dumps({"ok": True, "commit": commit, "files": files, "left": left}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
