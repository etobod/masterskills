#!/usr/bin/env python3
"""Keep loc-qa blind to the review until its own tests are saved, and record when it stops being blind.

The tests of a plan prove the behaviour, not the review's bugs, so loc-qa writes them before it
sees a finding. Everything it could learn one from goes through this script:

    qa_state.py plan  --plan 018                       the plan, without what the reviews said while no tests are saved
    qa_state.py saved --plan 018 --tests <file> ...    the independent tests are written: the marker
    qa_state.py saved --plan 018 --none "<why>"        no test had to be written or kept
    qa_state.py read  --plan 018                       the findings of this plan's review
    qa_state.py read  --plan 018 --review 003          of a source review, only the findings accepted into the plan

`read` is refused before `saved`. It prints the file and records its first reading. Both write only
these keys of `loc/state/<NNN>.json` and keep all else (rounds, outcomes); a repeated call changes nothing:

    "independent_tests_saved": {"at": "2026-01-15 14:30:05", "tests": ["tests/test_export.py"]}     # or "none": "<why>"
    "first_reads": {"loc/state/018-findings.md": "2026-01-15 14:31:40"}

The findings file, `loc/state/<NNN>-findings.md`, holds every finding with every verdict, a `## <id>` each:

    ## F1
    **Status:** open
    **Verdict:** fix — an empty export is a scenario of the PRD
    **Where:** export.py:41
    **What:** an empty list writes no header
    **Source:** code-review
    **Evidence:** `export.py:41` returns before the header is written; confirmed

Later: `**Criterion:**`, `**Requirement:**` (AC-NN), `**Test:**`, `**Result:**`, `**Note:**`, `**Question:**`,
`**From:**`. No finding at all: `None.`
A run of 2.39.16 or older has the `fix` ones only, in `loc/state/<NNN>/findings.json`; `read` prints that.

Exit 1 with {"error"} when a step is refused; nothing is written then.
"""
import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

NEEDED = ("status", "verdict", "where", "what", "source", "evidence")
FIELDS = NEEDED + ("criterion", "requirement", "test", "result", "note", "question", "from")
FIELD = re.compile(r"^\*\*([A-Za-z ]+):\*\*[ \t]*(.*)$")
VERDICT = re.compile(r"^(fix|enough|challenges D-\d{2,}|question|none)\b")
TRACE = "Review traceability"
TRACED = re.compile(r"^- (\d{3,} #\d+): (?:(fix) → (AC-\d{2,}(?:, AC-\d{2,})*)|(enough|question|out of scope) — (\S.*))$")
HIDDEN = ("Review notes", TRACE)  # what the reviews said, inside the plan
REVIEW = re.compile(r"\b(\d{3,})-(?:U-)?review-[^\s`/\\)]+\.md\b")


class Refused(Exception):
    pass


def parse_findings(text: str) -> tuple:
    """(findings, problems) of a findings file; a finding is its fields in lower case, with `id`."""
    items, problems, field, none = [], [], None, False
    for line in re.sub(r"<!--.*?-->", "", text, flags=re.S).splitlines():
        if line.startswith("## "):
            items.append({"id": line[3:].strip()})
            field = None
            continue
        if not items:
            none = none or line.strip() == "None."
            continue
        match = FIELD.match(line)
        if match:
            field = match.group(1).strip().lower()
            if field not in FIELDS:
                problems.append(f"{items[-1]['id']}: unknown field {match.group(1)!r}, expected one of {list(FIELDS)}")
            elif field in items[-1]:
                problems.append(f"{items[-1]['id']}: {field!r} is there twice")
            items[-1][field] = match.group(2).strip()
        elif line.strip() and field:
            items[-1][field] = f"{items[-1][field]}\n{line.strip()}".strip()
        elif line.strip():
            problems.append(f"{items[-1]['id']}: {line.strip()[:60]!r} belongs to no field")
    if not items and not none:
        problems.append("no `## <id>` finding: write `None.` when the review found nothing")
    return items, problems


def section(text: str, name: str):
    """The lines of `## <name>`, or None when it is not there."""
    match = re.search(rf"^## {re.escape(name)}[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1).splitlines() if match else None


def traceability(text: str):
    """[(`003 #1`, what, rest)] of the plan's `## Review traceability`, or None without the section (older plans).
    `what` is fix, enough, question or out of scope; None for a line in another form."""
    lines = section(text, TRACE)
    if lines is None:
        return None
    result = []
    for line in lines:
        match = TRACED.match(line.strip())
        if match:
            result.append((match.group(1), match.group(2) or match.group(4), match.group(3) or match.group(5)))
        elif re.match(r"- \d{3,} #\d+", line):
            result.append((re.match(r"- (\d{3,} #\d+)", line).group(1), None, line.strip()))
    return result


def accepted(text: str) -> dict:
    """`003 #1` -> its criteria: the earlier findings this plan fixes. An older plan: those its milestones cite."""
    traced = traceability(text)
    if traced is not None:
        return {ref: rest for ref, what, rest in traced if what == "fix"}
    return {ref: "" for ref in re.findall(r"\b\d{3,} #\d+", "\n".join(section(text, "Milestones") or []))}


def accepted_findings(review: str, plan: str, number: str) -> str:
    lines = [line for line in section(review, "Findings") or [] if line.startswith("- ")]
    wanted = accepted(plan)
    kept = [f"- {number} #{index}{' (' + wanted[ref] + ')' if wanted[ref] else ''}: {line[2:]}"
            for index, line in enumerate(lines, 1) if (ref := f"{number} #{index}") in wanted]
    return "\n".join([f"# Review {number}: the findings accepted into this plan", "", *(kept or ["None."])]) + "\n"


def project_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def load(project: Path, number: str) -> tuple:
    path = project / "loc" / "state" / f"{number}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise Refused(f"loc/state/{number}.json cannot be read: {error}") from None
    if not isinstance(data, dict) or data.get("phase") != "qa":
        raise Refused(f"loc/state/{number}.json is not in `phase: qa`: loc-qa runs only within loc-orchestrate")
    return path, data


def save(path: Path, data: dict) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    os.replace(temporary, path)


def now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def plan_text(project: Path, data: dict) -> str:
    path = project / str(data.get("plan"))
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise Refused(f"the plan {data.get('plan')} cannot be read: {error}") from None


def blind_plan(text: str) -> str:
    """The plan without the sections that say what a review found."""
    kept, hidden = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            hidden = line[3:].strip() in HIDDEN
            if hidden:
                kept += [line, "(hidden until the independent tests are saved)", ""]
        if not hidden:
            kept.append(line)
    return "\n".join(kept) + "\n"


def mark_saved(project: Path, path: Path, data: dict, tests: list, none: str) -> dict:
    if data.get("independent_tests_saved"):
        return {"independent_tests_saved": data["independent_tests_saved"], "again": True}
    marker = {"at": now()}
    if none is not None:
        if len(none.split()) < 3:
            raise Refused("--none needs the reason, 3 words or more")
        marker["none"] = none
    else:
        missing = [name for name in tests if not (project / name).is_file()]
        if missing:
            raise Refused(f"not saved yet, no such file: {', '.join(missing)}")
        marker["tests"] = [name.replace("\\", "/") for name in tests]
    data["independent_tests_saved"] = marker
    save(path, data)
    return {"independent_tests_saved": marker, "again": False}


def source_review(project: Path, text: str, number: str) -> str:
    source = re.search(r"^\*\*Source:\*\*(.*)$", text, re.M)
    if number not in {match.group(1) for match in REVIEW.finditer(source.group(1) if source else "")}:
        raise Refused(f"the plan names no source review {number}: only the reviews it was made from are read")
    for folder in ("loc/inbox", "loc/inbox/done"):
        for path in sorted((project / folder).glob(f"{number}-*.md")):
            if REVIEW.fullmatch(path.name):
                return path.relative_to(project).as_posix()
    raise Refused(f"review {number} is neither in loc/inbox/ nor in loc/inbox/done/")


def read(project: Path, path: Path, data: dict, number: str, review: str) -> str:
    if not data.get("independent_tests_saved"):
        raise Refused("the independent tests are not saved yet: write them first, then "
                      f"qa_state.py saved --plan {number} --tests <files>; findings stay closed until then")
    if review:
        rel = source_review(project, plan_text(project, data), review)
    else:
        gate = (data.get("gates") or {}).get("review")
        rel = gate.get("findings") if isinstance(gate, dict) else None
        if not rel:
            raise Refused("gates.review names no findings file: there was nothing to review")
    try:
        text = (project / rel).read_text(encoding="utf-8-sig")
    except OSError as error:
        raise Refused(f"{rel} cannot be read: {error}") from None
    reads = data.setdefault("first_reads", {})
    if rel not in reads:
        reads[rel] = now()
        save(path, data)
    return accepted_findings(text, plan_text(project, data), review) if review else text


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "saved", "read"):
        sub = commands.add_parser(name)
        sub.add_argument("--plan", required=True, help="the plan's number")
        if name == "saved":
            what = sub.add_mutually_exclusive_group(required=True)
            what.add_argument("--tests", nargs="+")
            what.add_argument("--none")
        elif name == "read":
            sub.add_argument("--review", help="the number of a source review")
    args = parser.parse_args()
    project = project_dir()
    try:
        path, data = load(project, args.plan)
        if args.command == "plan":
            text = plan_text(project, data)
            print(text if data.get("independent_tests_saved") else blind_plan(text), end="")
        elif args.command == "saved":
            print(json.dumps(mark_saved(project, path, data, args.tests, args.none), indent=2, ensure_ascii=False))
        else:
            print(read(project, path, data, args.plan, args.review), end="")
    except Refused as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
