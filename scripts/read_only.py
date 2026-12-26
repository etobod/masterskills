#!/usr/bin/env python3
"""Sections of a project's instruction file that no agent may change.

A `## ` section of `CLAUDE.md` (or `AGENTS.md`) with the words
`READ-ONLY FOR AI` in it belongs to the user: it is never reworded, reordered
or removed. `write_guard.py` and `frame_draft.py` ask here.
"""

import re

MARK = "READ-ONLY FOR AI"
FILES = {"claude.md", "agents.md"}


def sections(text: str) -> list:
    """The read-only sections of `text`, whole, from their `## ` heading to the next `# ` or `## `."""
    found, current, fence = [], None, False
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        elif not fence and re.match(r"##? ", line):
            found.append([])
            current = found[-1]
        if current is not None:
            current.append(line.rstrip())
    return [block for block in ("\n".join(lines).strip() for lines in found)
            if block.startswith("## ") and MARK in block]


def changed(old: str, new: str) -> list:
    """The headings of the read-only sections of `old` that `new` does not hold word for word."""
    kept = sections(new)
    return [block.split("\n")[0] for block in sections(old) if block not in kept]
