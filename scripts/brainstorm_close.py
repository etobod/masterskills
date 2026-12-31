#!/usr/bin/env python3
"""Mark a brainstorm's decisions as planned and close it once nothing is left.

`--covers B-01,B-03` appends `→ plan <NNN>` to each named decision of
`## Decisions`. A struck-through decision (`~~B-02 …~~`) does not count; one
marked `→ moved to …` (taken into the project by loc-init) is handled. When every
current decision is planned or moved and `## Open` holds nothing but the
template's placeholder, the status becomes `closed — planned in plan <NNN>, …`,
`## Resolution` names the plans and the file moves to `loc/inbox/done/`.
Otherwise it stays the active brainstorm and the JSON lists the decisions still unplanned.

`## Not planned` is history: never counted, never changed. An item of `## Open` an older version marked
`(put off)` moves there whole, its marker now `(not planned)`.

A decision the brainstorm does not have is an error (exit 2): nothing is written.

Usage: brainstorm_close.py --brainstorm <NNN> --plan <NNN> --covers B-01,B-03 [--project <dir>]
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

DECISION = re.compile(r"^- (~~)?(B-\d{2,})\b")
PLANNED = re.compile(r"→ plan (\d{3,})")
EMPTY = re.compile(r"<!--.*?-->|^\s*<[^\n]*>\s*$", re.S | re.M)


PUT_OFF = re.compile(r"\(put off\b([^)]*)\)", re.I)
ITEM = re.compile(r"[-*] |\d+\. |### |<!--")


def find(project: Path, number: str):
    for path in sorted((project / "loc" / "inbox").glob(f"{number}-*brainstorm-*.md")):
        return path
    return None


def section(lines: list, name: str) -> tuple:
    """Start and end line index of `## <name>`'s body."""
    start = next((i + 1 for i, line in enumerate(lines) if line.strip() == f"## {name}"), None)
    if start is None:
        return None, None
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return start, end


def items_of(body: list) -> list:
    """The entries of a section, each with its indented lines, sub-items and the blank lines after it."""
    items = []
    for line in body:
        after_blank = bool(items) and not items[-1][-1].strip()
        if not items or ITEM.match(line) or (line.strip() and not line[0].isspace() and after_blank):
            items.append([])
        items[-1].append(line)
    return items


def move_put_off(text: str) -> str:
    """Move every `(put off)` entry of `## Open` to `## Not planned`, unchanged but for the marker."""
    end_of_line = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(end_of_line)
    start, end = section(lines, "Open")
    if start is None:
        return text
    items = items_of(lines[start:end])
    moved = [item for item in items if PUT_OFF.search("\n".join(item))]
    if not moved:
        return text
    history = []
    for item in moved:
        while not item[-1].strip():
            item = item[:-1]
        history += [PUT_OFF.sub(r"(not planned\1)", line) for line in item]
    left = [line for item in items if item not in moved for line in item]
    while left and not left[-1].strip():
        left.pop()
    lines[start:end] = [*left, ""]
    start, end = section(lines, "Not planned")
    if start is None:
        at = section(lines, "Resolution")[0]
        at = at - 1 if at is not None else len(lines)
        lines[at:at] = ["## Not planned", *history, ""]
    else:
        body = lines[start:end]
        while body and not body[-1].strip():
            body.pop()
        if not EMPTY.sub("", "\n".join(body)).strip():
            body = [line for line in body if line.startswith("<!--")]
        lines[start:end] = [*body, *history, ""]
    return end_of_line.join(lines)


def close(project: Path, brainstorm: str, plan: str, covers: list) -> tuple:
    path = find(project, brainstorm)
    if not path:
        return 2, {"ok": False, "error": f"no open brainstorm {brainstorm} in loc/inbox/"}
    text = move_put_off(path.read_bytes().decode("utf-8"))
    end_of_line = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(end_of_line)
    start, end = section(lines, "Decisions")
    if start is None:
        return 2, {"ok": False, "error": f"{path.name} has no ## Decisions"}
    current = {}
    for index in range(start, end):
        match = DECISION.match(lines[index])
        if match and not match.group(1):
            current[match.group(2)] = index
    unknown = [name for name in covers if name not in current]
    if unknown:
        return 2, {"ok": False, "error": f"not a current decision of {path.name}: {', '.join(unknown)}"}
    for name in covers:
        index = current[name]
        if f"→ plan {plan}" not in lines[index]:
            lines[index] = lines[index].rstrip() + f" → plan {plan}"
    unplanned = [name for name, index in current.items()
                 if not PLANNED.search(lines[index]) and "→ moved to" not in lines[index]]
    open_start, open_end = section(lines, "Open")
    still_open = open_start is not None and bool(EMPTY.sub("", "\n".join(lines[open_start:open_end])).strip())
    closed = not unplanned and not still_open
    if closed:
        plans = list(dict.fromkeys(number for index in current.values() for number in PLANNED.findall(lines[index])))
        names = ", ".join(f"plan {number}" for number in plans) or f"plan {plan}"
        head = next(i for i, line in enumerate(lines) if line.startswith("## "))
        lines[:head] = [re.sub(r"^\*\*Status:\*\*.*$", f"**Status:** closed — planned in {names}", line)
                        for line in lines[:head] if not line.startswith("<!-- open while discussed")]
        res_start, res_end = section(lines, "Resolution")
        if res_start is not None and not EMPTY.sub("", "\n".join(lines[res_start:res_end])).strip():
            lines[res_start:res_end] = [f"Planned in {names}.", ""]
    path.write_bytes(end_of_line.join(lines).encode("utf-8"))
    result = {"ok": True, "brainstorm": path.relative_to(project).as_posix(), "closed": closed,
              "unplanned": unplanned, "open_items": still_open}
    if closed:
        done = project / "loc" / "inbox" / "done" / path.name
        done.parent.mkdir(parents=True, exist_ok=True)
        path.replace(done)
        result["brainstorm"] = done.relative_to(project).as_posix()
    return 0, result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--brainstorm", required=True, help="the brainstorm's number, e.g. 004")
    parser.add_argument("--plan", required=True, help="the plan's number, e.g. 087")
    parser.add_argument("--covers", required=True, help="decisions the plan covers, e.g. B-01,B-03")
    parser.add_argument("--project", type=Path,
                        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    args = parser.parse_args()
    covers = [name.strip() for name in args.covers.split(",") if name.strip()]
    code, result = close(args.project, args.brainstorm.zfill(3), args.plan.zfill(3), covers)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
