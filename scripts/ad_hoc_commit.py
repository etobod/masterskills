#!/usr/bin/env python3
"""The commit the user asks for outside a plan: every current change, in one commit.

Usage: ad_hoc_commit.py --message "<type(scope): summary>"

Takes everything git sees, wherever it runs in the repository: staged, unstaged, new and deleted files.
Nothing can be chosen or left out, and no state file is read or written: the commit of a plan or a quick is
`commit_plan.py`. The message follows Conventional Commits and never mentions AI, as there. A commit that a
hook or git refuses is not tried again: its changes stay staged.

Prints JSON {"ok", "commit", "files"} ("commit": "none" when nothing changed) or {"ok": false, "error"}, with
"uncommitted" (what is still not committed) and, when the commit was made but left changes behind, "commit".
Exit 0 on success, 1 for a rejected message or unresolved conflicts (nothing was changed), 2 when git fails.
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from commit_plan import CONVENTIONAL, ai_mention  # noqa: E402
from snapshot import git  # noqa: E402


def names(args: list, project: Path) -> list:
    """File names git lists, unquoted whatever they hold."""
    return [name for name in git([*args, "-z"], project).split("\0") if name]


def refuse(code: int, error: str, **more) -> int:
    print(json.dumps({"ok": False, "error": " ".join(error.split())[:500], **more}, indent=2))
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--project", type=Path,
                        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    parser.add_argument("--message", required=True, help="Conventional Commits message in English")
    args = parser.parse_args()

    message = args.message.strip()
    if not CONVENTIONAL.match(message):
        return refuse(1, "the message must follow Conventional Commits, e.g. 'feat(export): add CSV export'")
    if found := ai_mention(message):
        return refuse(1, f"the message must not mention AI, a model or Co-authored-by: {found}")

    files = None
    try:
        top = Path(git(["rev-parse", "--show-toplevel"], args.project.resolve()).strip())
        conflicts = names(["diff", "--name-only", "--diff-filter=U"], top)
        if conflicts:
            return refuse(1, f"unresolved conflicts in {', '.join(conflicts)}: resolve them first")
        git(["add", "-A"], top)
        # --no-renames: a renamed file lists its old path too.
        files = names(["diff", "--cached", "--name-only", "--no-renames"], top)
        if not files:
            print(json.dumps({"ok": True, "commit": "none", "files": []}))
            return 0
        git(["commit", "-q", "-m", message], top)
        commit = git(["rev-parse", "HEAD"], top).strip()
        left = [entry[3:] for entry in names(["status", "--porcelain", "--no-renames", "--untracked-files=all"], top)]
    except (RuntimeError, OSError) as error:
        return refuse(2, str(error).replace(message, "<message>"), uncommitted=files)
    if left:
        return refuse(2, "the commit was made, but changes are left (a git hook made them, or a nested repository)",
                      commit=commit, uncommitted=left)
    print(json.dumps({"ok": True, "commit": commit, "files": files}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
