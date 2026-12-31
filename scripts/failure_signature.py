#!/usr/bin/env python3
"""The canonical signature of a failing test, and the record of it that a hot file keeps.

    failure_signature.py --keys
    failure_signature.py --record loc/tmp/failure.json

One failing test is one record, a JSON object with the keys `--keys` prints. `--record` checks it, works out
its signature and says which open file of `loc/inbox/` already owns the same failure. It writes nothing:
`leftover.py --record` does.

The signature is the test's stable id, the failing assertion or exception type and a digest of the normalized
message. The normalizer removes only volatile data: timestamps, line and column numbers, temporary or
run-specific paths, run identifiers and memory addresses. Error codes, expected and actual values and every
other detail stay: a detail wrongly removed hides a new defect, one wrongly kept only adds a record.
The raw output is never changed; only signatures are compared.

pytest and unittest output is read by the script, so two callers never copy a message differently. For any
other runner the record's `failure` holds the failure copied from `raw_output`.

Prints JSON {"signature", "test", "known_in": "loc/inbox/031-U-user-plan-030.md" or null}. Exit 1 with
{"error", "problems"} when the record is incomplete, 2 on a bad argument.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

# key, its label in the hot file, what it holds
FIELDS = (
    ("test", "failing test", "the test's id as its runner prints it"),
    ("test_path", "test path", "the test file"),
    ("command", "command", "the command that runs this test"),
    ("failure", "failure", "the type and message copied from the output; left out for pytest and unittest"),
    ("message", "failure message", ""),
    ("signature", "signature", ""),
    ("expected", "expected behavior", "what the test expects, by which criterion or requirement"),
    ("related_files", "related files", "a list: the files the failure is about"),
    ("overlap_scope", "overlap scope", "the behaviour or module whose change touches this failure"),
    ("source", "source", "the work item; left out with --plan or --source"),
    ("evidence", "evidence", "when and on what it was seen; the judge's word and reason, if any"),
    ("next_action", "recommended next action", "what to do about it"),
    ("quick_item", "source quick item", "loc-debug only: the bug in the user's words"),
    ("ruled_out", "hypotheses ruled out", "loc-debug only: each with its check and result"),
    ("test_text", "complete test text", "loc-debug only: the whole failing test"),
    ("raw_output", "raw output", "the unchanged output; or `raw_file`, the path of a file that holds it"),
)
LABELS = {label: key for key, label, _ in FIELDS}
DEBUG_ONLY = ("quick_item", "ruled_out", "test_text")
OPTIONAL = ("message",)  # an assertion may fail without one
DEBUG_SOURCE = ("quick ", "loc-debug")  # the second: files of older runs
HOT_NAME = re.compile(r"\d{3,}-(?:U-)?(?:user|stuck)-[^/\\]+\.md$")

ANSI = re.compile(r"(?:\x1b|\^\[)\[[0-9;?]*[A-Za-z]")  # `gh` prints the escape character as `^[`
CODE_FILE = (r"\.(?:py|pyi|js|jsx|ts|tsx|mjs|cjs|vue|svelte|go|rs|java|kt|kts|scala|rb|php|c|h|cc|cpp|hpp|cs|swift|m|"
             r"dart|ex|exs|lua|sh|bash|ps1|sql|html|css|scss|json|ya?ml|toml|md)")
PATH_TAIL = r"[^\s'\"<>|:*?,;()\[\]]*"
TEMP_ROOT = re.compile(
    r"(?:(?:[A-Za-z]:)?/Users/[^/\n'\"]+/AppData/Local/Temp|(?:[A-Za-z]:)?/Windows/Temp|(?:/private)?/var/folders/[^/\s]+/[^/\s]+/T"
    r"|(?:/private)?(?:/var)?/tmp)(?=[/\s'\"),:;]|$)(" + PATH_TAIL + ")", re.I)
RUNNER_ROOT = re.compile(r"(?:/home/runner/work|/Users/runner/work|\b[A-Za-z]:/a)/([\w.-]+)/\1(?=/)")
WINDOWS_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:\\[^\n'\"<>|*?]*")
GENERATED = re.compile(r"pytest-of-[^/]+|pytest-\d+|popen-gw\d+|tmp[._-]?[A-Za-z0-9_]{6,12}|[0-9a-f]{12,}|\d{5,}", re.I)
UUID = r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
RULES = [(re.compile(pattern, flags), to) for pattern, to, flags in (
    (r"\b\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:[.,]\d+)?)?(?:Z\b|[+-]\d\d:?\d\d\b)?", "<time>", 0),
    (r"^(\s*)\[?\d\d:\d\d:\d\d(?:[.,]\d+)?\]?(?=\s)", r"\1<time>", re.M),  # a log's prefix; elsewhere it may be a value
    (UUID, "<run>", re.I),
    (r"\bactions/runs/\d+(?:/job/\d+)?", "actions/runs/<run>", 0),
    (r"\b(run[ _-]?id|pid|process id)(\s*[=:]?\s*)\d+\b", r"\1\2<run>", re.I),
    (r"(<[^<>\n]* at )0x[0-9a-f]+", r"\1<address>", re.I),
    (r"\b(at |address\s*[=:]?\s*|addr\s*[=:]\s*|pointer\s*[=:]?\s*)0x[0-9a-f]{9,16}\b", r"\1<address>", re.I),
    (r"(" + CODE_FILE + r"):\d+(?::\d+)?\b", r"\1:<line>", re.I),
    (r"(" + CODE_FILE + r")\(\d+(?:,\s*\d+)?\)", r"\1(<line>)", re.I),
    (r"\b(line|column|col)(\s*:?\s+)\d+\b", r"\1\2<line>", re.I),
)]

CI_LINE = re.compile(r"^([^\t\n]*)\t([^\t\n]*)\t\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ?")
CAUSE = re.compile(r"^(?:During handling of the above exception, another exception occurred:"
                   r"|The above exception was the direct cause of the following exception:)$")
TYPED = re.compile(r"^([A-Za-z_][\w.]*)(?::(?:\s(.*))?)?$", re.S)
UNIT_HEAD = re.compile(r"^(?:FAIL|ERROR): (\S+) \(([^()]*)\)(.*)$")
TITLE = re.compile(r"^_+ (?=[^\s_]|\w)(.*?[^\s_].*?) _+$")
SECTION = re.compile(r"^=+ (.+?) =+$")
SESSION_END = re.compile(r"\b(?:passed|failed|errors?|skipped|no tests ran)\b.* in [\d.]+s")
SUMMARY = re.compile(r"^(?:SUB)?(?:FAILED|ERROR)((?:\([^)]*\)|\[[^\]]*\])*) (\S+?\.py\S*(?:::.+?)?)(?: - .*)?$")
PHASE = re.compile(r"^ERROR (?:at (?:setup|teardown) of|collecting) ")
PLACE = re.compile(r"^(\S.*?\.py):\d+:(?: ([A-Za-z_][\w.]*))?\s*$")
CAPTURED = re.compile(r"^-{3,} ?Captured .* ?-{3,}$")


def _temp(match: re.Match) -> str:
    kept = []
    for part in match.group(1).split("/"):
        stem, dot, end = part.partition(".")
        if GENERATED.fullmatch(part):
            continue
        if GENERATED.fullmatch(stem):
            part = f"<name>{dot}{end}"
        kept.append(re.sub(r"^(test_\w*?)\d+$", r"\1", part))
    return "<tmp>" + "/".join(kept if not kept or not kept[0] else ["", *kept])


def normalize(text: str) -> str:
    """The text without what changes from run to run; every other detail stays."""
    text = ANSI.sub("", text).replace("\r\n", "\n")
    text = WINDOWS_PATH.sub(lambda m: re.sub(r"\\+", "/", m.group(0)), text)
    text = RUNNER_ROOT.sub("<root>", TEMP_ROOT.sub(_temp, text))
    for pattern, to in RULES:
        text = pattern.sub(to, text)
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n"))


def stable_id(test: str) -> str:
    """One id for a test however its runner spells it: `tests/test_a.py::A::b[x/y]` is `tests.test_a.A.b[x/y]`."""
    name, bracket, rest = test.strip().partition("[")
    if re.search(r"\.py(?:::|$)", name):
        name = re.sub(r"\.py(?=::|$)", "", name.replace("\\", "/"), count=1).replace("::", ".").replace("/", ".")
    return name + bracket + rest


def signature(test: str, failure: str, message: str) -> str:
    digest = hashlib.sha256(normalize(message).encode("utf-8", "replace")).hexdigest()[:16]
    return f"{stable_id(test)} | {failure} | {digest}"


def _typed(text: str) -> tuple:
    first, _, rest = text.partition("\n")
    match = TYPED.match(first)
    if not match:
        return "", text
    return match.group(1), (match.group(2) or "") + (f"\n{rest}" if rest else "")


def _unittest(lines: list) -> list:
    found, i = [], 0
    while i < len(lines) - 1:
        head = UNIT_HEAD.match(lines[i + 1]) if re.fullmatch(r"={70}", lines[i]) else None
        if not head:
            i += 1
            continue
        start = i
        i += 2
        while i < len(lines) and not re.fullmatch(r"={70}", lines[i]) and not (
                re.fullmatch(r"-{70}", lines[i]) and i + 1 < len(lines) and re.match(r"Ran \d+ tests?", lines[i + 1])):
            i += 1
        name, where, rest = head.groups()
        test = name if "_FailedTest" in where else where if where.endswith(f".{name}") else f"{where}.{name}"
        body = lines[start + 2:i]
        rule = next((n for n, line in enumerate(body) if re.fullmatch(r"-{70}", line)), -1)
        body = body[rule + 1:]
        last = max((n for n, line in enumerate(body) if CAUSE.match(line)), default=-1)
        body = body[last + 1:]
        files = [m.group(1) for line in body for m in [re.match(r'  File "([^"]+)", line \d+', line)] if m]
        at = next((n for n, line in enumerate(body) if line.startswith("Traceback (")), -1) + 1
        while at < len(body) and (not body[at].strip() or body[at].startswith("  ")):
            at += 1
        end = next((n for n in range(at, len(body)) if body[n] in ("Stdout:", "Stderr:")), len(body))
        failure, message = _typed("\n".join(body[at:end]).rstrip("\n"))
        module = test.split(" ")[0].split(".")
        path = next((f"{'/'.join(module[:n])}.py" for n in range(len(module), 0, -1)
                     for file in files if f"/{normalize(file)}".replace("\\", "/").endswith(f"/{'/'.join(module[:n])}.py")), "")
        found.append({"test": test + rest.rstrip(), "test_path": path, "failure": failure or "failure",
                      "message": message, "files": files, "range": (start, i)})
    return found


def _pytest(lines: list) -> list:
    """The failures of every pytest run in the output; a run captured inside a failure is skipped."""
    level, levels = 0, []
    for line in lines:
        section = SECTION.match(line)
        ends = bool(section and SESSION_END.search(section.group(1)))
        if section and section.group(1) == "test session starts":
            level += 1
        levels.append(level)
        if ends:
            level = max(0, level - 1)
    heads = [n for n, line in enumerate(lines)
             if (m := SECTION.match(line)) and m.group(1) in ("FAILURES", "ERRORS", "short test summary info")]
    if not heads:
        return []
    outer = min(levels[n] for n in heads)
    own = [n for n in range(len(lines)) if levels[n] == outer]
    blocks, summary, zone = [], [], ""
    for n in own:
        line = lines[n]
        section, title = SECTION.match(line), TITLE.match(line)
        if section:
            zone = section.group(1)
        if (section or (title and zone in ("FAILURES", "ERRORS"))) and blocks and blocks[-1][2] is None:
            blocks[-1][2] = n
        if title and zone in ("FAILURES", "ERRORS"):
            blocks.append([title.group(1), n, None])
        named = SUMMARY.match(line) if zone == "short test summary info" else None
        if named:
            summary.append([named.group(2), named.group(1), n])
    found = []
    for title, start, end in blocks:
        end = len(lines) if end is None else end
        body = lines[start + 1:end]
        body = body[:next((n for n, line in enumerate(body) if CAPTURED.match(line)), len(body))]
        places = [m for line in body for m in [PLACE.match(line)] if m]
        files = [m.group(1) for m in places]
        marked = [n for n, line in enumerate(body) if re.match(r"^E(\s|$)", line)]
        first = marked[-1] if marked else 0
        while first - 1 in marked:
            first -= 1
        errors = [line[1:] for line in body[first:marked[-1] + 1]] if marked else []
        indent = min((len(line) - len(line.lstrip()) for line in errors if line.strip()), default=0)
        text = "\n".join(line[indent:].rstrip() for line in errors)
        kind = places[-1].group(2) if places and places[-1].group(2) else ""
        failure, message = _typed(text)
        if kind and failure.split(".")[-1] != kind.split(".")[-1]:
            failure, message = kind, text
        if not text:
            failure, message = kind or "error", "\n".join(body).strip("\n")
        elif not failure:
            failure = "AssertionError" if text.startswith("assert") else "error"
        name = PHASE.sub("", title)
        node, _, params = name.partition(" (")
        match = next((s for s in summary if _tail(s[0]) == _tail(node) or s[0] == node), None)
        if match and sum(_tail(s[0]) == _tail(node) for s in summary) > 1:  # one name in two files
            match = next((s for s in summary if _tail(s[0]) == _tail(node) and any(
                file.replace("\\", "/").endswith(s[0].split("::")[0]) for file in files)), match)
        if match:
            summary.remove(match)
            test, line_no = match[0], match[2]
        else:
            path = normalize(files[0]).replace("\\", "/").removeprefix("<root>/") if files else ""
            test, line_no = (f"{path}::" if path else "") + node.replace(".", "::"), None
        found.append({"test": test + (f" ({params}" if params else ""), "test_path": test.split("::")[0],
                      "failure": failure, "message": message, "files": files, "range": (start, end), "summary": line_no})
    for test, params, n in summary:  # no block (`--tb=no`)
        text = lines[n].split(" - ", 1)[1] if " - " in lines[n] else ""
        failure, message = _typed(text)
        found.append({"test": test + (f" {params}" if params else ""), "test_path": test.split("::")[0],
                      "failure": failure or "error", "message": message, "files": [], "range": (n, n + 1)})
    return found


def _tail(node: str) -> str:
    name, bracket, rest = node.partition("[")
    return ".".join(name.split("::")[1:] if "::" in name else [name]) + bracket + rest


def failures(raw: str) -> list:
    """Every failing test in pytest or unittest output, `raw` its own unchanged lines."""
    source = raw.split("\n")
    lines = [ANSI.sub("", CI_LINE.sub("", line)).rstrip("\r") for line in source]
    found = _pytest(lines) + _unittest(lines)
    for item in found:
        start, end = item.pop("range")
        kept = source[start:end]
        extra = item.pop("summary", None)
        if extra is not None:
            kept = kept + [source[extra]]
        item["raw"] = "\n".join(kept)
    return found


def ci_jobs(log: str) -> list:
    """The log of `gh run view --log-failed` by job: [(job, its lines)]."""
    jobs = {}
    for line in log.split("\n"):
        match = CI_LINE.match(line)
        if match:
            jobs.setdefault(match.group(1), []).append(line)
        elif line.strip() and not jobs:
            jobs.setdefault("", []).append(line)
        elif line.strip():
            jobs[next(reversed(jobs))].append(line)
    return list(jobs.items())


def ci_step(lines: list) -> tuple:
    """(command, unchanged lines, message) of the step that failed in a job no test runner's output explains."""
    plain = [ANSI.sub("", CI_LINE.sub("", line)).rstrip("\r") for line in lines]
    errors = [n for n, line in enumerate(plain) if line.startswith("##[error]")]
    end = errors[-1] + 1 if errors else len(plain)
    first = errors[0] if errors else end
    start = max((n for n in range(first) if plain[n].startswith("##[group]Run ")), default=0)
    command = plain[start].removeprefix("##[group]Run ") if plain[start].startswith("##[group]Run ") else ""
    body_at = next((n + 1 for n in range(start, end) if plain[n].startswith("##[endgroup]")), start)
    body = [line for line in plain[body_at:end] if line.strip()]
    named = [line for line in body if re.search(r"\b(?:errors?|fail(?:ed|ure|ures|s)?|fatal|exception)\b|error[:\[]", line, re.I)
             and not line.startswith("##[error]Process completed")]
    # A line that also gives how long it took differs in every run; it stays in the raw output.
    named = [line for line in named if not re.search(r"\d\.\d+ ?(?:s|ms|sec|seconds)\b", line)] or named
    return command, "\n".join(lines[start:end]), "\n".join(named or body[-20:])


def ci_failures(log: str, workflow: str, run: str, error: str = "") -> list:
    """The failures of one failed CI run as partial records, the same one in several jobs once.

    A job in which no test runner's output is recognised (a build, a linter) is one failure of its own. A run
    without a log is one named by its number: nothing shows that two such runs failed alike.
    """
    found = {}
    for job, lines in ci_jobs(log):
        command, step, message = ci_step(lines)
        command = command or f"the failed step of job {job}"
        items = [{"test": f["test"], "test_path": f["test_path"] or "not in the log", "failure": f["failure"],
                  "message": f["message"], "raw_output": f["raw"], "expected": f"the test passes in CI ({workflow})",
                  "files": [path for path in f["files"] if not re.search(r"site-packages|/lib/python", normalize(path))]}
                 for f in failures("\n".join(lines))]
        for item in items or [{"test": f"{workflow} / {job}", "test_path": f"the workflow {workflow}, job {job}",
                               "failure": "failed job", "message": message, "raw_output": step, "files": [],
                               "expected": "the job passes"}]:
            key = signature(item["test"], item["failure"], item["message"])
            found.setdefault(key, {**item, "command": command, "signature": key, "jobs": []})["jobs"].append(job)
    if not found:
        test, message = f"{workflow} / the whole run", f"log unavailable: {run}"
        found[""] = {"test": test, "test_path": f"the workflow {workflow}", "failure": "failed run", "message": message,
                     "command": f"gh run view {run} --log-failed", "raw_output": error or message, "files": [],
                     "expected": "the run passes", "signature": signature(test, "failed run", message), "jobs": ["?"]}
    for item in found.values():
        related = dict.fromkeys(normalize(path).replace("<root>/", "") for path in item.pop("files"))
        item["related_files"] = ", ".join(related) or item["test_path"]
        item["overlap_scope"] = f"what {item['test']} checks"
        item["next_action"] = "reproduce it with the command, then fix the cause"
        for key in ("raw_output", "message"):
            item[key] = item[key].replace("\r\n", "\n").replace("\r", "\n")
        item["signature"] = signature(item["test"], item["failure"], item["message"])
    return list(found.values())


def _empty(value) -> bool:
    text = str(value or "").strip()
    return not text or text.lower() == "none" or bool(re.fullmatch(r"<[^\n]*>|\{[A-Z_]+\}", text))


def problems(record: dict) -> list:
    """What a record lacks before it can own a failure."""
    debug = str(record.get("source") or "").startswith(DEBUG_SOURCE)
    found = [f"{key} is missing: {meaning or label}" for key, label, meaning in FIELDS
             if key not in OPTIONAL and (debug or key not in DEBUG_ONLY) and _empty(record.get(key))]
    if not found and record["signature"] != signature(record["test"], record["failure"], record.get("message", "")):
        found.append("signature does not follow from the test, its failure and its message")
    return found


def complete(record: dict) -> tuple:
    """(the record with its failure, message and signature worked out, what it lacks)."""
    done = {}
    for key, _, _ in FIELDS:
        value = record.get(key)
        if isinstance(value, list):
            value = ", ".join(str(part) for part in value)
        if value is not None:
            value = str(value).replace("\r\n", "\n").replace("\r", "\n")
            done[key] = value if key in ("raw_output", "test_text", "message") else value.strip()
    given = done.pop("failure", "")
    done.pop("message", None)
    done.pop("signature", None)
    found = []
    raw, test = done.get("raw_output", ""), done.get("test", "")
    if raw.strip() and not _empty(test):
        seen = failures(raw)
        wanted = stable_id(test)
        same = [f for f in seen if stable_id(f["test"]) == wanted] or [
            f for f in seen if stable_id(f["test"]).endswith(f".{wanted}")
            or stable_id(f["test"]).split(" (")[0].endswith(wanted)]
        if seen and len({stable_id(f["test"]) for f in same}) != 1:
            names = ", ".join(f["test"] for f in (same or seen)[:10])
            found.append(f"test: raw_output shows no single failure of {test}; it has: {names}")
        elif seen:
            done.update(test=same[0]["test"], failure=same[0]["failure"], message=same[0]["message"])
        elif _empty(given):
            found.append("failure is missing: its type and message, copied from raw_output")
        elif ANSI.sub("", given.split("\n")[0]) not in ANSI.sub("", raw):
            found.append("failure: its first line is not in raw_output; copy it unchanged")
        else:
            kind, message = _typed(given)
            done.update(failure=kind or "failure", message=message)
        if "failure" in done:
            done["signature"] = signature(done["test"], done["failure"], done["message"])
    skip = ("failure", "signature")
    rest = [p for p in problems(done) if not p.startswith(skip) or ("failure" in done)]
    return done, found + rest


def render(record: dict) -> str:
    """The record as a list entry. A value of several lines is a fenced block, every line indented."""
    lines = []
    for key, label, _ in FIELDS:
        value = record.get(key)
        if value is None or (value == "" and key not in OPTIONAL):
            continue
        head = f"- {label}:" if key == "test" else f"  - {label}:"
        if "\n" not in value and key not in ("raw_output", "test_text") and value == value.strip():
            lines.append(f"{head} {value}".rstrip())
            continue
        fence = "`" * max(3, 1 + max((len(run) for run in re.findall(r"`+", value)), default=0))
        lines += [head, f"    {fence}text", *(f"    {line}" for line in value.split("\n")), f"    {fence}"]
    return "\n".join(lines)


def records_in(text: str) -> tuple:
    """(the records of a hot file, its text without them)."""
    lines, found, rest, i = text.split("\n"), [], [], 0
    while i < len(lines):
        if not lines[i].startswith("- failing test: "):
            rest.append(lines[i])
            i += 1
            continue
        record = {"test": lines[i][len("- failing test: "):].strip()}
        i += 1
        while i < len(lines) and lines[i].startswith("  "):
            match = re.match(r"^  - ([a-z ]+):(?: (.*))?$", lines[i])
            key = LABELS.get(match.group(1)) if match else None
            i += 1
            fence = re.fullmatch(r"    (`{3,})text", lines[i]) if key and i < len(lines) else None
            if key and match.group(2) is None and fence:
                end = next((n for n in range(i + 1, len(lines)) if lines[n] == f"    {fence.group(1)}"), len(lines))
                record[key] = "\n".join(line[4:] for line in lines[i + 1:end])
                i = end + 1
            elif key:
                record[key] = match.group(2) or ""
        found.append(record)
    return found, "\n".join(rest)


def known(project: Path, wanted: str):
    """The open hot file that already owns this signature; `done/` is history and owns nothing."""
    for path in sorted((project / "loc" / "inbox").glob("*.md")):
        if HOT_NAME.match(path.name):
            records, _ = records_in(path.read_text(encoding="utf-8", errors="replace"))
            if any(record.get("signature") == wanted for record in records):
                return path
    return None


def load(path: Path, project: Path, source: str = "") -> dict:
    """The record of a JSON file, its `raw_file` read; `source` when it names none."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("a record is one JSON object")
    if data.get("raw_file") and not data.get("raw_output"):
        data["raw_output"] = (project / data["raw_file"]).read_bytes().decode("utf-8-sig", "replace")
    if source:
        data["source"] = source
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--keys", action="store_true", help="the keys of a record and what each holds")
    what.add_argument("--record", type=Path, help="a JSON file with one record")
    args = parser.parse_args()
    if args.keys:
        print(json.dumps({key: meaning for key, _, meaning in FIELDS if meaning}, indent=1))
        return 0
    project = args.project.resolve()
    try:
        data = load(project / args.record, project)
    except (OSError, ValueError) as error:
        print(json.dumps({"error": f"{args.record} cannot be read: {error}"}))
        return 1
    # A look-up needs only what the signature is made of.
    done, found = complete(data)
    if "signature" not in done:
        print(json.dumps({"error": "no signature", "problems": found}, ensure_ascii=False))
        return 1
    owner = known(project, done["signature"])
    print(json.dumps({"signature": done["signature"], "test": done["test"],
                      "known_in": owner.relative_to(project).as_posix() if owner else None}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
