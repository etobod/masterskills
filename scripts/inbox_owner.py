#!/usr/bin/env python3
"""Hand an open inbox file to the user, or back, by renaming it.

A file that waits for the user carries `U` right after its number
(`091-U-brainstorm-x.md`); without it the file is the director's work. The name is
the only record of whose it is, so the file is found by its number alone and
renamed in `loc/inbox/`:

    inbox_owner.py --number 091 --director   091-U-brainstorm-x.md -> 091-brainstorm-x.md   (approved)
    inbox_owner.py --number 091 --user       091-brainstorm-x.md -> 091-U-brainstorm-x.md   (open again)

Prints JSON `{"old", "new", "changed"}` (paths relative to the project). Exits 1
when no open file, or more than one, has that number; when `--user` is given for anything
but a brainstorm (questions and a plan's `user` file have `U` from the start, no other type
waits for the user), or while another brainstorm is the active one (`next_number.py`;
one made with `--separate` stands beside it); and when a brainstorm goes to
`--director` (it is approved) with a decision that does not say where the code fact it
rests on was read (`fact_problems` of `frame_draft.py`).
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from brainstorm_close import move_put_off
from frame_draft import FACT_HELP, fact_problems
from inbox_summary import answered
from next_number import active_brainstorms, stands_apart

NAME = re.compile(r"^(\d{3,})-(?:U-)?(.+)$")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--project",
        type=Path,
        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()),
        help="project root (default: $CLAUDE_PROJECT_DIR, then the current directory)",
    )
    parser.add_argument("--number", required=True, help="the file's number, e.g. 091")
    owner = parser.add_mutually_exclusive_group(required=True)
    owner.add_argument("--user", action="store_true", help="a brainstorm waits for the user again: add U")
    owner.add_argument("--director", action="store_true", help="the file is the director's work: drop U")
    args = parser.parse_args()

    if not args.number.isdigit():
        parser.error("--number takes digits, e.g. 091")
    inbox = args.project.resolve() / "loc" / "inbox"
    number = f"{int(args.number):03d}"
    found = sorted(inbox.glob(f"{number}-*.md")) if inbox.is_dir() else []
    if len(found) != 1:
        problem = "no open file" if not found else f"{len(found)} open files"
        print(json.dumps({"error": f"{problem} with number {number} in loc/inbox/"}))
        return 1
    old = found[0]
    rest = NAME.match(old.name).group(2)
    if args.user:
        if not rest.startswith("brainstorm-"):
            print(json.dumps({"error": f"{old.name}: only a brainstorm goes back to the user; what waits for them is "
                                       "a question file (next_number.py --type question) or the plan's user file "
                                       "(leftover.py)"}))
            return 1
        active = active_brainstorms(args.project.resolve())
        target = inbox / Path(active[-1]).name if active else old
        if target != old and not stands_apart(old) and not stands_apart(target):
            print(json.dumps({"error": f"{active[-1]} is the active brainstorm: the new decision goes there"}))
            return 1
    if args.director and rest.startswith(("question-", "user-")):
        if not answered(old.read_text(encoding="utf-8", errors="replace")):
            print(json.dumps({"error": f"{old.name}: no answer under ## Resolution; record the user's answer before "
                                       "handing it to the director"}))
            return 1
    if args.director and rest.startswith("brainstorm-"):
        facts = fact_problems(args.project.resolve(), old.read_text(encoding="utf-8", errors="replace"))
        if facts:
            print(json.dumps({"error": f"{'; '.join(facts)}. {FACT_HELP}"}, ensure_ascii=False))
            return 1
        before = old.read_bytes().decode("utf-8", errors="surrogateescape")
        if (after := move_put_off(before)) != before:
            old.write_bytes(after.encode("utf-8", errors="surrogateescape"))
    new = inbox / (f"{number}-U-{rest}" if args.user else f"{number}-{rest}")
    if new != old:
        old.rename(new)
    print(json.dumps({"old": f"loc/inbox/{old.name}", "new": f"loc/inbox/{new.name}", "changed": new != old}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
