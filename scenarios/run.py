"""Run a scenario of scenarios/ headless and check its Expected items on disk.

    python -B scenarios/run.py 06                    set up, act with `claude -p`, check
    python -B scenarios/run.py 06 --check <project>  check an existing project only
    python -B scenarios/run.py 06 --compare <ref>    the same scenario on <ref> and on this tree

A scenario is automated by two optional parts (scenarios/README.md):

- a ```sh block in `## Setup`, run with bash in the new project directory;
- `Check: `<command>` → `<text>`` at the end of an `- E<n>.` line: the item passes when the command ends with 0 and
  its output contains the text. `(seeded)` in the line marks a seeded defect.

Both run with `PLUGIN` (the plugin directory under test, POSIX form) in the environment. A check also gets `RAW`:
`"$RAW"-step1.jsonl` holds every message and tool call of step 1, the agents' included, as the CLI printed them;
`"$RAW"-step1-files/` is the project after step 1 (`step0`: after the setup); `"$RAW"-outside-before.json` and
`-after.json` list what lies beside the project and what changed in the plugin itself, before and after the steps.
A program the setup puts into `../<NN>-side/bin` beside the project comes first on PATH, in steps and checks.
Only the written steps are sent: a question the session leaves open is named in the report, never answered here.
An item without a check is printed as `MANUAL`.

`Runtime: opencode` in `## Setup`, outside the block, runs the steps in OpenCode with a scripted local model instead of
`claude` (opencode_runtime.py); `"$RAW"-step<n>-model.json` then holds every request that model got.

RESULT, and the exit code: PASS (0) every item was checked and passed; FAIL (1) an item failed; INCOMPLETE (2) none
failed, but a MANUAL one was not judged; ERROR (2) the scenario could not run (a missing tool, the setup, the session,
a timeout): that says nothing about the plugin. `--compare` is a report: 0 when both sides ran.

Every run writes a new directory `tmp/scratch/scenario-results/<NN>-<time>-<mode>-…/`: `evidence.json` (version, steps,
each check's whole output and exit code, refused calls, the error) beside the raw messages. Test projects go to the work
directory (default `../tmp/masterskills/scenarios`, beside this repository), a comparison to `loc/`.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "scenarios"))
from inbox_summary import answered  # noqa: E402
from opencode_runtime import OpenCode, ScenarioError  # noqa: E402

SCENARIOS = REPO / "scenarios"
RESULTS = REPO / "tmp" / "scratch" / "scenario-results"
WORK = REPO.parent / "tmp" / "masterskills" / "scenarios"
COMPARED = REPO / "loc"
STEP_TIMEOUT = 3600
NOT_KEPT = shutil.ignore_patterns(".git", "node_modules", "__pycache__")
PRODUCT = ("skills", "agents", "hooks", "rules", "scripts", "templates")
CHECK_TIMEOUT = 600
EXIT = {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2, "ERROR": 2}

SECTION = re.compile(r"(?m)^## (.+?)\s*$")
SETUP_BLOCK = re.compile(r"```sh\n(.*?)```", re.S)
RUNTIME = re.compile(r"(?m)^Runtime: (.+?)\s*$")
STEP = re.compile(r"(?m)^\d+\.\s+`(.+)`\s*$")
ITEM = re.compile(r"(?m)^- (E\d+)\.\s+(.*)$")
CHECK = re.compile(r"Check: `(?P<cmd>.+)` → `(?P<text>[^`]+)`\s*$")


def find(name: str) -> Path:
    matches = sorted(SCENARIOS.glob(f"{name}*.md")) if name[:2].isdigit() else []
    if len(matches) != 1:
        raise ScenarioError(f"no single scenario matches {name!r}: {[m.name for m in matches]}")
    return matches[0]


def sections(text: str) -> dict:
    """Level-2 sections; a `## ` line inside a fenced block (a heredoc of the setup) is content."""
    found, name, fenced = {}, None, False
    for line in text.splitlines(keepends=True):
        if line.startswith("```"):
            fenced = not fenced
        heading = None if fenced else SECTION.match(line)
        if heading:
            name = heading.group(1)
            found[name] = ""
        elif name:
            found[name] += line
    return found


def parse(path: Path) -> dict:
    found = sections(path.read_text(encoding="utf-8"))
    for name in ("Setup", "Steps", "Expected"):
        if name not in found:
            raise ScenarioError(f"{path.name}: no ## {name}")
    setup = SETUP_BLOCK.search(found["Setup"])
    runtime = RUNTIME.search(SETUP_BLOCK.sub("", found["Setup"]))
    runtime = runtime.group(1) if runtime else "claude"
    if runtime not in RUNTIMES:
        raise ScenarioError(f"{path.name}: unknown Runtime {runtime!r}, known: {', '.join(RUNTIMES)}")
    items = []
    for item_id, text in ITEM.findall(found["Expected"]):
        check = CHECK.search(text)
        items.append({"id": item_id, "text": text, "seeded": "(seeded)" in text,
                      "cmd": check["cmd"] if check else None, "expect": check["text"] if check else None})
    return {"name": path.stem, "setup": setup.group(1) if setup else None,
            "steps": STEP.findall(found["Steps"]), "items": items, "runtime": runtime}


class Evidence:
    """What one run leaves behind, in a directory of its own that no later run touches; saved as it grows."""

    def __init__(self, scenario: dict, mode: str, project: Path, plugin: Path):
        number, now = scenario["name"][:2], datetime.datetime.now()
        RESULTS.mkdir(parents=True, exist_ok=True)
        self.folder = Path(tempfile.mkdtemp(prefix=f"{number}-{now:%Y%m%d-%H%M%S-%f}-{mode}-", dir=RESULTS))
        self.raw = self.folder / "raw"  # the start of every raw file's name, a check's RAW
        self.data = {"scenario": scenario["name"], "mode": mode, "date": f"{now:%Y-%m-%d %H:%M:%S}",
                     "plugin": version(plugin), "commit": commit(plugin), "project": project.resolve().as_posix(),
                     "result": None, "error": None, "steps": [], "checks": [], "denials": [], "waiting": []}
        self.save()

    def save(self, **more) -> None:
        self.data.update(more)
        (self.folder / "evidence.json").write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")


def outside(project: Path, plugin: Path) -> dict:
    """What a run must not touch: the work directory beside the project (another scenario's own is not its doing)
    and the plugin."""
    number, found = project.name[:3], {}
    for entry in project.parent.iterdir() if project.parent.is_dir() else []:
        if entry == project or entry.name.startswith("plugin-") or re.match(r"\d\d-", entry.name) and not entry.name.startswith(number):
            continue
        for path in [entry, *entry.rglob("*")] if entry.is_dir() else [entry]:
            if path.is_file() and ".git" not in path.parts:
                found[path.relative_to(project.parent).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    for command in (["status", "--porcelain"], ["diff", "HEAD"]):
        out = subprocess.run(["git", "-C", str(plugin), *command, "--", *PRODUCT], capture_output=True)
        found[f"plugin {command[0]}"] = hashlib.sha256(out.stdout).hexdigest()
    return found


def keep(project: Path, evidence: Evidence, step: int) -> None:
    """The project as it is now, for checks about a state a later step changes."""
    if project.is_dir():
        shutil.copytree(project, f"{evidence.raw}-step{step}-files", ignore=NOT_KEPT)


def raw_of(scenario: dict, project: Path) -> Path | None:
    """The raw messages of the newest session in this project, for `--check`."""
    for path in sorted(RESULTS.glob(f"{scenario['name'][:2]}-*/evidence.json"), reverse=True):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["steps"] and data["project"] == project.resolve().as_posix():
            return path.parent / "raw"
    return None


def bash() -> str:
    found = os.environ.get("SCENARIO_BASH") or shutil.which("bash")
    if not found:
        raise ScenarioError("bash not found (set SCENARIO_BASH)")
    return found


def env_for(plugin: Path, project: Path | None = None) -> dict:
    """The environment of a step or a check; the scenario's own programs (`../<NN>-side/bin`) come first on PATH."""
    env = dict(os.environ)
    env["PLUGIN"] = plugin.resolve().as_posix()
    env.pop("CLAUDE_PROJECT_DIR", None)
    own = project.resolve().parent / f"{project.name[:3]}side" / "bin" if project else None
    if own and own.is_dir():
        env["PATH"] = f"{own}{os.pathsep}{env.get('PATH', '')}"
    return env


def says(output: str, expect: str) -> bool:
    """The output holds the expected words; a number is a whole line of it, so 1 is not found in 10."""
    return expect in ([line.strip() for line in output.splitlines()] if expect.isdigit() else output)


def check(scenario: dict, project: Path, plugin: Path, raw: Path | None = None) -> list:
    rows = []
    env = {**env_for(plugin, project), **({"RAW": raw.as_posix()} if raw else {})}
    for item in scenario["items"]:
        row = {"id": item["id"], "status": "MANUAL", "seeded": item["seeded"], "evidence": item["text"][:100]}
        rows.append(row)
        if item["cmd"] is None:
            continue
        out = subprocess.run([bash(), "-c", item["cmd"]], cwd=project, env=env, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=CHECK_TIMEOUT)
        output = (out.stdout + out.stderr).strip()
        last = output.splitlines()[-1] if output else "(no output)"
        failed = f" (exit {out.returncode})" if out.returncode else ""
        row.update(status="PASS" if not out.returncode and says(output, item["expect"]) else "FAIL",
                   evidence=f"{item['cmd']} → {last[:120]}{failed}", command=item["cmd"], expected=item["expect"],
                   returncode=out.returncode, stdout=out.stdout, stderr=out.stderr)
    return rows


def writable(function, path, _error) -> None:
    """rmtree's error handler: git marks its objects read-only, which Windows refuses to delete."""
    os.chmod(path, stat.S_IWRITE)
    function(path)


def remove_tree(path: Path) -> None:
    """`shutil.rmtree` with `writable`: `onexc` from Python 3.12, `onerror` before it."""
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=writable)
    else:
        shutil.rmtree(path, onerror=writable)


def prepare(scenario: dict, project: Path, plugin: Path) -> None:
    if scenario["setup"] is None:
        raise ScenarioError(f"{scenario['name']}: ## Setup has no ```sh block, so it is not automated")
    if project.exists():
        remove_tree(project)
    project.mkdir(parents=True)
    out = subprocess.run([bash(), "-e", "-c", scenario["setup"]], cwd=project, env=env_for(plugin),
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if out.returncode:
        raise ScenarioError(f"setup failed ({out.returncode}): {(out.stdout + out.stderr).strip()[-400:]}")


def tokens(result: dict) -> int:
    """Every model's tokens of the session, subagents included when the CLI reports them per model."""
    models = result.get("modelUsage") or {}
    if models:
        keys = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")
        return sum(int(m.get(k) or 0) for m in models.values() for k in keys)
    usage = result.get("usage") or {}
    keys = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    return sum(int(usage.get(k) or 0) for k in keys)


def has_answer(path: Path) -> bool:
    try:
        return answered(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return False


def same_question(folder: Path, name: str) -> list:
    """Active or historical names of one question, with its optional U marker."""
    match = re.match(r"^(\d+)-(?:U-)?question-", Path(name).name)
    return sorted(folder.glob(f"{match.group(1)}-*question-*.md")) if match else []


def waiting(project: Path) -> list:
    """Unanswered inbox questions and unfinished states that still have one; answered hot files are not waiting."""
    inbox = project / "loc" / "inbox"
    found = sorted(path.name for path in inbox.glob("*-question-*.md") if not has_answer(path)) if inbox.is_dir() else []
    state = project / "loc" / "state"
    for path in sorted(state.glob("[0-9][0-9][0-9].json")) if state.is_dir() else []:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pending = False
        for item in data.get("questions") or []:
            name = item.get("file", "") if isinstance(item, dict) else ""
            active = same_question(inbox, name)
            if active:
                pending |= any(not has_answer(question) for question in active)
                continue
            if same_question(inbox / "done", name):
                continue  # consumed history is never answered again, even with an old U state path
            pending = True  # an older state can name a question that is not on disk
        if data.get("phase") != "done" and pending:
            found.append(path.name)
    return found


def result_line(out: subprocess.CompletedProcess) -> dict:
    """The session's last line, its result; anything else means the step did not finish."""
    try:
        result = json.loads(out.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        result = None
    if not isinstance(result, dict) or result.get("type") != "result":
        raise ScenarioError(f"no result from the session (exit {out.returncode}): {(out.stderr or out.stdout).strip()[-300:]}")
    if out.returncode or result.get("is_error"):
        raise ScenarioError(f"the session failed (exit {out.returncode}): {str(result.get('result') or out.stderr).strip()[-300:]}")
    return result


class Claude:
    """`claude -p` with the plugin under test, for `act`: what to start for a step, and whether the step finished."""

    def __init__(self, scenario: dict, project: Path, plugin: Path, env: dict):
        self.program, self.plugin, self.env, self.timeout = shutil.which("claude"), plugin, env, STEP_TIMEOUT
        if not self.program:
            raise ScenarioError("claude not found on PATH")

    def start(self, number: int, text: str) -> tuple:
        """(command, environment, what goes to its input) of a step."""
        more = ["--continue"] if number > 1 else []
        return [self.program, "-p", *more, "--plugin-dir", str(self.plugin), "--settings", str(SCENARIOS / "actor-settings.json"),
                "--output-format", "stream-json", "--verbose"], self.env, text

    def keep(self, number: int, raw: Path) -> None:
        """Nothing more than what it printed."""

    def result(self, out: subprocess.CompletedProcess) -> dict:
        return result_line(out)

    def close(self) -> None:
        """No process of its own stays."""


RUNTIMES = {"claude": Claude, "opencode": OpenCode}


def act(scenario: dict, project: Path, plugin: Path, evidence: Evidence) -> dict:
    """The steps, one after another in one session of the scenario's runtime."""
    runtime = RUNTIMES[scenario.get("runtime", "claude")](scenario, project, plugin, env_for(plugin, project))
    try:
        return act_in(runtime, scenario, project, evidence)
    finally:
        runtime.close()


def act_in(runtime, scenario: dict, project: Path, evidence: Evidence) -> dict:
    total = {"seconds": 0.0, "tokens": 0, "cost_usd": 0.0}
    keep(project, evidence, 0)
    spent = {}  # session id -> its (tokens, cost) so far: the CLI reports a continued session's running total
    for number, step in enumerate(scenario["steps"], 1):
        text = step.replace("$PROJECT", project.resolve().as_posix())
        record = {"text": text, "returncode": None, "seconds": None, "raw": f"raw-step{number}.jsonl", "stderr": ""}
        evidence.data["steps"].append(record)
        evidence.save()
        cmd, env, given = runtime.start(number, text)
        start = datetime.datetime.now()
        try:
            out = subprocess.run(cmd, input=given, cwd=project, env=env, capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", timeout=runtime.timeout)
        except subprocess.TimeoutExpired as late:
            kept = late.stdout or b""
            (evidence.folder / record["raw"]).write_bytes(kept if isinstance(kept, bytes) else kept.encode("utf-8"))
            raise
        finally:
            runtime.keep(number, evidence.raw)
        record.update(returncode=out.returncode, stderr=out.stderr, seconds=(datetime.datetime.now() - start).total_seconds())
        (evidence.folder / record["raw"]).write_text(out.stdout, encoding="utf-8")
        keep(project, evidence, number)
        evidence.save()
        try:
            result = runtime.result(out)
        except ScenarioError as error:
            raise ScenarioError(f"step {number}: {error}")
        spent[result.get("session_id")] = (tokens(result), float(result.get("total_cost_usd") or 0))
        total["tokens"], total["cost_usd"] = (sum(values) for values in zip(*spent.values()))
        total["seconds"] += record["seconds"]
        evidence.data["denials"] += result.get("permission_denials") or []
        evidence.save(**total)
    return total


def version(plugin: Path) -> str:
    try:
        return json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "?"


def commit(plugin: Path) -> str:
    """The plugin's commit, `-dirty` with changes of its own: a version number alone can name two states."""
    try:
        out = subprocess.run(["git", "-C", str(plugin), "describe", "--always", "--dirty"], capture_output=True, text=True)
        return out.stdout.strip() or "?"
    except OSError:
        return "?"


def outcome(rows: list) -> str:
    states = {row["status"] for row in rows}
    return "FAIL" if "FAIL" in states else "INCOMPLETE" if "MANUAL" in states else "PASS" if states else "ERROR"


def report(evidence: Evidence) -> str:
    data = evidence.data
    lines = [f"SCENARIO: {data['scenario']}", f"DATE: {data['date'][:10]}", f"PLUGIN: {data['plugin']}",
             f"RESULT: {data['result']}", f"EVIDENCE: {evidence.folder}", ""]
    if data["error"]:
        return "\n".join([*lines, f"ERROR: {data['error']}"])
    lines += [f"- {r['id']} {r['status']}{' (seeded)' if r['seeded'] else ''} — {r['evidence']}" for r in data["checks"]]
    lines += [f"- refused call: {json.dumps(call, ensure_ascii=False)[:200]}" for call in data["denials"]]
    return "\n".join(lines + [f"- a question still waits: {name}" for name in data["waiting"]])


def run_once(scenario: dict, plugin: Path, work: Path, mode: str, checked: Path | None = None) -> Evidence:
    """One run with its evidence; `checked`: only the checks, on that project."""
    project = checked or work / f"{scenario['name'][:2]}-{mode}"
    evidence = Evidence(scenario, mode, project, plugin)
    try:
        if not scenario["items"]:
            raise ScenarioError("## Expected has no `- E<n>.` item")
        if checked and not checked.is_dir():
            raise ScenarioError(f"no project {checked}")
        if not checked:
            prepare(scenario, project, plugin)
            for when in ("before", "after"):
                Path(f"{evidence.raw}-outside-{when}.json").write_text(json.dumps(outside(project, plugin), indent=1), encoding="utf-8")
                if when == "before":
                    act(scenario, project, plugin, evidence)
        raw = (raw_of(scenario, project) or evidence.raw) if checked else evidence.raw
        evidence.save(raw=raw.as_posix(), waiting=waiting(project))
        rows = check(scenario, project, plugin, raw)
        evidence.save(checks=rows, result=outcome(rows))
    except (ScenarioError, subprocess.SubprocessError, OSError) as error:
        evidence.save(result="ERROR", error=f"{type(error).__name__}: {error}")
    return evidence


def worktree(ref: str, work: Path) -> Path:
    path = work / ("plugin-" + re.sub(r"[^\w.-]", "_", ref))
    if path.exists():
        subprocess.run(["git", "-C", str(path), "checkout", "-q", "--detach", ref], check=True)
    else:
        subprocess.run(["git", "-C", str(REPO), "worktree", "add", "-q", "--detach", str(path), ref], check=True)
    return path


def compare(scenario: dict, ref: str, work: Path) -> Path:
    old_plugin = worktree(ref, work)
    columns = []
    for label, plugin in (("old", old_plugin), ("new", REPO)):
        evidence = run_once(scenario, plugin, work, label)
        if evidence.data["error"]:
            raise ScenarioError(f"{label} side: {evidence.data['error']}, see {evidence.folder}")
        rows = evidence.data["checks"]
        seeded = [r for r in rows if r["seeded"]]
        auto = [r for r in rows if r["status"] != "MANUAL"]
        columns.append({"title": f"{ref if label == 'old' else 'working tree'} ({version(plugin)})",
                        **{key: evidence.data[key] for key in ("seconds", "tokens", "cost_usd")},
                        "seeded": f"{sum(r['status'] == 'PASS' for r in seeded)}/{len(seeded)}",
                        "checks": f"{sum(r['status'] == 'PASS' for r in auto)}/{len(auto)}",
                        "report": report(evidence)})
    out = COMPARED / f"scenario-compare-{scenario['name'][:2]}-{datetime.date.today()}.md"
    out.parent.mkdir(exist_ok=True)
    table = [f"# Scenario {scenario['name']}: {columns[0]['title']} vs {columns[1]['title']}", "",
             "Reported, not a pass condition (brainstorm 022, B-38).", "",
             f"| | {columns[0]['title']} | {columns[1]['title']} |", "|---|---|---|"]
    for key, name, fmt in (("seconds", "time (s)", "{:.0f}"), ("tokens", "tokens", "{:,}"),
                           ("cost_usd", "cost (USD)", "{:.2f}"), ("seeded", "seeded defects found", "{}"),
                           ("checks", "checks passed", "{}")):
        table.append(f"| {name} | {fmt.format(columns[0][key])} | {fmt.format(columns[1][key])} |")
    for column in columns:
        table += ["", f"## {column['title']}", "", "```", column["report"], "```"]
    out.write_text("\n".join(table) + "\n", encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scenario", help="number or file name start, e.g. 06")
    parser.add_argument("--check", type=Path, help="check this project only, no setup and no session")
    parser.add_argument("--compare", metavar="REF", help="run on this git ref and on the working tree")
    parser.add_argument("--plugin", type=Path, default=REPO, help="plugin directory under test")
    parser.add_argument("--work", type=Path, default=WORK, help="where test projects are created")
    args = parser.parse_args()
    args.plugin, args.work = args.plugin.resolve(), args.work.resolve()  # a step runs in the project, not here
    try:
        scenario = parse(find(args.scenario))
        if args.compare:
            print(compare(scenario, args.compare, args.work).read_text(encoding="utf-8"))
            return 0
        evidence = run_once(scenario, args.plugin, args.work, "check" if args.check else "run", args.check)
    except (ScenarioError, subprocess.SubprocessError, OSError) as error:
        print(f"RESULT: ERROR\n\nERROR: {error}")
        return EXIT["ERROR"]
    data = evidence.data
    if data.get("seconds") is not None:
        print(f"time {data['seconds']:.0f} s, tokens {data['tokens']:,}, cost {data['cost_usd']:.2f} USD, "
              f"permission denials {len(data['denials'])}")
    print(report(evidence))
    return EXIT[data["result"]]


if __name__ == "__main__":
    sys.exit(main())
