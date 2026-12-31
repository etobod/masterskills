"""Run a scenario of scenarios/ headless and check its Expected items on disk.

    python -B scenarios/run.py 06                    set up, act with `claude -p`, check
    python -B scenarios/run.py 06 --check <project>  check an existing project only
    python -B scenarios/run.py 06 --compare <ref>    the same scenario on <ref> and on this tree

A scenario is automated by two optional parts (scenarios/README.md):

- a ```sh block in `## Setup`, run with bash in the new project directory;
- `Check: `<command>` → `<text>`` at the end of an `- E<n>.` line: the item passes when the
  command's output contains the text. `(seeded)` in the line marks a seeded defect.

Both run with `PLUGIN` (the plugin directory under test, POSIX form) in the environment. A check also gets `RAW`:
`"$RAW"-step1.jsonl` holds every message and tool call of step 1, the agents' included, as the CLI printed them.
A step that ends with an unanswered question waiting for the user is answered "as recommended" in the same
session, up to MAX_ANSWERS times a step, as a user taking every recommendation would; the report counts these
answers. The answer is only recorded: a later scenario step must explicitly consume it and resume the work.
An item without a check is printed as `MANUAL`. Exit 0 when no automated item failed, 1 when one
did, 2 when the scenario cannot run. Test projects go to the work directory (default
`../tmp/masterskills/scenarios`, beside this repository), raw results to
`tmp/scratch/scenario-results/`, a comparison to `loc/`.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from inbox_summary import answered  # noqa: E402

SCENARIOS = REPO / "scenarios"
RESULTS = REPO / "tmp" / "scratch" / "scenario-results"
WORK = REPO.parent / "tmp" / "masterskills" / "scenarios"
STEP_TIMEOUT = 3600
MAX_ANSWERS = 3
ANSWER = ("The answer to every open question in loc/inbox/: as recommended (the recommended option of each). "
          "Record the answers, but do not resume or start the work they held up.")

SECTION = re.compile(r"(?m)^## (.+?)\s*$")
SETUP_BLOCK = re.compile(r"```sh\n(.*?)```", re.S)
STEP = re.compile(r"(?m)^\d+\.\s+`(.+)`\s*$")
ITEM = re.compile(r"(?m)^- (E\d+)\.\s+(.*)$")
CHECK = re.compile(r"Check: `(?P<cmd>.+)` → `(?P<text>[^`]+)`\s*$")


class ScenarioError(Exception):
    pass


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
    items = []
    for item_id, text in ITEM.findall(found["Expected"]):
        check = CHECK.search(text)
        items.append({"id": item_id, "text": text, "seeded": "(seeded)" in text,
                      "cmd": check["cmd"] if check else None, "expect": check["text"] if check else None})
    return {"name": path.stem, "setup": setup.group(1) if setup else None,
            "steps": STEP.findall(found["Steps"]), "items": items}


def bash() -> str:
    found = os.environ.get("SCENARIO_BASH") or shutil.which("bash")
    if not found:
        raise ScenarioError("bash not found (set SCENARIO_BASH)")
    return found


def env_for(plugin: Path) -> dict:
    env = dict(os.environ)
    env["PLUGIN"] = plugin.resolve().as_posix()
    env.pop("CLAUDE_PROJECT_DIR", None)
    return env


def check(scenario: dict, project: Path, plugin: Path, label: str = "run") -> list:
    rows = []
    env = {**env_for(plugin), "RAW": (RESULTS / f"{scenario['name'][:2]}-{label}").as_posix()}
    for item in scenario["items"]:
        if item["cmd"] is None:
            rows.append({"id": item["id"], "status": "MANUAL", "seeded": item["seeded"], "evidence": item["text"][:100]})
            continue
        out = subprocess.run([bash(), "-c", item["cmd"]], cwd=project, env=env,
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        output = (out.stdout + out.stderr).strip()
        last = output.splitlines()[-1] if output else "(no output)"
        rows.append({"id": item["id"], "status": "PASS" if item["expect"] in output else "FAIL",
                     "seeded": item["seeded"], "evidence": f"{item['cmd']} → {last[:120]}"})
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


def act(scenario: dict, project: Path, plugin: Path, label: str) -> dict:
    claude = shutil.which("claude")
    if not claude:
        raise ScenarioError("claude not found on PATH")
    RESULTS.mkdir(parents=True, exist_ok=True)
    total = {"seconds": 0.0, "tokens": 0, "cost_usd": 0.0, "denials": [], "answers": 0}
    sessions = 0
    spent = {}  # session id -> its (tokens, cost) so far: the CLI reports a continued session's running total

    def send(text: str) -> None:
        nonlocal sessions
        sessions += 1
        cmd = [claude, "-p"] + (["--continue"] if sessions > 1 else []) + [
            "--plugin-dir", str(plugin), "--settings", str(SCENARIOS / "actor-settings.json"), "--output-format", "stream-json", "--verbose"]
        start = datetime.datetime.now()
        out = subprocess.run(cmd, input=text, cwd=project, env=env_for(plugin), capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=STEP_TIMEOUT)
        total["seconds"] += (datetime.datetime.now() - start).total_seconds()
        raw = RESULTS / f"{scenario['name'][:2]}-{label}-step{sessions}.jsonl"
        raw.write_text(out.stdout or out.stderr, encoding="utf-8")
        try:
            result = json.loads(out.stdout.strip().splitlines()[-1])  # the last line is the result
        except (ValueError, IndexError):
            raise ScenarioError(f"step {sessions}: no JSON from claude (exit {out.returncode}), see {raw}")
        spent[result.get("session_id")] = (tokens(result), float(result.get("total_cost_usd") or 0))
        total["tokens"], total["cost_usd"] = (sum(values) for values in zip(*spent.values()))
        total["denials"] += result.get("permission_denials") or []

    for step in scenario["steps"]:
        send(step.replace("$PROJECT", project.resolve().as_posix()))
        for _ in range(MAX_ANSWERS):
            if not waiting(project):
                break
            send(ANSWER)
            total["answers"] += 1
    return total


def version(plugin: Path) -> str:
    try:
        return json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "?"


def report(scenario: dict, rows: list, plugin: Path) -> str:
    failed = [r for r in rows if r["status"] == "FAIL"]
    manual = [r for r in rows if r["status"] == "MANUAL"]
    result = "FAIL" if failed else ("PASS" if not manual else f"PASS ({len(manual)} manual)")
    lines = [f"SCENARIO: {scenario['name']}", f"DATE: {datetime.date.today()}", f"PLUGIN: {version(plugin)}",
             f"RESULT: {result}", ""]
    lines += [f"- {r['id']} {r['status']}{' (seeded)' if r['seeded'] else ''} — {r['evidence']}" for r in rows]
    return "\n".join(lines)


def run_once(scenario: dict, plugin: Path, work: Path, label: str) -> tuple:
    project = work / f"{scenario['name'][:2]}-{label}"
    prepare(scenario, project, plugin)
    total = act(scenario, project, plugin, label)
    return check(scenario, project, plugin, label), total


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
        rows, total = run_once(scenario, plugin, work, label)
        seeded = [r for r in rows if r["seeded"]]
        auto = [r for r in rows if r["status"] != "MANUAL"]
        columns.append({"title": f"{ref if label == 'old' else 'working tree'} ({version(plugin)})", **total,
                        "seeded": f"{sum(r['status'] == 'PASS' for r in seeded)}/{len(seeded)}",
                        "checks": f"{sum(r['status'] == 'PASS' for r in auto)}/{len(auto)}",
                        "report": report(scenario, rows, plugin)})
    out = REPO / "loc" / f"scenario-compare-{scenario['name'][:2]}-{datetime.date.today()}.md"
    out.parent.mkdir(exist_ok=True)
    table = [f"# Scenario {scenario['name']}: {columns[0]['title']} vs {columns[1]['title']}", "",
             "Reported, not a pass condition (brainstorm 022, B-38).", "",
             f"| | {columns[0]['title']} | {columns[1]['title']} |", "|---|---|---|"]
    for key, name, fmt in (("seconds", "time (s)", "{:.0f}"), ("tokens", "tokens", "{:,}"),
                           ("cost_usd", "cost (USD)", "{:.2f}"), ("seeded", "seeded defects found", "{}"),
                           ("checks", "checks passed", "{}"), ("answers", "questions answered as recommended", "{}")):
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
    try:
        scenario = parse(find(args.scenario))
        if args.compare:
            print(compare(scenario, args.compare, args.work).read_text(encoding="utf-8"))
            return 0
        if args.check:
            rows = check(scenario, args.check, args.plugin)
        else:
            rows, total = run_once(scenario, args.plugin, args.work, "run")
            print(f"time {total['seconds']:.0f} s, tokens {total['tokens']:,}, cost {total['cost_usd']:.2f} USD, "
                  f"permission denials {len(total['denials'])}, questions answered {total['answers']}")
    except (ScenarioError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}")
        return 2
    print(report(scenario, rows, args.plugin))
    return 1 if any(r["status"] == "FAIL" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
