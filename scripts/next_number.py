#!/usr/bin/env python3
"""Give the next inbox number, and optionally create the inbox file from its template.

The number is max(NNN in `loc/inbox/` and `loc/inbox/done/`) + 1, zero-padded to three
digits; an empty inbox gives `001`. Never count files by hand: counting gives
repeated numbers once files move to `loc/inbox/done/`.

A file that waits for the user carries `U` after its number: `question` (one per question),
`brainstorm` and `user` (one per plan), no other type.

With `--type` and `--title` (and `--slug`, else made from the title) the file
`loc/inbox/NNN-[U-]<type>-<slug>.md` is
created from `templates/loc/inbox/<type>.md`, with the number, title, source and the
current time filled in. An existing file is never overwritten. `--what`, `--why` and
`--when` fill the sections of a `deferred` file in the same step, so it is never
left as the empty template; for a type without that section they are an error.

One brainstorm is active at a time, open or approved, until everything in it is planned and it is closed: while
`loc/inbox/` holds one, `--type brainstorm` creates nothing, names it in `path` and exits 1. `--separate "<words>"`,
only when the user asked for a separate file: the new one keeps their words in its Source.

`--hidden` makes the brainstorm `loc-planning` writes from a text or a talk: approved from the start, without
`U`, never the active one, whatever other brainstorm is open. While an earlier hidden one is not planned yet
it is named instead (that planning run was cut: go on with it); `--new-matter` when this is another matter.

Prints JSON to stdout:
    {"number": "006", "now": "2026-01-15 14:30"}
    {"number": "006", "now": ..., "path": "loc/inbox/006-plan-csv-export.md", "created": true}
"""

import argparse
import datetime
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from inbox_summary import is_hidden, read_title  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = PLUGIN_ROOT / "templates" / "loc" / "inbox"
TYPES = ["brainstorm", "plan", "question", "deferred", "review", "stuck", "user", "quick"]
USER_TYPES = {"question", "brainstorm", "user"}  # always wait for the user when created
NUMBER = re.compile(r"^(\d{3,})-")
BRAINSTORM = re.compile(r"^\d{3,}-(?:U-)?brainstorm-")
STATUS = re.compile(r"^\*\*Status:\*\*\s*(.*)$", re.M)
SEPARATE = re.compile(r"^\*\*Separate from:\*\*", re.M)
SECTIONS = {"what": "What was deferred", "why": "Why not now", "when": "When to return"}


def fill(text: str, heading: str, value: str):
    """Replace the placeholder line under `## heading`; None when the template has no such section."""
    pattern = re.compile(rf"^(## {re.escape(heading)}\n)<[^\n]*>$", re.M)
    if not pattern.search(text):
        return None
    return pattern.sub(lambda m: m.group(1) + value.strip(), text, count=1)


def next_number(project: Path) -> str:
    numbers = [
        int(match.group(1))
        for folder in (project / "loc" / "inbox", project / "loc" / "inbox" / "done")
        if folder.is_dir()
        for path in folder.iterdir()
        if (match := NUMBER.match(path.name))
    ]
    return f"{max(numbers, default=0) + 1:03d}"


def status_of(path: Path) -> str:
    """The first word of the status; "open" when it cannot be read, so such a file stays active."""
    status = STATUS.search(path.read_text(encoding="utf-8", errors="replace"))
    word = re.match(r"approved|closed", status.group(1).lower()) if status else None
    return word.group(0) if word else "open"


def active_brainstorms(project: Path, hidden: bool = False) -> list[str]:
    """The ones not closed yet (or loc-planning's hidden ones); the last is where a new decision goes: an open one
    before an approved one, the newest first."""
    inbox = project / "loc" / "inbox"
    found = [path for path in inbox.glob("*.md") if BRAINSTORM.match(path.name) and is_hidden(path) == hidden
             and (hidden or status_of(path) != "closed")]
    found.sort(key=lambda path: (not hidden and status_of(path) == "open", int(NUMBER.match(path.name).group(1))))
    return [path.relative_to(project).as_posix() for path in found]


def stands_apart(path: Path) -> bool:
    """Made with `--separate`: beside it another brainstorm may be active."""
    return bool(SEPARATE.search(path.read_text(encoding="utf-8", errors="replace")))


def slugify(text: str) -> str:
    text = text.replace("\u0142", "l").replace("\u0141", "L")  # NFKD leaves the Polish l-stroke
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50].rstrip("-")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--project",
        type=Path,
        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()),
        help="project root (default: $CLAUDE_PROJECT_DIR, then the current directory)",
    )
    parser.add_argument("--type", choices=TYPES, help="create a file of this type")
    parser.add_argument("--slug", help="short description for the file name")
    parser.add_argument("--title", help="title for the file header")
    parser.add_argument("--source", default="conversation", help="where it came from (Source)")
    parser.add_argument("--by", help="who created the file (Created by), or for a question who weighed its options "
                        "(Recommended by), e.g. 'loc-orchestrate', 'architect (Triage)'")
    parser.add_argument("--hidden", action="store_true",
                        help="the brainstorm loc-planning makes from the user's words: approved, never the active one")
    parser.add_argument("--new-matter", action="store_true",
                        help="with --hidden: the unplanned hidden brainstorm is about something else")
    parser.add_argument("--separate", metavar="WORDS",
                        help="a brainstorm beside the active one, only when the user asked for it: their own words")
    for option, heading in SECTIONS.items():
        parser.add_argument(f"--{option}", help=f"text of the '{heading}' section")
    args = parser.parse_args()

    project = args.project.resolve()
    number = next_number(project)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    result = {"number": number, "now": now}

    if args.type:
        if not args.title:
            parser.error("--type needs --title")
        if not (args.by and args.by.strip()):
            parser.error("--type needs --by: who created the file, or who recommends for a question")
        if (args.hidden and args.type != "brainstorm") or (args.new_matter and not args.hidden):
            parser.error("--hidden: only for a brainstorm; --new-matter only with --hidden")
        if args.hidden and not args.new_matter and (waiting := active_brainstorms(project, hidden=True)):
            print(json.dumps({"path": waiting[-1], "title": read_title(project / waiting[-1]), "waiting": waiting,
                              "created": False, "error": "unplanned hidden brainstorm",
                              "message": "The same matter: plan this file, its planning was cut. Another matter: "
                                         "run the command again with --new-matter."}))
            return 1
        if args.separate is not None and (args.type != "brainstorm" or args.hidden or not args.separate.strip()):
            parser.error("--separate: the user's own words asking for a separate brainstorm; not with --hidden")
        if args.type == "brainstorm" and not args.hidden and args.separate is None and (
                active := active_brainstorms(project)):
            print(json.dumps({"path": active[-1], "active": active, "created": False, "error": "active brainstorm",
                              "message": "Continue it, also when the topic changed: a new topic is a `### ` heading under its "
                                         "`## Notes`. It stays the active one until everything in it is planned."}))
            return 1
        slug = slugify(args.slug or args.title)
        if not slug:
            parser.error(f"{'--slug' if args.slug else '--title'} has no usable characters for the file name; "
                         "give --slug in ASCII")
        marker = "U-" if args.type in USER_TYPES and not args.hidden else ""
        rel = f"loc/inbox/{number}-{marker}{args.type}-{slug}.md"
        path = project / rel
        if path.exists():
            print(json.dumps({**result, "path": rel, "created": False, "error": "exists"}))
            return 1
        text = (TEMPLATES / f"{args.type}.md").read_text(encoding="utf-8")
        source = " ".join(args.separate.splitlines()) if args.separate else args.source
        others = [NUMBER.match(Path(name).name).group(1) for name in active_brainstorms(project)] if args.separate else []
        if others:
            text = text.replace("**Source:** {SOURCE}\n", f"**Source:** {{SOURCE}}\n**Separate from:** {', '.join(others)}\n", 1)
        values = {"NNN": number, "TITLE": args.title, "DATE": now, "SOURCE": source, "BY": (args.by or "").strip()}
        text = re.sub(r"\{(NNN|TITLE|DATE|SOURCE|BY)\}", lambda match: values[match.group(1)], text)  # in one pass: a value stays as given
        for option, heading in SECTIONS.items():
            value = getattr(args, option)
            if value:
                text = fill(text, heading, value)
                if text is None:
                    parser.error(f"--{option}: a {args.type} file has no '## {heading}' section")
        if args.hidden:
            text = text.replace("**Status:** open\n", f"**Status:** approved {now[:10]}\n"
                                "**Hidden:** made by loc-planning from the user's words; never the active brainstorm\n", 1)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        result.update(path=rel, created=True)

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
