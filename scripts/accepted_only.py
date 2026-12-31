"""Whether a prepared document holds nothing but what was accepted (`document_update.py apply --accepted`).

The drafts file holds each new text on its own lines, exactly as it will stand, perhaps after a label
(`2. new: - A name is never empty.`) and before `Basis:`. An added line of the document must be such a text,
whole: line breaks may differ, a part of a sentence is not enough. Headings and comments of the plugin's own
templates need no acceptance. An old line may go only once `loc/state/prd-review.md` holds it.
"""
import re
from collections import Counter
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
REVIEW = "loc/state/prd-review.md"
COMMENT = re.compile(r"<!--.*?-->", re.S)
WHOLE_PLACEHOLDER = re.compile(r"^(?:[-*]\s+|\d+\.\s+|\|\s*)?<[^>]*>[.|\s]*$")
QUESTION = "<you tell me>"
FENCE = re.compile(r"^\s*(```|~~~)")
ITEM = re.compile(r"^(?:[-*+]\s|\d+[.)]\s|#|\||>|\*\*)")
LABEL = re.compile(r"^\(?(?:\*\*)?(?:old|new|basis|old text|new text|old wording|new wording)(?:\*\*)?:(?:\*\*)?$", re.I)


def lines_of(text: str) -> list:
    """The content lines, comments left out, spaces made one."""
    return [" ".join(line.split()) for line in COMMENT.sub("", text).splitlines() if line.strip()]


def template_lines() -> set:
    return {line for name in ("loc/PRD.md", "CLAUDE.md")
            for line in lines_of((TEMPLATES / name).read_text(encoding="utf-8"))}


def pieces(drafts: str) -> list:
    """The drafts' words, each as (word, may a text start here, does a text end here)."""
    words, breaks = [], set()  # `breaks`: positions between two texts
    fresh = True
    for line in COMMENT.sub("", drafts).splitlines():
        line = line.strip()
        if not line or FENCE.match(line):
            fresh = True
            continue
        if fresh or ITEM.match(line) or LABEL.match(line.split()[0]) or line.lower().startswith(("new text", "old text", "new wording", "old wording")):
            breaks.add(len(words))
        for n, word in enumerate(line.split()):
            if n and LABEL.match(word):
                breaks.add(len(words))
            words.append(word)
            if LABEL.match(word) or (n == 0 and re.match(r"^(?:\d+[.)]|>)$", word)):
                breaks.add(len(words))
        fresh = False
    breaks.add(len(words))
    return [words, breaks]


def held(text: str, words: list, breaks: set) -> bool:
    """`text` is one whole text, or whole texts one after another, of the drafts."""
    wanted = text.split()
    return any(start in breaks and start + len(wanted) in breaks and words[start:start + len(wanted)] == wanted
               for start, word in enumerate(words) if word == wanted[0])


def problems(project: Path, before: str, after: str, drafts: Path) -> list:
    if not drafts.is_file():
        return [f"{drafts.relative_to(project).as_posix()}: no such file, so nothing in it was accepted"]
    words, breaks = pieces(drafts.read_text(encoding="utf-8-sig"))
    template, old, new = template_lines(), lines_of(before), lines_of(after)
    spare, found = Counter(old), []
    added = []  # runs of added lines that follow each other
    run = []
    for line in new:
        if spare[line] > 0:
            spare[line] -= 1
        elif line not in template:
            run.append(line)
            continue
        if run:
            added.append(run)
        run = []
    added += [run] if run else []
    for lines in added:
        at = 0
        while at < len(lines):
            if QUESTION in lines[at] or WHOLE_PLACEHOLDER.match(lines[at]):
                found.append(f"a question or placeholder is no content: {lines[at]}")
                at += 1
                continue
            end = next((end for end in range(len(lines), at, -1) if held(" ".join(lines[at:end]), words, breaks)), None)
            if end is None:
                found.append(f"not in the accepted drafts, take it out or have it accepted: {lines[at]}")
            at = end or at + 1
    review = project / REVIEW
    kept = " ".join(lines_of(review.read_text(encoding="utf-8-sig"))) if review.is_file() else ""
    left = Counter(new)
    for line in old:
        if left[line] > 0:
            left[line] -= 1
        elif line not in template and not WHOLE_PLACEHOLDER.match(line) and line not in kept:
            found.append(f"an old line goes away, copy it into {REVIEW} first: {line}")
    return found


def filled_changed(before: str, after: str) -> list:
    """The sections that had content and no longer hold the same."""
    from init_project import bodies_of
    old, new = bodies_of(before), bodies_of(after)
    changed = [f"## {name}" for name, body in old.items() if body and body != new.get(name)]
    top = [lines_of(re.split(r"(?m)^(?=## )", text)[0]) for text in (before, after)]
    return (["above the first section"] if top[0] != top[1] else []) + changed
