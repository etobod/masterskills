#!/usr/bin/env python3
"""List what the project has waiting: open inbox files and plan state files.

Open files are `loc/inbox/*.md` (never `loc/inbox/done/`), named `NNN-[U-]<type>-<desc>.md`; `U` marks a file
that waits for the user, and those come first. The manual checks sheet `NNN-U-checks.html` of an older run is listed too,
with its `<title>`.
State files are `loc/state/*.json` of runs not yet done, newest first. A
project without `loc/inbox/` gives an empty list, not an error.

Prints JSON to stdout:
    {"project": ..., "has_inbox": bool,
     "inbox": [{"path", "number", "type", "user", "title", "template", "hidden"}], "state": [path, ...]}

`template` is true when the file still holds its template's first placeholder; `hidden` for a brainstorm
`loc-planning` made from the user's words.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

NAME = re.compile(r"^(\d{3,})-(?:(U)-)?([a-z]+)[-.]")
HTML_TITLE = re.compile(r"<title>\s*\d+\s*[—-]+\s*(.*?)\s*</title>", re.S)
TITLE = re.compile(r"^#\s+\d+\s*[—-]+\s*(.+?)\s*$")
SOURCE = re.compile(r"(?m)^\*\*Source:\*\*[ \t]*(.*)$")
HIDDEN = re.compile(r"(?m)^\*\*Hidden:\*\*")
COMMENT = re.compile(r"<!--.*?-->", re.S)
EMPTY_ANSWER = re.compile(r"^\s*<[^\n]*>\s*$", re.M)
PLACEHOLDER = re.compile(r"^<(?!!--)[^\n]*>$", re.M)  # a template comment is no placeholder
TEMPLATES = Path(__file__).resolve().parent.parent / "templates" / "loc" / "inbox"


def answered(text: str) -> bool:
    """Whether `## Resolution` holds an answer, not only comments or a template placeholder."""
    lines, section = [], None
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        elif section == "Resolution":
            lines.append(line)
    body = COMMENT.sub("", "\n".join(lines))
    return bool(EMPTY_ANSWER.sub("", body).strip())


def is_template(path: Path, kind: str) -> bool:
    """The file still holds the first placeholder of its type's template: nobody filled it in. The one under
    `## Resolution` stays in every open file; `user` and `stuck` have no other, so they are never empty."""
    try:
        template = (TEMPLATES / f"{kind}.md").read_text(encoding="utf-8")
        first = PLACEHOLDER.search(template.split("\n## Resolution", 1)[0])
        return bool(first) and first.group(0) in path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False


def read_title(path: Path) -> str:
    if path.suffix == ".html":
        try:
            match = HTML_TITLE.search(path.read_text(encoding="utf-8"))
            return match.group(1) if match else ""
        except (OSError, UnicodeDecodeError):
            return ""
    try:
        with path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    match = TITLE.match(line)
                    return match.group(1) if match else line.lstrip("# ").strip()
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def is_hidden(path: Path) -> bool:
    """A brainstorm `loc-planning` made from the user's words; it is never the active one."""
    try:
        return bool(HIDDEN.search(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError):
        return False


def open_prd_questions(project: Path) -> list:
    """Unanswered `question` files (never `loc/inbox/done/`) whose title starts `PRD:`.

    Each is `{"path": <relative path>, "source": <its **Source:** value, "" when none>}`: while one is open,
    plans would be made and judged against stale guidelines.
    """
    found = []
    for path in sorted((project / "loc" / "inbox").glob("*.md")):
        match = NAME.match(path.name)
        if not match or match.group(3) != "question" or not read_title(path).startswith("PRD:"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text = ""
        if answered(text):
            continue
        source = SOURCE.search(text)
        found.append({"path": path.relative_to(project).as_posix(),
                      "source": source.group(1).strip() if source else ""})
    return found


def finished(path: Path) -> bool:
    """A state file whose run ended stays as a record; it is not active."""
    try:
        return json.loads(path.read_text(encoding="utf-8-sig")).get("phase") == "done"
    except (OSError, ValueError, AttributeError):
        return False


def summarize(project: Path) -> dict:
    inbox_dir = project / "loc" / "inbox"
    inbox = []
    if inbox_dir.is_dir():
        for path in sorted([*inbox_dir.glob("*.md"), *inbox_dir.glob("*-checks.html")]):
            match = NAME.match(path.name)
            waiting = False
            of_quick = None
            if match and match.group(3) == "question":
                source = SOURCE.search(path.read_text(encoding="utf-8", errors="replace"))
                found = re.match(r"quick (\d{3,})", source.group(1).strip()) if source else None
                of_quick = found.group(1) if found else None
            if match and not match.group(2) and match.group(3) in ("question", "user"):
                try:
                    waiting = not answered(path.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError):
                    waiting = True
            inbox.append({
                "path": path.relative_to(project).as_posix(),
                "number": match.group(1) if match else None,
                "type": match.group(3) if match else None,
                # U always waits; a legacy non-U question/user waits until its Resolution is filled.
                "user": bool(match and (match.group(2) or waiting)),
                "title": read_title(path),
                "template": bool(match) and is_template(path, match.group(3)),
                "hidden": bool(match) and match.group(3) == "brainstorm" and is_hidden(path),
                "quick": of_quick,  # the loc-debug run that asks it
            })
        inbox.sort(key=lambda item: not item["user"])

    state_dir = project / "loc" / "state"
    state = []
    if state_dir.is_dir():
        files = sorted(state_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        state = [p.relative_to(project).as_posix() for p in files if p.stem[:3].isdigit() and not finished(p)]

    return {
        "project": project.as_posix(),
        "has_inbox": inbox_dir.is_dir(),
        "inbox": inbox,
        "state": state,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--project",
        type=Path,
        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()),
        help="project root (default: $CLAUDE_PROJECT_DIR, then the current directory)",
    )
    args = parser.parse_args()
    print(json.dumps(summarize(args.project.resolve()), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
