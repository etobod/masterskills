#!/usr/bin/env python3
"""Keep the changes one planning run makes to `loc/PRD.md` and `CLAUDE.md` in copies until they are checked.

    frame_draft.py start    --key <NNN>                    copy both files (again: bring the copies up to date)
    frame_draft.py check    --key <NNN>                    list the changes, refuse one without a valid basis
    frame_draft.py reviewed --key <NNN> --by architect|judge
    frame_draft.py apply    --key <NNN> --plan <NNN> [<NNN>…]   write both real files, or neither
    frame_draft.py discard  --key <NNN>                    drop the copies (no plan came of it, none waits for an answer)

`<key>` is the inbox number of the planning run's input. The copies are `loc/state/draft-<key>/PRD.draft.md`
and `CLAUDE.draft.md`; never `CLAUDE.md`, which Claude Code would load as instructions. The planner edits the
copies; `check` compares them with the files they were taken from, point by point (a list item with the lines
under it, a paragraph, a code block; order, comments and template placeholders do not count), and writes
`changes.md` there: each change with its old and new wording and a `Basis:` line, the only lines to edit by hand.

A basis is what the user accepted: a decision `B-NN` of the approved input brainstorm, or the number of an
answered `question` about the input. The number of a `review`, `deferred`, `stuck`, `user` or reworked `plan` input
(`019 #2`: its second finding) and a decision marked `(assumption)` are weaker: neither changes `Goal`, `Core
idea`, `Scenarios` or `Priorities`, and an assumption removes nothing.

`apply` needs a clean `check`, the architect's and then the judge's review of exactly these changes, a plan
that passed its gate and no waiting question. It moves the old wording into the first plan's `## PRD fragment`. A failed write is told whole (document_update.py): what still holds
the new text, what was put back, the files kept and how to recover.

Two keys need no plan gate, only both reviews:
- the number of an answered `question` about a decision whose facts changed. `apply --plan <NNN>` names the running
  plan the question is about (it keeps its gate and gets the old wording); a question about no plan: no `--plan`,
  and the question file keeps the old wording.
- the number of an open `quick`, for loc-debug: the basis is `user: "<words>"`, word for word from its `## Report`; no
  `--plan`, and the quick keeps the old wording. (`debug-<bug>` with `loc/tmp/debug-<bug>.md`: a run of an older version.)

Prints JSON with `ok`; exit 0 when `ok`, 1 when refused, 2 on a wrong call.
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_plan  # noqa: E402
import document_update  # noqa: E402
import prd_lint  # noqa: E402
import read_only  # noqa: E402
from document_update import WriteFailed, write_all  # noqa: E402
from inbox_summary import NAME, SOURCE, answered, open_prd_questions  # noqa: E402

FILES = {"loc/PRD.md": "PRD", "CLAUDE.md": "CLAUDE"}
CHANGES, REVIEW = "changes.md", "review.json"
OWN = [f"{stem}.{kind}.md" for stem in FILES.values() for kind in ("draft", "before")] + [CHANGES, REVIEW]
ORDERED = {"Goal", "Core idea", "Scenarios", "Priorities"}  # of loc/PRD.md: the order of their points counts
GUARDED = ORDERED | {"Decisions"}  # of loc/PRD.md: only on the user's own word
HEADER = "(top of the file)"
FENCE = re.compile(r"^\s*(```|~~~)")
ITEM = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
PLACEHOLDER = re.compile(r"^<[^<>\n/!][^<>\n]*>$")
COMMENT = re.compile(r"<!--.*?-->", re.S)
DECISION_ID = re.compile(r"^\W*(D-\d{2,})\b")
B_DECISION = re.compile(r"^- (?P<struck>~~)?(?P<id>B-\d{2,})\b(?P<rest>.*)$")
ASSUMPTION = re.compile(r"^\s*\(assumption\)")
QUOTE = re.compile(r"[Tt]he user: [\"\u201e\u201c\u00ab][^\"\u201d\u00bb]*\w")
ENTRY = re.compile(r"^### \d+\. (?P<file>\S+) `(?P<section>.*)` — (?P<kind>added|changed|removed)$")
BASIS = re.compile(r"\b(B-\d{2,})\b|(?<![\w-])(\d{3,})(?!\w)(?:\s*#(\d+))?")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
DEBUG = re.compile(r"debug-[\w-]+")
REPORTED = re.compile(r"""^user: ["\u201e\u201c](?P<words>.+)["\u201d]\s*$""")
ANY_NUMBER = re.compile(r"(?<![\w-])(\d{3,})-(?:U-)?[a-z]+-")


# ---- files

def read(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except FileNotFoundError:
        return ""


def styled(text: str, like: Path) -> bytes:
    """`text` with the BOM and line ends of the file it replaces."""
    raw = like.read_bytes() if like.is_file() else b""
    if raw.count(b"\r\n") * 2 > raw.count(b"\n"):
        text = text.replace("\n", "\r\n")
    return (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + text.encode("utf-8")


def draft_dir(project: Path, key: str) -> Path:
    return project / "loc" / "state" / f"draft-{key}"


def debug_note(project: Path, key: str):
    """The file of a loc-debug run: the quick `key`, or the note of an older run; None for any other input."""
    if DEBUG.fullmatch(key):
        return project / "loc" / "tmp" / f"{key}.md"
    path = inbox_file(project, key)
    return path if path and kind_of(path) == "quick" else None


def reported(note: Path) -> str:
    """The user's words in it: a quick holds them quoted under `## Report`, beside the agent's own notes."""
    text = read(note)
    if kind_of(note) != "quick":
        return text
    report = check_plan.sections_of(text).get("Report", [])
    return "\n".join(line[1:] for line in report if line.startswith(">"))


def drop(folder: Path) -> None:
    """Only what this script made; anything else keeps the directory."""
    for name in OWN:
        (folder / name).unlink(missing_ok=True)
    try:
        folder.rmdir()
    except OSError:
        pass


def inbox_file(project: Path, number: str):
    return next((path for folder in ("inbox", "inbox/done")
                 for path in sorted((project / "loc" / folder).glob(f"{number}-*.md"))), None)


def kind_of(path: Path) -> str:
    match = NAME.match(path.name)
    return match.group(3) if match else ""


def ownership_problem(path: Path):
    """Why an answered active input is not consumable yet; historical done names stay readable."""
    match = NAME.match(path.name)
    if path.parent.name != "inbox" or not match or not match.group(2) or kind_of(path) not in ("question", "user"):
        return None
    return (f"{path.name} is answered but still carries U: remove U with `scripts/inbox_owner.py --number "
            f"{match.group(1)} --director` so its ownership is clear")


# ---- sections and points

def chunks(text: str) -> dict:
    """`## ` heading line (numbered when repeated) -> its text with the heading; the lines above are HEADER."""
    result, name, fenced = {HEADER: []}, HEADER, False
    for line in text.split("\n"):
        if FENCE.match(line):
            fenced = not fenced
        if line.startswith("## ") and not fenced:
            name, count = line.strip(), 1
            while name in result:
                count += 1
                name = f"{line.strip()} ({count})"
            result[name] = []
        result[name].append(line)
    return {name: "\n".join(lines) for name, lines in result.items()}


def same(a: str, b: str) -> bool:
    return a.rstrip() == b.rstrip()


def rebase(before: str, draft: str, real: str) -> tuple:
    """The draft with the sections others changed meanwhile, and the sections both changed. In those the
    draft's text stays, so the difference shows up as a change that needs a basis."""
    old, mine, now = chunks(before), chunks(draft), chunks(real)
    conflicts, result = [], {}
    for name, text in mine.items():
        if name in old and same(text, old[name]):
            if name in now:
                result[name] = now[name]
            continue
        if not same(now.get(name, ""), old.get(name, "")) and not same(now.get(name, ""), text):
            conflicts.append(name)
        result[name] = text
    for name, text in now.items():
        if name in mine:
            continue
        if name in old:
            if not same(text, old[name]):  # dropped here, changed there
                conflicts.append(name)
            continue
        order, position = list(now), 0
        for earlier in reversed(order[:order.index(name)]):
            if earlier in result:
                position = list(result).index(earlier) + 1
                break
        items = list(result.items())
        items.insert(position, (name, text))
        result = dict(items)
    parts = list(result.values())
    return "\n".join(part.rstrip("\n") + ("\n" if i < len(parts) - 1 else "") for i, part in enumerate(parts)
                     ).strip("\n") + "\n", conflicts


def points(text: str) -> dict:
    """Section path -> its points as written. A point is a list item with what is under it, a paragraph or a
    whole code block; the heading itself is a point of kind heading (its text)."""
    kept, fenced, buffer = [], False, []

    def flush():
        kept.extend(COMMENT.sub("", "\n".join(buffer)).split("\n"))
        buffer.clear()

    for line in text.split("\n"):  # comments go, but never what a code block shows
        fence = bool(FENCE.match(line))
        if fence and not fenced:
            flush()
        (kept if fenced or fence else buffer).append(line)
        if fence:
            fenced = not fenced
    flush()

    result, path, current, fenced, blank = {(HEADER,): []}, (HEADER,), None, False, False
    for line in kept:
        fence = bool(FENCE.match(line))
        if fenced or (fence and current is not None and line[:1].isspace()):
            current.append(line)
            fenced = fenced != fence
            if not fenced and not ITEM.match(current[0]):
                current = None
            continue
        if fence:
            current, fenced, blank = [line], True, False
            result[path].append(current)
            continue
        heading = re.match(r"^(#{1,6})\s+\S", line)
        if heading and len(heading.group(1)) > 1:
            level = len(heading.group(1))
            parents = tuple(p for p in path if p != HEADER and len(p) - len(p.lstrip("#")) < level)
            path = parents + (line.strip(),)
            result.setdefault(path, [])
            current = None
            continue
        if not line.strip():
            blank = True
            continue
        if PLACEHOLDER.match(line.strip()):
            continue
        indented = line[:1].isspace()
        in_item = current is not None and ITEM.match(current[0])
        if current is None or (ITEM.match(line) and not indented) or (blank and not (indented and in_item)):
            current = [line]
            result[path].append(current)
        else:
            current.append(line)
        blank = False
    return {" / ".join(path): ["\n".join(lines) for lines in found] for path, found in result.items()}


def plain(point: str) -> str:
    return " ".join(ITEM.sub("", point.strip()).split())


def exact(point: str) -> str:
    """The point as it is compared: line breaks and spaces count only where a code block shows them."""
    if not any(FENCE.match(line) for line in point.split("\n")):
        return plain(point)
    return ITEM.sub("", "\n".join(line.rstrip() for line in point.strip("\n").split("\n")))


def related(old: str, new: str) -> float:
    """How surely the new point is the old one rewritten: the same `D-NN`, else how alike they are."""
    a, b = DECISION_ID.match(plain(old)), DECISION_ID.match(plain(new))
    if a or b:
        return 2.0 if a and b and a.group(1) == b.group(1) else 0.0
    return difflib.SequenceMatcher(None, plain(old), plain(new), autojunk=False).ratio()


def has_order(name: str, section: str, found: list) -> bool:
    """Whether the order of the section's points says something: a guideline or a numbered list."""
    return in_sections(name, section, ORDERED) or any(re.match(r"\d", point) for point in found)


def changes_of(name: str, before: str, draft: str) -> list:
    old, new = points(before), points(draft)
    found = []
    for section in dict.fromkeys([*old, *new]):
        gone, come = old.get(section, []), new.get(section, [])
        paired = {}  # position in the old section -> position in the new one
        for i, point in enumerate(gone):
            match = next((j for j, p in enumerate(come) if j not in paired.values() and exact(p) == exact(point)), None)
            if match is not None:
                paired[i] = match
        unchanged = set(paired)
        pairs = sorted(((related(a, b), i, j) for i, a in enumerate(gone) if i not in unchanged
                        for j, b in enumerate(come) if j not in paired.values()), reverse=True)
        for ratio, i, j in pairs:
            if ratio >= 0.5 and i not in paired and j not in paired.values():
                paired[i] = j
        entries = [("changed", point, come[paired[i]]) if i in paired else ("removed", point, "")
                   for i, point in enumerate(gone) if i not in unchanged]
        entries += [("added", "", point) for j, point in enumerate(come) if j not in paired.values()]
        order = [paired[i] for i in sorted(paired)]
        if order != sorted(order) and has_order(name, section, gone):
            entries.append(("changed", "\n".join(gone[i] for i in sorted(paired)),
                            "\n".join(come[j] for j in sorted(order))))
        if not entries and (section in old) != (section in new):  # a section with nothing in it
            kind = "added" if section in new else "removed"
            heading = section.split(" / ")[-1]
            nested = any(other.startswith(section + " / ") for other in [*old, *new])
            if not nested:
                entries = [(kind, heading if kind == "removed" else "", heading if kind == "added" else "")]
        found += [{"file": name, "section": section, "kind": kind, "old": a, "new": b} for kind, a, b in entries]
    return found


# ---- changes.md

def quoted(text: str) -> str:
    return "\n".join(f"> {line}".rstrip() for line in text.split("\n"))


def render(key: str, entries: list) -> str:
    out = [f"# Changes to loc/PRD.md and CLAUDE.md, planning {key}", "",
           "Written by `frame_draft.py check` from the two drafts. Edit only the `Basis:` lines.", ""]
    for number, entry in enumerate(entries, 1):
        out.append(f"### {number}. {entry['file']} `{entry['section']}` — {entry['kind']}")
        for label in ("old", "new"):
            if entry[label]:
                out += [f"{label.capitalize()}:", quoted(entry[label])]
        out += [f"Basis: {entry['basis']}", ""]
    if not entries:
        out.append("No changes.")
    return "\n".join(out).rstrip() + "\n"


def parse(text: str) -> list:
    entries, side = [], None
    for line in text.split("\n"):
        match = ENTRY.match(line)
        if match:
            entries.append({**match.groupdict(), "old": [], "new": [], "basis": "?"})
        elif entries and line in ("Old:", "New:"):
            side = line[:3].lower()
        elif entries and side and line.startswith(">"):
            entries[-1][side].append(line[2:])
        elif entries and line.startswith("Basis:"):
            entries[-1]["basis"] = line[6:].strip() or "?"
            side = None
    for entry in entries:
        entry["old"], entry["new"] = "\n".join(entry["old"]), "\n".join(entry["new"])
    return entries


def is_same_entry(entry: dict, earlier: dict) -> bool:
    if any(entry[field] != earlier[field] for field in ("file", "section", "kind")):
        return False
    if exact(entry["old"]) != exact(earlier["old"]):
        return False
    return exact(entry["new"]) == exact(earlier["new"]) or related(entry["new"], earlier["new"]) >= 0.5


def current_entries(folder: Path) -> list:
    entries = [entry for name, stem in FILES.items()
               for entry in changes_of(name, read(folder / f"{stem}.before.md"), read(folder / f"{stem}.draft.md"))]
    earlier = parse(read(folder / CHANGES))
    for entry in entries:
        match = next((e for e in earlier if is_same_entry(entry, e) and exact(e["new"]) == exact(entry["new"])),
                     None) or next((e for e in earlier if is_same_entry(entry, e)), None)
        entry["basis"] = match["basis"] if match else "?"
        if match:
            earlier.remove(match)
    return entries


def fingerprint(entries: list) -> str:
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode("utf-8")).hexdigest()


# ---- the basis

def decisions(text: str) -> dict:
    """The current decisions of a brainstorm: `B-NN` -> True when it is only an assumption."""
    found = {}
    for line in check_plan.sections_of(text).get("Decisions", []):
        match = B_DECISION.match(line)
        if match and not match.group("struck"):
            found[match.group("id")] = bool(ASSUMPTION.match(match.group("rest")))
    return found


def hidden_problems(text: str) -> list:
    """What a hidden brainstorm lacks: it stands for the user's consent, so it must hold their words."""
    problems = []
    sections = check_plan.sections_of(text)
    lines = [m for line in sections.get("Decisions", []) if (m := B_DECISION.match(line)) and not m.group("struck")]
    if not lines or all(ASSUMPTION.match(m.group("rest")) for m in lines):
        problems.append("no decision in the user's words under ## Decisions")
    for match in lines:
        if not ASSUMPTION.match(match.group("rest")) and not QUOTE.search(match.group("rest")):
            problems.append(f"{match.group('id')} neither quotes the user (The user: \"…\") nor is marked (assumption)")
    if not any(re.match(r"^- AC-\d{2,} \(B-\d{2,}[^)]*\): [^<\s]", line)
               for line in sections.get("Acceptance criteria", [])):
        problems.append("no `- AC-01 (B-01): …` under ## Acceptance criteria")
    return problems


CODE_FACT = re.compile(r"\(code:\s*((?:`[^`]*`|[^()`])+)\)")
PLACE = re.compile(r"^(?P<path>.+?):(?P<first>\d+)(?:-(?P<last>\d+))?$")
SETTLED = re.compile(r"→ (?:plan \d{3,}|moved to )")  # nothing left to plan


def place_problem(project: Path, place: str):
    """Why a `file:line` cannot have been read in the project as it is now, or None."""
    match = PLACE.match(place)
    if not match:
        return f"`{place}` is no file:line"
    path = project / match["path"]
    if not path.is_file():
        return f"`{place}`: no such file"
    first, last = int(match["first"]), int(match["last"] or match["first"])
    if not 1 <= first <= last <= len(path.read_bytes().splitlines()):
        return f"`{place}`: the file has no such lines"
    return None


def fact_problems(project: Path, text: str) -> list:
    """The decisions of a brainstorm still to be planned that do not say where the code fact they rest on was
    read: each ends with `(code: `src/app.py:12`)`, or `(code: none)` when it rests on no code."""
    blocks = []
    for line in check_plan.sections_of(COMMENT.sub("", text)).get("Decisions", []):
        if match := B_DECISION.match(line):
            blocks.append([match, line])
        elif blocks and line[:1].isspace():  # a wrapped decision
            blocks[-1][1] += "\n" + line
    problems = []
    for match, block in blocks:
        if match.group("struck") or SETTLED.search(block) or re.match(r"^\W*<", match.group("rest")):
            continue
        facts = CODE_FACT.findall(block)
        if not facts:
            problems.append(f"{match.group('id')} has no `(code: …)`")
        for place in (p.strip(" `\n") for fact in facts for p in fact.split(",")):
            if place != "none" and (problem := place_problem(project, place)):
                problems.append(f"{match.group('id')}: {problem}")
    return problems


FACT_HELP = ("End each decision with the place you read the code fact it rests on, (code: `src/app.py:12-20`), or with "
             "(code: none) when it says nothing about how the code works today. Read the code first; never guess.")


def is_about(project: Path, path: Path, key: str) -> bool:
    """Whether a question's Source names the input, or a plan made from it."""
    source = SOURCE.search(read(path))
    for number in ANY_NUMBER.findall(source.group(1) if source else ""):
        if number == key:
            return True
        named = inbox_file(project, number)
        if named and kind_of(named) == "plan":
            origin = SOURCE.search(read(named))
            if key in ANY_NUMBER.findall(origin.group(1) if origin else ""):
                return True
    return False


def origins(project: Path, path) -> list:
    """The files behind an input that carries on earlier work: a `stuck`, a `user` file or a plan -> its Source, and so on."""
    found, waiting = [], [path]
    while waiting:
        path = waiting.pop(0)
        if not path or path in found:
            continue
        found.append(path)
        if kind_of(path) in ("stuck", "user", "plan"):
            source = SOURCE.search(read(path))
            waiting += [inbox_file(project, number) for number in ANY_NUMBER.findall(source.group(1) if source else "")]
    return found[1:]


def weigh(project: Path, key: str, basis: str) -> tuple:
    """(strength, problem): `user` for the user's own word, `assumption`, `finding`, or None with the problem."""
    if note := debug_note(project, key):
        said = REPORTED.match(basis.strip())
        if not said:
            return None, 'in loc-debug the basis is the user\'s report: `user: "<their words>"`'
        if " ".join(said["words"].split()) not in " ".join(reported(note).split()):
            return None, f"these words are not in {note.name}: quote the report word for word"
        return "user", None
    tokens = BASIS.findall(DATE.sub("", basis.split(" — ")[0]))
    if not tokens:
        return None, "no basis: name the decision (B-NN) or the answered question (its number) it follows from"
    source = inbox_file(project, key)
    behind = origins(project, source)
    brainstorms = [path for path in [source, *behind] if path and kind_of(path) == "brainstorm"]
    strengths = []
    for decision, number, index in tokens:
        if decision:
            if not brainstorms:
                return None, f"{decision}: the input {key} is no brainstorm and comes from none"
            holders = [path for path in brainstorms if decision in decisions(read(path))]
            if not holders:
                return None, f"{decision} is not a current decision of {', '.join(path.name for path in brainstorms)}"
            if len(holders) > 1:
                return None, f"{decision} is in {' and '.join(path.name for path in holders)}: ask the user which one holds"
            text = read(holders[0])
            if not re.search(r"(?m)^\*\*Status:\*\* (approved|closed)", text):
                return None, f"{decision}: {holders[0].name} is not approved"
            strengths.append("assumption" if decisions(text)[decision] else "user")
            continue
        path = inbox_file(project, number)
        if not path:
            return None, f"{number}: no such file in loc/inbox/"
        kind = kind_of(path)
        if kind == "question" or (kind == "user" and number == key):
            if not answered(read(path)):
                return None, f"{path.name} is not answered yet"
            if problem := ownership_problem(path):
                return None, problem
        if kind == "question":
            about = [key, *(origin.name.split("-", 1)[0] for origin in behind)]
            if number != key and not any(is_about(project, path, one) for one in about):
                return None, f"{path.name} is not about the input {key}"
            strengths.append("user")
        elif number != key:
            return None, f"{path.name} is neither the input {key} nor a question about it"
        elif kind == "brainstorm":
            return None, f"{path.name}: name the decision (B-NN), not the file"
        else:
            total = sum(1 for line in check_plan.sections_of(read(path)).get("Findings", []) if line.startswith("- "))
            if index and kind_of(path) == "review" and not 1 <= int(index) <= total:
                return None, f"{path.name} has no finding #{index}"
            strengths.append("finding")
    return next(name for name in ("user", "finding", "assumption") if name in strengths), None


def in_sections(name: str, section: str, names: set) -> bool:
    return name == "loc/PRD.md" and section.split(" / ")[0][3:] in names


def is_guarded(entry: dict) -> bool:
    return in_sections(entry["file"], entry["section"], GUARDED)


def drops(entry: dict) -> bool:
    """A point gone, or shorter than it was: something the user accepted may be lost."""
    return entry["kind"] == "removed" or (entry["kind"] == "changed" and len(entry["new"].split()) < len(entry["old"].split()))


def problems_of(project: Path, key: str, folder: Path, entries: list) -> list:
    found = []
    for number, entry in enumerate(entries, 1):
        where = f"change {number} ({entry['file']} {entry['section']}, {entry['kind']})"
        if entry["file"] == "loc/PRD.md" and entry["section"].startswith("## Course"):
            found.append(f"{where}: only course.py changes ## Course; put the draft back")
            continue
        strength, problem = weigh(project, key, entry["basis"])
        if problem:
            found.append(f"{where}: {problem}")
        elif strength != "user" and is_guarded(entry):
            found.append(f"{where}: {entry['basis']} is not the user's word, and this section changes only on it: "
                         "drop the change, or ask the user (a `PRD:` question)")
        elif strength == "assumption" and entry["kind"] != "added":
            found.append(f"{where}: an assumption only adds, it removes or rewrites nothing: keep the point, or ask the user (a `PRD:` question)")
        elif strength == "finding" and drops(entry):
            found.append(f"{where}: a finding removes nothing the user accepted and shortens no point: keep the point, or ask the user (a `PRD:` question)")
    kept = prd_lint.kept(project)
    for name, stem in FILES.items():
        known = {hit["text"] for hit in prd_lint.hits(read(folder / f"{stem}.before.md"), kept)}
        found += [f"{name}: history instead of what holds now: {hit['text']}"
                  for hit in prd_lint.hits(read(folder / f"{stem}.draft.md"), kept) if hit["text"] not in known]
    found += [f"CLAUDE.md {heading}: marked READ-ONLY FOR AI, it is the user's: put it back word for word"
              for heading in read_only.changed(read(folder / "CLAUDE.before.md"), read(folder / "CLAUDE.draft.md"))]
    return found


# ---- commands

def paths_of(project: Path, folder: Path) -> dict:
    rel = folder.relative_to(project).as_posix()
    return {"PRD": f"{rel}/PRD.draft.md", "CLAUDE": f"{rel}/CLAUDE.draft.md", "changes": f"{rel}/{CHANGES}"}


def refresh(project: Path, folder: Path) -> list:
    """Bring the copies up to date with the real files; the sections changed on both sides."""
    conflicts = []
    for name, stem in FILES.items():
        real, before, draft = project / name, folder / f"{stem}.before.md", folder / f"{stem}.draft.md"
        if not before.is_file() or not draft.is_file():
            text = real.read_bytes() if real.is_file() else b""
            write_all({before: text, draft: text})
            continue
        if read(real) == read(before):
            continue
        text, clash = rebase(read(before), read(draft), read(real))
        conflicts += [f"{name} {section}" for section in clash]
        write_all({draft: styled(text, real), before: real.read_bytes() if real.is_file() else b""})
    return conflicts


def look(project: Path, key: str, folder: Path) -> tuple:
    entries = current_entries(folder)
    (folder / CHANGES).write_bytes(render(key, entries).encode("utf-8"))
    return entries, problems_of(project, key, folder, entries)


def start(project: Path, key: str) -> dict:
    folder = draft_dir(project, key)
    known = folder.is_dir()
    folder.mkdir(parents=True, exist_ok=True)
    conflicts = refresh(project, folder)
    return {"ok": True, "continued": known, "paths": paths_of(project, folder), "changed_on_both_sides": conflicts}


def check(project: Path, key: str) -> dict:
    folder = draft_dir(project, key)
    entries, problems = look(project, key, folder)
    return {"ok": not problems, "paths": paths_of(project, folder), "problems": problems,
            "changes": [f"{n}. {e['file']} {e['section']}: {e['kind']} [{e['basis']}]" for n, e in enumerate(entries, 1)]}


def reviews(folder: Path) -> dict:
    try:
        return json.loads(read(folder / REVIEW) or "{}")
    except ValueError:
        return {}


def reviewed(project: Path, key: str, by: str) -> dict:
    folder = draft_dir(project, key)
    entries, problems = look(project, key, folder)
    if problems:
        return {"ok": False, "problems": problems}
    mark, record = fingerprint(entries), reviews(folder)
    if by == "judge" and record.get("architect", {}).get("changes") != mark:
        return {"ok": False, "problems": ["the architect has not checked these changes: the architect first, then the judge"]}
    record[by] = {"changes": mark, "time": time.time()}
    (folder / REVIEW).write_text(json.dumps(record), encoding="utf-8")
    return {"ok": True, "by": by, "changes": len(entries)}


def without_gate(project: Path, key: str, plans: list) -> tuple:
    """(whether the set needs no plan gate, the file that gets the old wording, problems)."""
    if note := debug_note(project, key):
        return True, note, ["loc-debug has no plan: no --plan"] if plans else []
    question = inbox_file(project, key)
    if not question or kind_of(question) != "question":
        return False, None, []
    source = SOURCE.search(read(question))
    about = [path for number in ANY_NUMBER.findall(source.group(1) if source else "")
             if (path := inbox_file(project, number)) and kind_of(path) == "plan" and path.parent.name == "inbox"]
    if not plans:
        problems = [f"{question.name} is about {about[0].name}: name it, --plan {about[0].name.split('-', 1)[0]}"] if about else []
        return True, question, problems
    running = next((path for path in about if [path.name.split("-", 1)[0]] == plans), None)
    if not running:
        return False, None, []  # a new plan made from the answer: its gate counts
    passed = [] if gate_rounds(read(running)) else [f"{running.name}: ## Plan gate records no round: no run may have it yet"]
    return True, running, passed


def gate_rounds(text: str) -> list:
    return [line for line in check_plan.sections_of(text).get("Plan gate", [])
            if line.strip() and not re.match(r"^\s*(<.*>|<!--.*-->)\s*$", line)]


def plan_problems(project: Path, key: str, number: str) -> tuple:
    path = inbox_file(project, number)
    if not path or kind_of(path) != "plan":
        return None, [f"no plan {number} in loc/inbox/"]
    text, problems = read(path), []
    source = SOURCE.search(text)
    if key not in ANY_NUMBER.findall(source.group(1) if source else ""):
        problems.append(f"{path.name}: its Source does not name the input {key}")
    if re.search(r"(?m)^\*\*Status:\*\*.*gate failed", text):
        problems.append(f"{path.name} did not pass its gate: the files stay as they are until it does")
    if not gate_rounds(text):
        problems.append(f"{path.name}: ## Plan gate records no round, the gate comes first")
    result = check_plan.check(text)
    check_plan.check_decisions(text, result["issues"])
    problems += [f"{path.name}: {issue['problem']}" for issue in result["issues"] if not issue.get("format")]
    return path, problems


def with_old_wording(plan: str, entries: list) -> str:
    old = [entry for entry in entries if entry["old"]]
    if not old:
        return plan
    block = [f"Moved from loc/PRD.md and CLAUDE.md {date.today().isoformat()}.", ""]
    for entry in old:
        block += [f"**{entry['file']} `{entry['section']}`, {entry['kind']} ({entry['basis']})**", "",
                  quoted(entry["old"]), ""]
    lines = plan.rstrip("\n").split("\n")
    here = next((i for i, line in enumerate(lines) if line.strip() == "## PRD fragment"), None)
    if here is None:
        at = next((i for i, line in enumerate(lines) if line.strip() == "## Resolution"), len(lines))
        block = ["## PRD fragment", "", *block]
    else:
        at = next((i for i in range(here + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    if at and lines[at - 1].strip():
        block.insert(0, "")
    return "\n".join(lines[:at] + block + lines[at:]).rstrip("\n") + "\n"


def summary(entries: list) -> list:
    """At most five lines for the user."""
    signs = {"added": "+", "changed": "~", "removed": "-"}
    lines = []
    for entry in entries:
        text = plain(entry["new"] or entry["old"])
        lines.append(f"{signs[entry['kind']]} {FILES[entry['file']]} {entry['section'].split(' / ')[-1].lstrip('# ')}: "
                     f"{text if len(text) <= 100 else text[:99].rstrip() + '…'}")
    return lines if len(lines) <= 5 else [*lines[:4], f"and {len(lines) - 4} more changes"]


def apply(project: Path, key: str, plans: list) -> dict:
    try:
        return apply_set(project, key, plans)
    except WriteFailed as error:
        return {**error.result, "drafts": paths_of(project, draft_dir(project, key))}


def apply_set(project: Path, key: str, plans: list) -> dict:
    folder = draft_dir(project, key)
    conflicts = refresh(project, folder)
    entries, problems = look(project, key, folder)
    if conflicts:
        return {"ok": False, "problems": [f"{place} was changed by someone else meanwhile: join both in the draft, "
                                          "then check and review again" for place in conflicts] + problems}
    if problems:
        return {"ok": False, "problems": problems}
    gateless, receiver, problems = without_gate(project, key, plans)
    if not gateless:
        if not plans:
            return {"ok": False, "problems": ["apply needs --plan: the plan or plans made from the input"]}
        checked = [plan_problems(project, key, number) for number in plans]
        receiver = checked[0][0]
        problems = [problem for _, found in checked for problem in found]
    if entries:
        mark, record = fingerprint(entries), reviews(folder)
        for by in ("architect", "judge"):
            if record.get(by, {}).get("changes") != mark:
                problems.append(f"the {by} has not checked these changes (frame_draft.py reviewed --by {by})")
        since = record.get("judge", {}).get("time", 0)
        problems += [f"{path.name} was answered after the review: weigh the answer in the drafts, then review again"
                     for folder in ("inbox", "inbox/done")
                     for path in sorted((project / "loc" / folder).glob("*-question-*.md"))
                     if path.stat().st_mtime > since > 0 and answered(read(path)) and is_about(project, path, key)]
    for question in open_prd_questions(project):
        if is_about(project, project / question["path"], key):
            problems.append(f"{question['path']} waits for the user")
    if problems:
        return {"ok": False, "problems": problems}
    if entries:
        contents = {project / name: styled(read(folder / f"{stem}.draft.md"), project / name)
                    for name, stem in FILES.items() if any(entry["file"] == name for entry in entries)}
        contents[receiver] = styled(with_old_wording(read(receiver), entries), receiver)
        write_all(contents, project)
    drop(folder)
    return {"ok": True, "written": sorted({entry["file"] for entry in entries}), "summary": summary(entries)}


def discard(project: Path, key: str) -> dict:
    drop(draft_dir(project, key))
    return {"ok": True}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["start", "check", "reviewed", "apply", "discard"])
    parser.add_argument("--key", required=True, help="the inbox number of the planning run's input")
    parser.add_argument("--by", choices=["architect", "judge"], help="reviewed: who found the changes in order")
    parser.add_argument("--plan", nargs="+", default=[], help="apply: the plan or plans made from the input")
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    args = parser.parse_args()
    if not re.fullmatch(r"\d{3,}", args.key) and not DEBUG.fullmatch(args.key):
        parser.error("--key: the inbox number of the input, e.g. 014; in loc-debug the number of its quick")
    project = args.project.resolve()
    check_plan.PROJECT = project
    if args.command == "reviewed" and not args.by:
        parser.error("reviewed needs --by")
    left = [] if args.command == "discard" else document_update.leftovers([project / name for name in FILES], project)
    if left:
        result = {"ok": False, "problems": left}
    elif DEBUG.fullmatch(args.key) and not debug_note(project, args.key).is_file():
        result = {"ok": False, "problems": [f"no loc/tmp/{args.key}.md: write the user's report there first, in their words"]}
    elif args.command not in ("start", "discard") and not (draft_dir(project, args.key) / "PRD.draft.md").is_file():
        result = {"ok": False, "problems": [f"no drafts for {args.key}: run frame_draft.py start --key {args.key} first"]}
    elif args.command == "reviewed":
        result = reviewed(project, args.key, args.by)
    elif args.command == "apply":
        result = apply(project, args.key, args.plan)
    else:
        try:
            result = {"start": start, "check": check, "discard": discard}[args.command](project, args.key)
        except WriteFailed as error:
            result = error.result
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
