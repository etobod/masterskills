#!/usr/bin/env python3
"""Make a diagram permanent ("keep it"): its files and its topic, all or nothing.

    diagram_keep.py --slug <slug> --topic "<topic>" [--project <dir>]

Moves `loc/diagrams/tmp/<slug>.md`, and `<slug>.html` when there is one, to `loc/diagrams/` and adds
`- <topic>: `loc/diagrams/<slug>.md`` to `## Diagrams` of `CLAUDE.md`; a missing section is added at the end.
A diagram already kept, or a topic already named, is left as it is, so a second run changes nothing.
Another diagram already kept under that name is refused.

Prints JSON {"ok", "changed", "files", "left"?} or {"ok": false, "error"}; `left` names a copy in `tmp/`
that could not be deleted, which the next run removes. Exit 0 when kept, 2 when nothing was kept.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from document_update import WriteFailed, beside, write_all  # noqa: E402

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SECTION = "## Diagrams"


def section(lines: list):
    """(first line after the heading, line after the last one with text) of the section, or None.
    A heading in a fenced block or in a comment is content."""
    start = last = None
    fence = comment = False
    for number, line in enumerate(lines):
        hidden = fence or comment
        if not comment and line.lstrip().startswith("```"):
            fence = not fence
        elif not fence:
            comment = "<!--" in line.rpartition("-->")[2] or (comment and "-->" not in line)
        if not hidden and re.match(r"##? ", line):
            if start is not None:
                break
            if line.rstrip() == SECTION:
                start = last = number + 1
        elif start is not None and line.strip():
            last = number + 1
    return None if start is None else (start, last)


def with_topic(text: str, slug: str, topic: str) -> str:
    newline = "\r\n" if "\r\n" in text else "\n"
    lines, target = text.split(newline), f"loc/diagrams/{slug}.md"
    entry = f"- {topic}: `{target}`"
    found = section(lines)
    if not found:
        return text.rstrip() + newline * 2 + SECTION + newline + entry + newline
    named = [line.strip().lstrip("-* ").casefold() for line in lines[found[0]:found[1]]]
    if any(line == topic.casefold() or f"`{target}`" in line for line in named):
        return text
    return newline.join(lines[:found[1]] + [entry] + lines[found[1]:])


def move(project: Path, sources: list) -> list:
    """Delete the copies in `tmp/`; returns the ones that could not be."""
    left = []
    for path in sources:
        try:
            path.unlink()
        except OSError:
            left.append(path.relative_to(project).as_posix())
    return left


def keep(project: Path, slug: str, topic: str) -> dict:
    topic = " ".join(topic.split())
    if not SLUG.fullmatch(slug):
        return {"ok": False, "error": "--slug is the file's name without .md: small letters, digits and single hyphens"}
    if not topic or "<!--" in topic or "-->" in topic:
        return {"ok": False, "error": "--topic is a few plain words"}
    kept, claude = project / "loc" / "diagrams", project / "CLAUDE.md"
    try:
        contents, sources = {}, []
        for name in (f"{slug}.md", f"{slug}.html"):
            source, target = kept / "tmp" / name, kept / name
            if source.is_file():
                content = source.read_bytes()
                if target.exists() and target.read_bytes() != content:
                    return {"ok": False, "error": f"another diagram is already there: loc/diagrams/{name}"}
                contents[target] = content
                sources.append(source)
        if kept / f"{slug}.md" not in contents and not (kept / f"{slug}.md").is_file():
            return {"ok": False, "error": f"no diagram loc/diagrams/tmp/{slug}.md"}
        contents[claude] = with_topic(claude.read_bytes().decode("utf-8"), slug, topic).encode("utf-8")
        written = write_all(contents, project)
    except WriteFailed as error:
        for path in contents:  # the diagram is still in tmp/: nothing to recover from the prepared copies
            beside(path, ".new").unlink(missing_ok=True)
        return {"ok": False, "error": error.result["recover"] or str(error), "changed": error.result["changed"]}
    except (OSError, UnicodeDecodeError) as error:
        return {"ok": False, "error": f"nothing changed: {error}"}
    left = move(project, sources)
    files = [f"loc/diagrams/{name}" for name in (f"{slug}.md", f"{slug}.html") if (kept / name).is_file()]
    return {"ok": True, "changed": bool(written or sources), "files": files, **({"left": left} if left else {})}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    parser.add_argument("--slug", required=True, help="the diagram's file name without .md")
    parser.add_argument("--topic", required=True, help='the topic, e.g. "saving an entry"')
    args = parser.parse_args()
    result = keep(args.project.resolve(), args.slug, args.topic)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
