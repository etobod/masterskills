#!/usr/bin/env python3
"""Find history in `loc/PRD.md`: lines that say what a decision replaced or extended, or what
holds only until a plan, instead of what holds now.

`loc/PRD.md` holds only what is current: a changed decision is rewritten in full under its own
number, and a state between plans belongs to the plan (`skills/loc-planning/references/prd.md`).
Only references to a decision (`D-NN`) or a plan count, since "replaces" is also an ordinary
word; HTML comments (the template's examples) are left out.

    prd_lint.py [--project <dir>]

Prints JSON {"ok", "hits": [{"line", "text"}]}; exit 1 when a line is found.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

OWN_ID = re.compile(r"^\s*[-*]?\s*\**D-\d+\**:?")
OTHER_DECISION = re.compile(r"\bD-\d+\b")
HISTORY = re.compile(r"\b(replac\w*|extend\w*|supersed\w*|amend\w*|partly|partially|formerly|still (holds|applies))\b", re.I)
PARTIAL = re.compile(r"\b(partly|partially)\s+(replaced|changed|superseded|dropped)\b|→\s*replaced", re.I)
INTERIM = re.compile(
    r"\b(until|till|before|after)\s+(the\s+)?(plan\s+\d+|(first|second|third|fourth|next|last)\s+plan)\b", re.I)
COMMENT = re.compile(r"<!--.*?-->", re.S)


def hits(text: str) -> list:
    text = COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text.replace("\r\n", "\n"))
    return [{"line": number, "text": line.strip()}
            for number, line in enumerate(text.split("\n"), 1)
            if history(line) or INTERIM.search(line)]


def history(line: str) -> bool:
    """A word of change next to another decision's number (a line's own `D-NN:` does not count)."""
    rest = OWN_ID.sub("", line, count=1)
    return bool(PARTIAL.search(line) or (HISTORY.search(rest) and OTHER_DECISION.search(rest)))


def check(project: Path) -> list:
    path = project / "loc" / "PRD.md"
    return hits(path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    found = check(parser.parse_args().project.resolve())
    print(json.dumps({"ok": not found, "hits": found}, indent=2, ensure_ascii=False))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
