#!/usr/bin/env python3
"""The memory of one standalone review (loc-review): its scopes, batches, checks, findings and verdicts.

    review_run.py start --scopes loc/tmp/review-scopes.json

The file: {"slug": "<few words>", "level": "low|medium|high|max", "source": "<what is reviewed>", "scopes": [...]}, each
scope {"name", "requirements"} and, when it has a diff, "from" ("empty": whole files, also on a clean tree) with
optional "to", "paths", "exclude", or "plan": "018" (what that plan recorded). `walkthroughs`, `patterns` and
`run-tests` have no diff. A scope of over 150 files is split by top-level directory, then by subdirectory, then
into lists of files; nobody is asked to narrow it. Every selected file is read or named with its reason.
`status` in the output:

    ready                 a new run: give `run` to the reviewer
    continue              the same review was cut and its code has not changed: the same `run` goes on
    stopped: empty scope  nothing to review in any scope: no run, no reviewer, no file

    review_run.py resume --review <NNN>    an incomplete review goes on: only what is missing

The reviewer, always with --run <run>; `next_action` in every output says what follows:

    next
    add     --check <part>/<name>    one more check: run-tests/<layer>, <batch>/design-critic
    done    --check <id> --findings <file>    a JSON list, [] for none: {"file": "a.py:12", "category":
            "Blocking|Non-blocking|Suggestion|Unrealistic", "problem", "fix", "check":
            "confirmed|needs_validation|rejected", "why"}; saved before the next batch may start
    missing --check <id> --error "<why it has no result>"    never for an agent: lost_report.py counts its attempts,
            with `--store <run> --task <check id>` (the judge: `--task judge`), and a failed round is missing by itself
    merge   --into F1 --from F3,F7    duplicates, before the judge
    judge   --verdicts <file>    a JSON list {"id": "F1", "line": "Judge: fix|enough|question|challenges D-NN — <reason>"};
            the last two end with "; settled: <the line of pre_user.py, or the question file>"
    finish  --title "<what was reviewed>"    writes the one review file, or updates the same one; `status` is
            `done`, `done — no findings` (no file, or the resumed one moved to done/) or `incomplete`

The run is `loc/state/review/<slug>.json`. Prints JSON; exit 1 with `error` when a step is refused, nothing changed.
"""

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lost_report  # noqa: E402
from lost_report import Refused, one_line  # noqa: E402
from next_number import TEMPLATES, next_number, slugify  # noqa: E402
from review_diff import (diff_text, matches, selected_files, skipped_files, skipped_lines,  # noqa: E402
                         start_point)
from snapshot import git, snapshot  # noqa: E402

BATCH = 150  # files one round of reviewers can hold
LEVELS = ("low", "medium", "high", "max")
CATEGORIES = ("Blocking", "Non-blocking", "Suggestion", "Unrealistic")
CHECKED = ("confirmed", "needs_validation", "rejected")
NO_DIFF = {"walkthroughs": ["researcher", "rubber-duck"], "patterns": ["entries"], "run-tests": ["layers"]}
AGENTS = ("rubber-duck", "code-review", "design-critic", "researcher")
SOURCES = {"invariants-patterns": "invariant", "design-critic": "design", "large-files": "review"}
VERDICT = re.compile(r"Judge: (fix|enough|question|challenges D-\d+) — \S")
CLEAN = "done — no findings"
RUNS = Path("loc") / "state" / "review"


# The scopes and their batches

def groups(files: list, prefix: str = "") -> list:
    """[(directory, files)], each at most BATCH files: whole directories first, a list of files only at the end."""
    here, below = [], {}
    for path in files:
        head, slash, _ = path[len(prefix):].partition("/")
        if slash:
            below.setdefault(prefix + head + "/", []).append(path)
        else:
            here.append(path)
    result = [(prefix or ".", here[i:i + BATCH]) for i in range(0, len(here), BATCH)]
    for folder in sorted(below):
        inside = below[folder]
        result += [(folder, inside)] if len(inside) <= BATCH else groups(inside, folder)
    return result


def batches_of(files: list) -> list:
    if not files:
        return []
    return [(".", files)] if len(files) <= BATCH else groups(files)


def names(path: str, given: str) -> bool:
    folder = given.rstrip("/")
    return folder in (".", path) or path.startswith(folder + "/") or matches(path, given)


def exists(project: Path, revision: str) -> bool:
    try:
        return bool(git(["rev-parse", "--verify", "-q", f"{revision}^{{commit}}"], project))
    except RuntimeError:
        return False


def plan_range(project: Path, number: str) -> tuple:
    """(from, to) as the plan's run recorded them; `to` is None while the run still goes on."""
    path = project / "loc" / "state" / f"{number}.json"
    if not path.is_file():
        raise Refused(f"plan {number}: no loc/state/{number}.json, so nothing says what it changed")
    state = json.loads(path.read_text(encoding="utf-8-sig"))
    points = [item for item in state.get("milestones", []) if item.get("start")]
    commit = str(state.get("commit") or "")
    if not (re.fullmatch(r"[0-9a-f]{7,40}", commit) and exists(project, commit)):
        commit = ""
    if points and exists(project, points[0]["start"]):
        start = points[0]["start"]
    elif commit:
        start = f"{commit}^"  # git removes old snapshots; the plan's commit stays
    else:
        raise Refused(f"plan {number}: neither its first snapshot nor its commit is in git any more")
    if state.get("phase") != "done":
        return start, None
    return start, commit or next((item["end"] for item in reversed(points) if item.get("end")), None)


def is_binary(project: Path, start: str, end: str, path: str) -> bool:
    out = git(["diff", "--numstat", "--no-renames", start, end, "--", f":(literal){path}"], project)
    return out.startswith("-\t-\t")


def scope_parts(project: Path, scope: dict, slug: str, now: str) -> list:
    """The batches of one scope with a diff; fills in what the scope selected. `now`: a snapshot of the tree."""
    paths, exclude = scope.get("paths"), scope.get("exclude") or []
    start, end = plan_range(project, scope["plan"]) if scope.get("plan") else (scope["from"], scope.get("to"))
    scope["pinned"] = bool(end)
    start, end = start_point(project, start), end or now
    selected = selected_files(project, start, end, paths, exclude)
    named = [path for path in paths or [] if path in selected]
    scope.update({"from": start, "to": end, "selected": len(selected),
                  "unmatched": [path for path in paths or [] if not any(names(name, path) for name in selected)]})
    skipped = {item["file"]: item for item in skipped_files(project, end, selected)}
    parts = []
    for number, (folder, files) in enumerate(batches_of(selected), 1):
        name = f"{scope['name']}-{number:02d}"
        large, by_rule = [], []
        for path in (path for path in files if path in skipped):
            if path in named:
                large.append(path)  # the user asked for this very file
            elif skipped[path]["reason"] != "over 100 KB":
                by_rule.append(skipped[path])
            elif is_binary(project, start, end, path):
                by_rule.append({**skipped[path], "reason": "binary"})
            else:
                large.append(path)
        read = [path for path in files if path not in skipped]
        checks = (["rubber-duck", "code-review"] if read else []) + (["large-files"] if large else [])
        parts.append({"id": name, "kind": "batch", "scope": scope["name"], "directory": folder, "files": read,
                      "large": large, "by_rule": by_rule, "diff": f"loc/review/{slug}-{name}.diff",
                      "text": skipped_lines([skipped[path] for path in files if path in skipped])
                      + diff_text(project, start, end, read), "checks": new_checks(name, checks)})
    return parts


def new_checks(part: str, given: list) -> list:
    return [{"id": f"{part}/{name}", "status": "open"} for name in given]


def has_patterns(project: Path) -> bool:
    path = project / "loc" / "PATTERNS.md"
    return path.is_file() and bool(re.search("[✅❌]", path.read_text(encoding="utf-8", errors="replace")))


def read_scopes(path: Path) -> dict:
    spec = json.loads(path.read_text(encoding="utf-8-sig"))
    if not (isinstance(spec, dict) and isinstance(spec.get("scopes"), list) and spec["scopes"]
            and all(isinstance(scope, dict) for scope in spec["scopes"])):
        raise Refused("expected an object with `scopes`, a list with at least one")
    for key in ("slug", "source"):
        if not one_line(spec.get(key) or ""):
            raise Refused(f"`{key}` is empty")
    if spec.get("level") not in LEVELS:
        raise Refused(f"`level` is one of {', '.join(LEVELS)}")
    seen = set()
    for scope in spec["scopes"]:
        name = str(scope.get("name") or "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name in seen or name == "shared":
            raise Refused(f"scope `{name}`: a name of its own, lower-case letters, digits and hyphens")
        seen.add(name)
        if not one_line(scope.get("requirements") or ""):
            raise Refused(f"scope `{name}`: `requirements` is empty")
        if name in NO_DIFF:
            continue
        if bool(scope.get("from")) == bool(scope.get("plan")):
            raise Refused(f"scope `{name}`: give `from` or `plan`")
        if scope.get("paths") == []:
            raise Refused(f"scope `{name}`: an empty `paths` would review the whole project")
    return spec


def same_code(project: Path, run: dict, now: str) -> bool:
    if all(scope.get("pinned") for scope in run["scopes"]):
        return True
    return exists(project, run["tree"]) and not selected_files(project, run["tree"], now)


def start(project: Path, given: Path) -> dict:
    spec = read_scopes(project / given)
    slug, now = slugify(spec["slug"]) or "review", snapshot(project)
    asked = [{key: scope[key] for key in sorted(scope)} for scope in spec["scopes"]]
    name, path, number = slug, project / RUNS / f"{slug}.json", 1
    while path.is_file():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old.get("status") == "running" and not old.get("review"):
            if (old["asked"], old["level"], old["source"]) == (asked, spec["level"], spec["source"]) \
                    and same_code(project, old, now):
                return {"status": "continue", **brief(project, path, old)}
            break
        if old.get("status") == "done":
            break
        number += 1  # an incomplete review keeps its run: its number resumes it
        name = f"{slug}-{number}"
        path = project / RUNS / f"{name}.json"
    parts, scopes = [], []
    for scope in spec["scopes"]:
        scope = dict(scope)
        if scope["name"] in NO_DIFF:
            found = [] if scope["name"] == "patterns" and not has_patterns(project) else [
                {"id": scope["name"], "kind": scope["name"], "scope": scope["name"],
                 "checks": new_checks(scope["name"], NO_DIFF[scope["name"]])}]
        else:
            found = scope_parts(project, scope, name, now)
        scope["batches"] = len(found)
        scope["empty"] = not found
        parts += found
        scopes.append(scope)
    if not parts:
        return {"status": "stopped: empty scope", "scopes": [short(scope) for scope in scopes],
                "next_action": "Say that nothing in the scope has content to review; start no reviewer."}
    last = max((i for i, part in enumerate(parts) if part["kind"] == "batch"), default=None)
    if last is not None:
        parts.insert(last + 1, {"id": "shared", "kind": "shared", "scope": "all",
                                "checks": new_checks("shared", ["invariants-patterns"])})
    for part in parts:
        if part["kind"] == "batch":
            out = project / part["diff"]
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(part.pop("text").encode("utf-8"))
    run = {"status": "running", "level": spec["level"], "source": one_line(spec["source"]), "asked": asked,
           "created": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "tree": now, "review": None,
           "scopes": scopes, "parts": parts, "findings": [], "lost": []}
    save(path, run)
    return {"status": "ready", **brief(project, path, run)}


def short(scope: dict) -> dict:
    return {key: scope[key] for key in ("name", "selected", "batches", "empty", "unmatched") if scope.get(key) is not None}


def brief(project: Path, path: Path, run: dict) -> dict:
    return {"run": path.relative_to(project).as_posix(), "level": run["level"], "source": run["source"],
            "scopes": [short(scope) for scope in run["scopes"]], "next_action": next_action(run, project, path)}


# The run

def save(path: Path, run: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def lost(run: dict, task: str):
    """The failed round of this task, unless a resume opened it again."""
    record = lost_report.latest(run.get("lost", [])[run.get("resumed_from", 0):], task)
    return record if record and record["status"] == "failed" else None


def is_open(run: dict, check: dict) -> bool:
    return check["status"] == "open" and not lost(run, check["id"])


def checks(run: dict) -> list:
    return [check for part in run["parts"] for check in part["checks"]]


def find_check(run: dict, name: str) -> dict:
    for check in checks(run):
        if check["id"] == name:
            return check
    raise Refused(f"no check `{name}`: {', '.join(check['id'] for check in checks(run))}")


def unjudged(run: dict) -> list:
    return [finding for finding in run["findings"] if not finding.get("judge")]


def next_action(run: dict, project: Path, path: Path) -> str:
    if run["status"] != "running":
        return f"Finished: {run['status']}."
    for part in run["parts"]:
        due = [check["id"] for check in part["checks"] if is_open(run, check)]
        if due:
            text = f"Do {', '.join(due)}"
            if part["kind"] == "batch":
                text += f" ({len(part['files'])} files of {part['directory']}, diff {part['diff']}"
                text += f"; read in parts: {', '.join(part['large'])})" if part["large"] else ")"
            text += "; save each with `done` before anything of the next part"
            again = [name for name in due if lost_report.latest(run.get("lost", []), name)]
            break
    else:
        waiting = [finding["id"] for finding in unjudged(run)]
        if not waiting or lost(run, "judge"):
            return "Run `finish`."
        text = f"Merge duplicates, then one call of the judge for {', '.join(waiting)}; save it with `judge`"
        again = ["judge"] if lost_report.latest(run.get("lost", []), "judge") else []
    if again and run.get("resumed_from"):
        text += f". Lost before the resume: {', '.join(again)}; a new loss is reported with --resumed"
    return text + "."


def add(run: dict, name: str) -> None:
    part_id, _, what = name.partition("/")
    part = next((part for part in run["parts"] if part["id"] == part_id), None)
    if not part or not what or not (part["kind"] == "run-tests" or (part["kind"] == "batch" and what == "design-critic")):
        raise Refused("add takes run-tests/<layer> or <batch>/design-critic")
    if any(check["id"] == name for check in part["checks"]):
        raise Refused(f"`{name}` is there already")
    part["checks"].append({"id": name, "status": "open"})


def read_list(path: Path) -> list:
    items = json.loads(path.read_text(encoding="utf-8-sig"))
    if not (isinstance(items, list) and all(isinstance(item, dict) for item in items)):
        raise Refused(f"{path.name}: expected a JSON list of objects")
    return items


def done(run: dict, name: str, given: list) -> None:
    check = find_check(run, name)
    if check["status"] == "done":
        raise Refused(f"`{name}` is done already: it is not repeated")
    for part in run["parts"]:
        if check in part["checks"]:
            break
        waiting = [item["id"] for item in part["checks"] if is_open(run, item)]
        if waiting:
            raise Refused(f"finish and save {', '.join(waiting)} first")
    if name == "run-tests/layers" and len(part["checks"]) == 1:
        raise Refused("no layer was added: `add` each one, or `missing` with why there is none")
    role = name.split("/", 1)[1]
    source = {"walkthroughs": "walkthrough", "run-tests": "tests"}.get(part["kind"], SOURCES.get(role, role))
    found = []
    for number, item in enumerate(given, 1):
        item = {key: one_line(item.get(key) or "") for key in ("file", "category", "problem", "fix", "check", "why")}
        category = next((known for known in CATEGORIES if known.lower() == item["category"].lower()), None)
        if not (item["file"] and item["problem"] and category and item["check"] in CHECKED):
            raise Refused(f"finding {number}: needs file, problem, a category ({', '.join(CATEGORIES)}) and "
                          f"check ({', '.join(CHECKED)})")
        if item["check"] == "rejected" and not item["why"]:
            raise Refused(f"finding {number}: `rejected` needs its `why`")
        found.append({**item, "category": category, "sources": [source]})
    first = run.setdefault("numbered", 0) + 1
    for number, item in enumerate(found, first):
        run["findings"].append({"id": f"F{number}", **item})
    run["numbered"] += len(found)
    check.pop("error", None)
    check["status"] = "done"


def missing(run: dict, name: str, error: str) -> None:
    check = find_check(run, name)
    if check["status"] == "done":
        raise Refused(f"`{name}` is done already")
    if name.split("/", 1)[1] in AGENTS and not name.startswith("run-tests/"):
        raise Refused(f"a lost report of an agent goes through lost_report.py, --task {name}: its attempts first")
    if not one_line(error):
        raise Refused("--error says why there is no result")
    check.update(status="missing", error=one_line(error))


def finding(run: dict, name: str) -> dict:
    for item in run["findings"]:
        if item["id"] == name:
            return item
    raise Refused(f"no finding {name}")


def merge(run: dict, into: str, others: list) -> None:
    target = finding(run, into)
    for name in others:
        item = finding(run, name)
        if item is target or item.get("judge"):
            raise Refused(f"{name} has its verdict or is the target: merge the newer one into it")
        target["sources"] += [source for source in item["sources"] if source not in target["sources"]]
        run["findings"].remove(item)


def judge(run: dict, given: list) -> None:
    waiting = [check["id"] for check in checks(run) if is_open(run, check)]
    if waiting:
        raise Refused(f"the judge gets one list, once every check is done; open: {', '.join(waiting)}")
    for item in given:
        target, line = finding(run, str(item.get("id"))), one_line(item.get("line") or "")
        if target.get("judge"):
            raise Refused(f"{target['id']} has its verdict already: it is not judged again")
        match = VERDICT.match(line)
        if not match:
            raise Refused(f"{target['id']}: expected `Judge: fix|enough|question|challenges D-NN — <reason>`")
        if match.group(1) not in ("fix", "enough") and not re.search(r"; settled: \S", line):
            raise Refused(f"{target['id']}: a {match.group(1)} goes through pre_user.py first; end the line with "
                          "`; settled: <its line, or the question file>`")
        target["judge"] = line


# The review file

def to_plan(item: dict) -> bool:
    """False only for what the judge let go and nothing in the code or its use stands behind."""
    return not (item.get("judge", "").startswith("Judge: enough")
                and (item["check"] == "rejected" or item["category"] == "Unrealistic"))


def finding_line(item: dict) -> str:
    text = f"- **[{item['category']}]** `{item['file']}` — {item['problem']}"
    if item["fix"]:
        text += f" → {item['fix']}"
    if item["check"] != "confirmed":
        text += f" ({item['check']}{': ' + item['why'] if item['why'] else ''})"
    return f"{text} {' '.join(f'[{source}]' for source in item['sources'])} {item.get('judge') or 'Judge: no verdict yet'}"


def scope_text(run: dict) -> str:
    lines = [f"level: {run['level']}"]
    for scope in run["scopes"]:
        text = f"- {scope['name']}: "
        if scope["empty"]:
            text += "nothing in it"
        elif scope["name"] in NO_DIFF:
            text += "no diff"
        else:
            text += f"{scope['selected']} files, {scope['from'][:12]}..{scope['to'][:12]}, {scope['batches']} batch(es)"
        lines.append(f"{text}; requirements: {one_line(scope['requirements'])}")
    reasons = {}
    for item in (item for part in run["parts"] for item in part.get("by_rule", [])):
        reasons.setdefault(item["reason"], []).append(item["file"])
    lines += [f"- not read, {reason}: {', '.join(files)}" for reason, files in sorted(reasons.items())]
    return "\n".join(lines)


def missing_lines(run: dict, rel: str) -> list:
    lines = []
    for part in run["parts"]:
        for check in part["checks"]:
            record = lost(run, check["id"])
            if check["status"] == "done":
                continue
            where = f"`{check['id']}`"
            if part["kind"] == "batch":
                where += f" (batch {part['id']}: {len(part['files']) + len(part['large'])} files of `{part['directory']}`)"
            why = lost_report.summary(record) if record else f"last error: {check.get('error', 'not run')}"
            lines.append(f"- {where}: {why}")
    waiting = [item["id"] for item in unjudged(run)]
    if waiting:
        record = lost(run, "judge")
        lines.append(f"- `judge`: no verdict for {len(waiting)} finding(s) under `## Findings`: "
                     + (lost_report.summary(record) if record else "not run"))
    if lines:
        covered = ", ".join(check["id"] for check in checks(run) if check["status"] == "done") or "nothing"
        lines += [f"- Covered: {covered}; {len(run['findings']) - len(waiting)} finding(s) with a verdict",
                  f"- Next action: `loc-review <the number of this file>`: only the above, from `{rel}`"]
    return lines


def put_section(text: str, heading: str, body: str) -> str:
    """The section with this body, before `## Resolution` when it is new; an empty body removes it."""
    pattern = re.compile(rf"^## {re.escape(heading)}[ \t]*\n.*?(?=^## |\Z)", re.S | re.M)
    block = f"## {heading}\n{body}\n\n" if body else ""
    if pattern.search(text):
        return pattern.sub(lambda _: block, text, count=1)
    if not block:
        return text
    at = text.find("## Resolution")
    return text[:at] + block + text[at:] if at >= 0 else f"{text.rstrip()}\n\n{block}"


def write_review(project: Path, run: dict, title: str, status: str, gaps: list) -> str:
    if run["review"]:
        path = project / run["review"]
        if not path.is_file():  # moved by hand meanwhile
            path = find_review(project, path.name.split("-", 1)[0])
        text = path.read_text(encoding="utf-8-sig")
    else:
        number = next_number(project)
        path = project / "loc" / "inbox" / f"{number}-review-{slugify(title) or 'review'}.md"
        text = (TEMPLATES / "review.md").read_text(encoding="utf-8")
        for key, value in {"{NNN}": number, "{TITLE}": one_line(title), "{SOURCE}": run["source"], "{BY}": "loc-review",
                           "{DATE}": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}.items():
            text = text.replace(key, value)
        text = put_section(text, "Resolution", "").rstrip() + "\n\n## Resolution\n"
    text = re.sub(r"^\*\*Status:\*\*.*$", lambda _: f"**Status:** {status}", text, count=1, flags=re.M)
    text = put_section(text, "Scope", scope_text(run))
    text = put_section(text, "Findings", "\n".join(finding_line(item) for item in run["findings"])
                       or ("None in what was covered." if gaps else "None."))
    text = put_section(text, "Missing coverage", "\n".join(gaps))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if status == CLEAN and path.parent.name != "done":
        target = path.parent / "done" / path.name
        target.parent.mkdir(exist_ok=True)
        os.replace(path, target)
        path = target
    return path.relative_to(project).as_posix()


def finish(project: Path, path: Path, run: dict, title: str) -> dict:
    waiting = [check["id"] for check in checks(run) if is_open(run, check)]
    if waiting:
        raise Refused(f"still open: {', '.join(waiting)}; do them, or record why there is no result")
    if unjudged(run) and not lost(run, "judge"):
        raise Refused(f"no verdict yet: {', '.join(item['id'] for item in unjudged(run))}; the judge gets every finding")
    gaps = missing_lines(run, path.relative_to(project).as_posix())
    status = "incomplete" if gaps else "done" if any(to_plan(item) for item in run["findings"]) else CLEAN
    if status != CLEAN or run["review"]:
        run["review"] = write_review(project, run, title, status, gaps)
    run["status"] = "incomplete" if gaps else "done"
    return {"status": status, **({"path": run["review"]} if run["review"] else {}), "missing": gaps}


def find_review(project: Path, number: str) -> Path:
    for folder in ("loc/inbox", "loc/inbox/done"):
        for path in sorted((project / folder).glob(f"{number}-*.md")):
            if re.match(r"\d+-(?:U-)?review-", path.name):
                return path
    raise Refused(f"no review {number} in loc/inbox/ or loc/inbox/done/")


def resume(project: Path, number: str) -> tuple:
    review = find_review(project, number)
    for path in sorted((project / RUNS).glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        if run.get("review") and Path(run["review"]).name == review.name:
            break
    else:
        raise Refused(f"review {number} has no saved run: review the scope it names again, as a new review")
    if run["status"] == "done":
        raise Refused(f"review {number} is complete: nothing is missing")
    for check in checks(run):
        if check["status"] == "missing":
            check["status"] = "open"
    run["resumed_from"] = len(run.get("lost", []))
    run["status"] = "running"
    return path, run


def run_path(project: Path, given: str) -> Path:
    path = (project / given).resolve()
    if path.parent != (project / RUNS).resolve() or not path.is_file():
        raise Refused(f"--run {given}: the run `start` or `resume` printed, in {RUNS.as_posix()}/")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("start").add_argument("--scopes", type=Path, required=True)
    commands.add_parser("resume").add_argument("--review", required=True)
    step = {name: commands.add_parser(name) for name in ("next", "add", "done", "missing", "merge", "judge", "finish")}
    for command in step.values():
        command.add_argument("--run", required=True)
    for name in ("add", "done", "missing"):
        step[name].add_argument("--check", required=True)
    step["done"].add_argument("--findings", type=Path, help="a JSON list of the findings; [] when there are none")
    step["missing"].add_argument("--error", required=True)
    step["merge"].add_argument("--into", required=True)
    step["merge"].add_argument("--from", dest="others", required=True, help="F3,F7")
    step["judge"].add_argument("--verdicts", type=Path, required=True)
    step["finish"].add_argument("--title", required=True)
    args = parser.parse_args()
    project = args.project.resolve()
    try:
        if args.command == "start":
            out = start(project, args.scopes)
        elif args.command == "resume":
            path, run = resume(project, args.review)
            save(path, run)
            out = {"status": "resumed", "review": run["review"], **brief(project, path, run)}
        else:
            path = run_path(project, args.run)
            run = json.loads(path.read_text(encoding="utf-8"))
            if args.command != "next" and run["status"] != "running":
                raise Refused(f"the run is finished ({run['status']}): an incomplete one goes on with `resume`")
            out = {}
            if args.command == "add":
                add(run, args.check)
            elif args.command == "done":
                if not args.findings:
                    raise Refused("--findings is needed: a file with [] says that there are none")
                done(run, args.check, read_list(project / args.findings))
            elif args.command == "missing":
                missing(run, args.check, args.error)
            elif args.command == "merge":
                merge(run, args.into, [name.strip() for name in args.others.split(",")])
            elif args.command == "judge":
                judge(run, read_list(project / args.verdicts))
            elif args.command == "finish":
                out = finish(project, path, run, args.title)
            if args.command != "next":
                save(path, run)
            out = {**out, "findings": [item["id"] for item in run["findings"]],
                   "next_action": next_action(run, project, path)}
    except (Refused, RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"error": f"{error}"}, ensure_ascii=True))
        return 1
    print(json.dumps(out, ensure_ascii=True, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
