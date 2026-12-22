#!/usr/bin/env python3
"""Bring a project's `loc/` up to the plugin's current format, one step at a time.

`loc/VERSION` holds the format number; a `loc/` without it is format 1. Each
step is deterministic and writes `loc/VERSION`, so a second run changes nothing.

Step 1 -> 2 (Polish structure -> English structure):
  - inbox files of the old types are renamed (`NNN-pytanie-x.md` -> `NNN-question-x.md`)
    in `loc/inbox/` and `loc/inbox/done/`, and every reference to them in `loc/` follows;
  - headings, `**Field:**` names, status and type values, criterion and review-note
    markers are replaced where they start a line; prose is never touched;
  - `CLAUDE.md` gets `## User language` = Polish (format 1 was always Polish);
  - `translate` lists the live documents whose prose the model translates:
    `PRD.md`, `PATTERNS.md`, `TEST-PLAN.md`, the head of `MEMORY.md` and the open
    inbox files except questions. `done/` and old journal entries stay as history.

Step 2 -> 3 (recorded decisions):
  - `loc/PRD.md` gets an empty `## Decisions` section before `## Directions`;
  - `harvest` is true when that section holds no decision while `loc/inbox/done/`
    holds plans: the model then asks the `architect` agent to propose them.

Step 3 -> 4 (plan priorities):
  - `loc/PRD.md` gets an empty `## Priorities` section, written only by the user;
  - an open plan without a group in its name, not running, that fails
    `check_plan.py --ready` on its own content becomes a deferred item:
    `NNN-plan-x.md` -> `NNN-deferred-x.md`, `**Type:** deferred` and a
    `**Deferred:**` line with the first problem; the rest of the text is kept.

Step 4 -> 5 (one manual checks sheet):
  - every open `deferred` file that holds a manual check (`## Why not now` says
    `user (deferrable)`, or the name says `manual-check`) becomes a point of the sheet
    `loc/inbox/NNN-U-checks.html` (`checks.py`): its title, the lines of
    `## What was deferred` as what to look at, the plan from `**Source:**`;
  - the file moves to `loc/inbox/done/` with `## Resolution` naming the sheet and point.

Step 5 -> 6 (lighter plan runs: acceptance criteria, one QA step at the end):
  - every open plan (`loc/inbox/NNN-plan-*.md` not done or closed) gets
    `**Status:** needs rework (format 6)`: its milestone criteria and per-milestone
    tests belong to the old flow; `loc-planning <NNN>` reworks it, and
    `check_plan.py --ready` refuses it until then;
  - a run in progress (`loc/state/NNN.json` whose `phase` is not `done`) is stopped:
    the file is renamed `NNN.format5.json`, kept for reference, so no run resumes
    with gates format 6 no longer has.

Step 6 -> 7 (acceptance criteria of the format, `format_check.py` P7-01 ... P7-14):
  - adds what a script can: `loc/state/`, `loc/review/` and the other directories, missing
    documents (`loc/TEST-PLAN.md` among them), the `## Decisions`, `## Priorities` and
    `## Directions` headings of `loc/PRD.md`, missing `CLAUDE.md` sections and the `## Tests`
    rule, the `loc/` ignore entry and settings values, and `open-code.bat` from this machine's
    OpenCode build;
  - adds the parts map, section (f), to `loc/TEST-PLAN.md`, listing every existing test file
    as unmapped (`unmapped`); no test file changes;
  - marks an open plan still holding a milestone `**Criteria:**` `needs rework`, and keeps an
    unfinished run with red, code-review or final-review gates as `NNN.format6.json`;
  - then checks every item: `loc/VERSION` becomes 7 only when all pass; otherwise it stays 6
    and `failed` lists each failed item with who fixes it (`loc-init` asks the frame, then
    runs the migration again).

Step 7 -> 8 (`format_check.py` P8-01): `loc/PRD.md` and `CLAUDE.md` hold only what is current.
  - rewrites the old Decisions comment of `loc/PRD.md`; `loc/VERSION` becomes 8 once `loc-init` has reviewed both files and written
    `PRD review: done <date>` to `loc/state/prd-review.md` (a PRD with nothing written yet needs
    no review); until then `failed` names P8-01 with `loc-init reviewing`.

`regroup` is true while an open plan, not running, has no group: the model asks
the `pm` agent to order the queue.

Prints JSON: {"project", "from", "to", "renamed": [[old, new], ...], "changed": [...], "translate": [...],
"harvest": bool, "deferred": [[old, new], ...], "checks": [[file, point], ...], "rework": [...],
"stopped": [[old, new], ...], "regroup": bool, "unmapped": [...], "failed": [...]}
`from` is null when the project has no `loc/`.
"""

import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

FORMAT = 8

TYPES = {"pytanie": "question", "odlozone": "deferred", "przeglad": "review", "utknelo": "stuck"}
OLD_NAME = re.compile(r"^(\d{3,})-(" + "|".join(TYPES) + r")-(.+)$")
RENAMED_STATE = {"qa-historia.log": "qa-history.log", "mutacja.json": "mutation.json", "mutacja": "mutation"}

HEADINGS = {
    "Cel": "Goal", "Czego nie robimy": "Out of scope", "Nie bronimy przed": "Not defended against",
    "Kontekst z kodu": "Code context", "Kamienie milowe": "Milestones", "Ryzyka i decyzje": "Risks and decisions",
    "Bramka planu": "Plan gate", "Uwagi z przeglądów": "Review notes", "Fragment PRD": "PRD fragment",
    "Rozstrzygnięcie": "Resolution", "Wynik": "Result",
    "Temat": "Topic", "Notatki": "Notes", "Decyzje": "Decisions", "Otwarte": "Open",
    "Co odłożono": "What was deferred", "Dlaczego nie teraz": "Why not now", "Kiedy wrócić": "When to return",
    "Zakres": "Scope", "Uwagi": "Findings",
    "Pytanie": "Question", "Kontekst": "Context", "Warianty": "Options", "Tymczasowo": "Interim",
    "Gdzie wystąpiło": "Where it came up",
    "Rundy": "Rounds", "Co zostało": "What remains", "Co zrobiono dalej": "What happened next",
    "bramka planu": "plan gate",
    "Rdzeń idei": "Core idea", "Scenariusze": "Scenarios", "Kierunki": "Directions",
    "Wzorce": "Patterns", "✅ Działa": "✅ Works", "❌ Nie działa": "❌ Does not work", "⚠️ Pułapki": "⚠️ Pitfalls",
    "Dziennik": "Journal", "Plan testów": "Test plan",
    "(a) Warstwy i komendy": "(a) Layers and commands",
    "(b) Co się zmieniło → co rozszerzyć": "(b) What changed → what to extend",
    "(c) Stałe macierze": "(c) Fixed matrices", "(d) Granice": "(d) Limits",
    "(e) Jak tu wygląda test": "(e) What a test looks like here",
}
FIELDS = {
    "Typ": "Type", "Utworzono": "Created", "Źródło": "Source", "Kategoria": "Category",
    "Kryteria": "Criteria", "Bez testów": "No tests", "Wykonawca": "Performer", "Dowód": "Proof",
    "Sprawdzenie ręczne": "Manual check", "Kiedy stosować": "When to use", "Werdykt": "Verdict",
    "Data": "Date", "Zakres": "Scope",
}
VALUES = {
    "Type": dict(TYPES),
    "Status": {"otwarte — QA nie przeszło": "open — QA failed", "otwarte — bramka nie przeszła": "open — gate failed",
               "otwarte": "open", "wykonane": "done", "zamknięte": "closed"},
    "Category": {"nieblokująca": "non-blocking", "blokująca": "blocking"},
    "Performer": {"użytkownik (blokujący)": "user (blocking)", "użytkownik (odkładalny)": "user (deferrable)",
                  "użytkownik": "user"},
    "Source": {"rozmowa": "conversation"},
}
JOURNAL = {"Planowanie": "Planning", "Przegląd": "Review", "Poprawka": "Fix", "Decyzja": "Decision"}
NOTES = {"sugestia": "suggestion", "nierealna": "unrealistic", "dość": "enough"}

HEADING = re.compile(r"^(#{1,6} )(.+?)(\s*)$")
ROUND = re.compile(r"^(#{1,6} )Runda (\d+)(\s*)$")
SUITE = re.compile(r"^(### M1 — )zestaw testów(\s*)$")
FIELD = re.compile(r"^\*\*(" + "|".join(map(re.escape, FIELDS)) + r"|Status):\*\*( ?)(.*)$")
BEHAVIOUR = re.compile(r"^(- K\d+) \(zachowanie\):")
MANUAL = re.compile(r"→ ręcznie(\s*)$")
NONE = re.compile(r"^- brak(\s*)$")
NOTE = re.compile(r"^- (" + "|".join(NOTES) + r") \((M\d+ code-review|final-review|planowanie)\):")
OPTION = re.compile(r"^(- \*\*[A-Z]) \(rekomendowany\)\*\*")
EMPTY = re.compile(r"^<puste do czasu[^>]*>(\s*)$")
JOURNAL_ENTRY = re.compile(r"^(## \d{4}-\d{2}-\d{2} \d{2}:\d{2} — \[)(" + "|".join(JOURNAL) + r")\]")
INDEX_HEADER = re.compile(r"^\| Data \| Typ \| Temat \| Linia \|(\s*)$")
INDEX_ROW = re.compile(r"^(\| \d{4}-\d{2}-\d{2} \d{2}:\d{2} \| )(" + "|".join(JOURNAL) + r")( \|)")
TEXT = {".md", ".json", ".log", ".txt"}


def read_format(loc: Path):
    if not loc.is_dir():
        return None
    try:
        return int((loc / "VERSION").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 1


def value(field: str, rest: str) -> str:
    for old, new in VALUES.get(field, {}).items():
        if rest == old or rest.startswith(old + " "):
            return new + rest[len(old):]
    return rest


def convert_line(line: str) -> str:
    match = ROUND.match(line)
    if match:
        return f"{match.group(1)}Round {match.group(2)}{match.group(3)}"
    match = SUITE.match(line)
    if match:
        return f"{match.group(1)}test suite{match.group(2)}"
    match = JOURNAL_ENTRY.match(line)
    if match:
        return match.group(1) + JOURNAL[match.group(2)] + "]" + line[match.end():]
    match = HEADING.match(line)
    if match and match.group(2) in HEADINGS:
        return match.group(1) + HEADINGS[match.group(2)] + match.group(3)
    match = FIELD.match(line)
    if match:
        field = FIELDS.get(match.group(1), match.group(1))
        return f"**{field}:**{match.group(2)}{value(field, match.group(3))}"
    match = INDEX_HEADER.match(line)
    if match:
        return "| Date | Type | Topic | Line |" + match.group(1)
    match = INDEX_ROW.match(line)
    if match:
        return match.group(1) + JOURNAL[match.group(2)] + line[match.end(2):]
    match = NOTE.match(line)
    if match:
        gate = "planning" if match.group(2) == "planowanie" else match.group(2)
        line = f"- {NOTES[match.group(1)]} ({gate}):" + line[match.end():]
        return line.replace("Kto to wytwarza:", "Who produces it:").replace("Powód:", "Reason:")
    if NONE.match(line):
        return NONE.sub(r"- none\1", line)
    if EMPTY.match(line):
        return EMPTY.sub(r"<empty until handled>\1", line)
    line = BEHAVIOUR.sub(r"\1 (behaviour):", line)
    line = OPTION.sub(r"\1 (recommended)**", line)
    line = MANUAL.sub(r"→ manual\1", line)
    if line.startswith("Przeniesione z loc/PRD.md"):
        line = "Moved from loc/PRD.md" + line[len("Przeniesione z loc/PRD.md"):]
    return line.replace("→ przekazane do ", "→ moved to ")


def convert(text: str, names: dict, markers: bool) -> str:
    for old, new in names.items():
        text = text.replace(old, new)
    if not markers:
        return text
    return "".join(convert_line(line.rstrip("\r\n")) + line[len(line.rstrip("\r\n")):]
                   for line in text.splitlines(keepends=True))


def rename(loc: Path, report: dict) -> dict:
    names = {}
    for folder in (loc / "inbox", loc / "inbox" / "done"):
        for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
            match = OLD_NAME.match(path.name)
            if match:
                new = f"{match.group(1)}-{TYPES[match.group(2)]}-{match.group(3)}"
                path.rename(path.with_name(new))
                names[path.name] = new
                report["renamed"].append([path.relative_to(loc.parent).as_posix(),
                                          path.with_name(new).relative_to(loc.parent).as_posix()])
    for old, new in RENAMED_STATE.items():
        path = loc / "state" / old
        if path.exists() and not (loc / "state" / new).exists():
            path.rename(path.with_name(new))
            names[old] = new
            report["renamed"].append([f"loc/state/{old}", f"loc/state/{new}"])
    return names


def add_user_language(project: Path, report: dict) -> None:
    path = project / "CLAUDE.md"
    if not path.is_file():
        return
    text = path.read_bytes().decode("utf-8")
    if re.search(r"(?m)^## User language\s*$", text):
        return
    nl = "\r\n" if "\r\n" in text else "\n"
    block = f"## User language{nl}Polish{nl}{nl}"
    match = re.search(r"(?m)^## Project-specific workflow\s*$", text)
    if match:
        text = text[:match.start()] + block + text[match.start():]
    else:
        text = text.rstrip("\r\n") + nl + nl + block.rstrip("\r\n") + nl
    path.write_bytes(text.encode("utf-8"))
    report["changed"].append("CLAUDE.md")


def is_question(path: Path) -> bool:
    return "-question-" in path.name


def step_1_to_2(project: Path, report: dict) -> None:
    loc = project / "loc"
    names = rename(loc, report)
    for path in sorted(loc.rglob("*")):
        rel = path.relative_to(loc)
        if not path.is_file() or path.suffix not in TEXT or rel.parts[0] in ("tmp", "review"):
            continue
        text = path.read_bytes().decode("utf-8", errors="surrogateescape")
        new = convert(text, names, markers=path.suffix == ".md")
        if new != text:
            path.write_bytes(new.encode("utf-8", errors="surrogateescape"))
            report["changed"].append(path.relative_to(project).as_posix())
    add_user_language(project, report)
    live = [f"loc/{name}" for name in ("PRD.md", "PATTERNS.md", "TEST-PLAN.md", "MEMORY.md")
            if (loc / name).is_file()]
    live += [f"loc/inbox/{p.name}" for p in sorted((loc / "inbox").glob("*.md")) if not is_question(p)] \
        if (loc / "inbox").is_dir() else []
    report["translate"] = live


DECISIONS = [
    "## Decisions",
    "<!-- Lasting decisions plans follow instead of restating them, one line each:",
    "- D-01: <decision>. Reason: <why>. (<date>)",
    "A changed decision keeps its number and is rewritten in full; its old line goes to the plan that changed it. -->",
]


def add_section(project: Path, report: dict, lines: list) -> str:
    """Put a section before `## Directions` of `loc/PRD.md` unless it is there; return the PRD text."""
    path = project / "loc" / "PRD.md"
    if not path.is_file():
        return ""
    text = path.read_bytes().decode("utf-8", errors="surrogateescape")
    if not re.search(rf"(?m)^{re.escape(lines[0])}\s*$", text):
        nl = "\r\n" if "\r\n" in text else "\n"
        block = nl.join(lines) + nl + nl
        match = re.search(r"(?m)^## Directions\s*$", text)
        if match:
            text = text[:match.start()] + block + text[match.start():]
        else:
            text = text.rstrip("\r\n") + nl + nl + block.rstrip("\r\n") + nl
        path.write_bytes(text.encode("utf-8", errors="surrogateescape"))
        report["changed"].append("loc/PRD.md")
    return text


def step_2_to_3(project: Path, report: dict) -> None:
    text = add_section(project, report, DECISIONS)
    if not text:
        return
    section = re.search(r"(?ms)^## Decisions\s*$(.*?)(?=^## |\Z)", text).group(1)
    decided = re.search(r"(?m)^- D-\d+:", re.sub(r"(?s)<!--.*?-->", "", section))
    done = project / "loc" / "inbox" / "done"
    report["harvest"] = not decided and done.is_dir() and any(done.glob("*-plan-*.md"))


PRIORITIES = [
    "## Priorities",
    "<!-- Written only by the user: what matters most now. The `pm` agent orders the plans by it. Example:",
    "- Reliable import first, new reports later.",
    "-->",
]


def defer(path: Path, problem: str) -> str:
    """Turn an old plan into a deferred item: new name, type and one line; the text stays."""
    text = path.read_bytes().decode("utf-8", errors="surrogateescape")
    nl = "\r\n" if "\r\n" in text else "\n"
    line = f"**Deferred:** {date.today().isoformat()}: needs re-planning: {problem}"
    if re.search(r"(?m)^\*\*Type:\*\*", text):
        text = re.sub(r"(?m)^\*\*Type:\*\*[^\r\n]*", lambda _: "**Type:** deferred" + nl + line, text, count=1)
    else:
        head, _, rest = text.partition(nl)
        text = head + nl + nl + "**Type:** deferred" + nl + line + nl + rest
    new = path.name.replace("-plan-", "-deferred-", 1)
    path.write_bytes(text.encode("utf-8", errors="surrogateescape"))
    path.rename(path.with_name(new))
    return new


def step_3_to_4(project: Path, report: dict) -> None:
    import check_plan
    import plan_queue
    add_section(project, report, PRIORITIES)
    if not (project / "loc" / "inbox").is_dir():
        return
    check_plan.PROJECT = project
    for plan in plan_queue.queue(project):
        if plan["group"] is not None or plan["running"]:
            continue
        path = project / plan["path"]
        problems = check_plan.own_issues(path)
        if problems:
            report["deferred"].append([path.name, defer(path, problems[0])])
    plan_queue.replace_references(project, report["deferred"])


DEFERRED_FILE = re.compile(r"^\d{3,}-(?:U-)?deferred-.*\.md$")
PLAN_NUMBER = re.compile(r"(?:\bplan[ -]?|^\s*|loc/inbox/)(\d{3,})\b")


def section_text(text: str, heading: str) -> str:
    match = re.search(rf"(?ms)^## {heading}[ \t]*\r?\n(.*?)(?=^## |\Z)", text)
    return match.group(1).strip() if match else ""


def step_4_to_5(project: Path, report: dict) -> None:
    import checks
    inbox = project / "loc" / "inbox"
    if not inbox.is_dir():
        return
    for path in sorted(inbox.glob("*.md")):
        if not DEFERRED_FILE.match(path.name):
            continue
        text = path.read_bytes().decode("utf-8", errors="surrogateescape")
        if "user (deferrable)" not in section_text(text, "Why not now") and "manual-check" not in path.name:
            continue
        first = text.splitlines()[0] if text else ""
        title = re.sub(r"^#\s*\d+\s*[—-]+\s*", "", first).strip() or path.stem
        what = section_text(text, "What was deferred")
        look = [re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", line).strip() for line in what.splitlines()]
        look = [line for line in look if line and not line.startswith("<")] or [f"see {path.name}"]
        source = re.search(r"(?m)^\*\*Source:\*\*(.*)$", text)
        plan = PLAN_NUMBER.search(source.group(1)) if source else None
        result = checks.add_point(project, title, look, plan=plan.group(1) if plan else None)
        nl = "\r\n" if "\r\n" in text else "\n"
        resolution = f"{date.today().isoformat()}: moved to the checks sheet `{result['sheet']}`, point {result['point']}."
        if re.search(r"(?m)^## Resolution[ \t]*\r?$", text):
            text = re.sub(r"(?ms)^## Resolution[ \t]*\r?\n.*?(?=^## |\Z)",
                          lambda _: "## Resolution" + nl + resolution + nl, text, count=1)
        else:
            text = text.rstrip() + nl + nl + "## Resolution" + nl + resolution + nl
        text = re.sub(r"(?m)^\*\*Status:\*\*[^\r\n]*", "**Status:** closed", text, count=1)
        (inbox / "done").mkdir(exist_ok=True)
        (inbox / "done" / path.name).write_bytes(text.encode("utf-8", errors="surrogateescape"))
        path.unlink()
        report["checks"].append([path.name, result["point"]])


REWORK = "needs rework (format 6)"
OPEN_PLAN = re.compile(r"^\d{3,}-plan-.*\.md$")
FINISHED = re.compile(r"^(done|closed)\b", re.I)


def step_5_to_6(project: Path, report: dict) -> None:
    inbox = project / "loc" / "inbox"
    for path in sorted(inbox.glob("*.md")) if inbox.is_dir() else []:
        if not OPEN_PLAN.match(path.name):
            continue
        text = path.read_bytes().decode("utf-8", errors="surrogateescape")
        status = re.search(r"(?m)^\*\*Status:\*\*[ \t]*([^\r\n]*)", text)
        if status and (FINISHED.match(status.group(1)) or status.group(1).startswith("needs rework")):
            continue
        if status:
            text = text[:status.start()] + f"**Status:** {REWORK}" + text[status.end():]
        else:
            nl = "\r\n" if "\r\n" in text else "\n"
            head, _, rest = text.partition(nl)
            text = head + nl + nl + f"**Status:** {REWORK}" + nl + rest
        path.write_bytes(text.encode("utf-8", errors="surrogateescape"))
        report["rework"].append(path.name)
    state = project / "loc" / "state"
    for path in sorted(state.glob("*.json")) if state.is_dir() else []:
        if not re.fullmatch(r"\d{3,}\.json", path.name):
            continue
        try:
            phase = json.loads(path.read_text(encoding="utf-8")).get("phase")
        except (OSError, ValueError, AttributeError):
            phase = None
        if phase != "done":
            new = path.with_name(path.stem + ".format5.json")
            path.rename(new)
            report["stopped"].append([path.name, new.name])


DIRECTIONS = [
    "## Directions",
    "<!-- Ideas for later, each planned with loc-planning; a planned one is marked `→ moved to <plan>`. -->",
]


def step_6_to_7(project: Path, report: dict) -> None:
    """Add what format 7 needs and the script can add; `migrate` then checks every item."""
    import init_project
    import parts_map
    loc = project / "loc"
    done = {"ok": True, "project": project.as_posix(), "created": [], "updated": [], "existing": [], "skipped": []}
    for rel in init_project.DIRS:
        (project / rel).mkdir(parents=True, exist_ok=True)
    for rel in init_project.DOCS:
        path = project / rel
        if not path.exists():
            text = (init_project.TEMPLATES / "loc" / path.name).read_text(encoding="utf-8")
            init_project.write(path, text.replace("{PROJECT}", project.name))
            report["changed"].append(rel)
    for lines in (DECISIONS, PRIORITIES):
        add_section(project, report, lines)
    prd = loc / "PRD.md"
    if prd.is_file() and not re.search(r"(?m)^## Directions\s*$", prd.read_text(encoding="utf-8", errors="replace")):
        text = prd.read_bytes().decode("utf-8", errors="surrogateescape")
        nl = "\r\n" if "\r\n" in text else "\n"
        prd.write_bytes((text.rstrip("\r\n") + nl + nl + nl.join(DIRECTIONS) + nl).encode("utf-8", errors="surrogateescape"))
        report["changed"].append("loc/PRD.md")
    init_project.ensure_claude_md(project, done)
    init_project.ensure_overlap_rule(project, done)
    init_project.ensure_gitignore(project, done)
    init_project.ensure_settings(project, done)
    init_project.ensure_launcher(project, done, "")
    init_project.move_foreign_skills(project, done)
    report["changed"] += [entry["from"] for entry in done.get("moved", [])]
    report["changed"] += [entry["path"] for entry in done["updated"]] + done["created"]
    report["unmapped"] = parts_map.add_unmapped(project)
    if report["unmapped"]:
        report["changed"].append(parts_map.TEST_PLAN)
    # Leftovers of the flow before format 6 (it marked open plans, but a plan written later by an
    # older plugin, or a run started by one, may still be there).
    inbox = loc / "inbox"
    for path in sorted(inbox.glob("*.md")) if inbox.is_dir() else []:
        text = path.read_bytes().decode("utf-8", errors="surrogateescape")
        if OPEN_PLAN.match(path.name) and re.search(r"(?m)^\*\*Criteria:\*\*", text) and not re.search(
                r"(?m)^\*\*Status:\*\*[ \t]*(done|closed|needs rework)\b", text, re.I):
            status = re.search(r"(?m)^\*\*Status:\*\*[ \t]*[^\r\n]*", text)
            line = f"**Status:** {REWORK}"
            text = text[:status.start()] + line + text[status.end():] if status else text.replace("\n", "\n\n" + line + "\n", 1)
            path.write_bytes(text.encode("utf-8", errors="surrogateescape"))
            report["rework"].append(path.name)
    state = loc / "state"
    for path in sorted(state.glob("*.json")) if state.is_dir() else []:
        if not re.fullmatch(r"\d{3,}\.json", path.name):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        gates = data.get("gates") if isinstance(data, dict) else None
        if data.get("phase") != "done" and isinstance(gates, dict) and any(
                re.search(r"(^|/)(red|code-review)$|^final-review$", key) for key in gates):
            new = path.with_name(path.stem + ".format6.json")
            path.rename(new)
            report["stopped"].append([path.name, new.name])


OLD_DECISIONS = "A replaced decision is removed; the one that replaces it says `replaces D-01: <why>`."


def step_7_to_8(project: Path, report: dict) -> None:
    """Rewrites the old Decisions comment of `loc/PRD.md`; the review itself is loc-init's (P8-01)."""
    prd = project / "loc" / "PRD.md"
    text = prd.read_bytes().decode("utf-8", errors="surrogateescape") if prd.is_file() else ""
    if OLD_DECISIONS in text:
        prd.write_bytes(text.replace(OLD_DECISIONS, DECISIONS[-1].removesuffix(" -->"))
                        .encode("utf-8", errors="surrogateescape"))
        report["changed"].append("loc/PRD.md")


STEPS = {1: step_1_to_2, 2: step_2_to_3, 3: step_3_to_4, 4: step_4_to_5, 5: step_5_to_6, 6: step_6_to_7,
         7: step_7_to_8}


def migrate(project: Path) -> dict:
    loc = project / "loc"
    import init_project
    seeded = init_project.is_new(project) and not (loc / "PRD.md").exists()  # a new project is set up, not migrated
    start = None if seeded else read_format(loc)
    report = {"project": project.as_posix(), "from": start, "to": start, "renamed": [], "changed": [],
              "translate": [], "harvest": False, "deferred": [], "checks": [], "rework": [], "stopped": [],
              "regroup": False, "unmapped": [], "failed": []}
    if start is None:
        return report
    version = start
    while version < FORMAT:
        STEPS[version](project, report)
        if version + 1 >= 7:
            import format_check
            result = format_check.check(project, migrating=True, target=version + 1)
            if not result["ok"]:
                report["failed"] = format_check.failed(result)
                break
        version += 1
        (loc / "VERSION").write_text(f"{version}\n", encoding="utf-8")
    report["to"] = version
    if (loc / "inbox").is_dir():
        import plan_queue
        report["regroup"] = any(plan["group"] is None and not plan["running"] for plan in plan_queue.queue(project))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path,
                        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()),
                        help="project root (default: $CLAUDE_PROJECT_DIR, then the current directory)")
    args = parser.parse_args()
    print(json.dumps(migrate(args.project.resolve()), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
