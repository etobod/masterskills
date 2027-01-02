"""Checks of the scenarios about talk, plans, questions, reviews, quick fixes and the director: the files, as they are now and after each step.

    python -B check_flow.py <check> <RAW> [<argument> …]      run in the project; prints `<check> ok` or what is wrong

`<RAW>-step<n>-files/` is the project after step n (0: after the setup), as scenarios/run.py keeps it.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_init  # noqa: E402
from check_init import HERE, calls, files, replies, section, steps, text  # noqa: E402

ELSEWHERE = re.compile(r">\s*[\"']?(/tmp/|/c/Users/|[A-Za-z]:[/\\]Users[/\\]|\$\{?(TMP|TEMP|TMPDIR|HOME)\b|~/)")
CHECK_IN_A_MILESTONE = re.compile(r"\*\*(Proof|Performer|Criteria):\*\*|unittest|pytest|test suite|smoke test", re.I)


def after(raw: str, step) -> Path:
    return HERE if str(step) == "now" else Path(f"{raw}-step{step}-files")


def inbox(root: Path, kind: str, done: bool = False) -> list:
    """Names of the inbox files of a type, active or done."""
    folder = root / "loc" / "inbox" / ("done" if done else "")
    return sorted(path.name for path in folder.glob(f"*-{kind}-*.md") if re.match(rf"\d{{3,}}-(U-)?{kind}-", path.name))


def all_inbox(root: Path) -> list:
    return sorted(path.relative_to(root).as_posix() for path in (root / "loc" / "inbox").rglob("*.md"))


def body(root: Path, name: str) -> str:
    """An inbox file's text, wherever it waits."""
    return text(root, f"loc/inbox/{name}") or text(root, f"loc/inbox/done/{name}")


def the_plan(root: Path) -> str:
    names = inbox(root, "plan") + inbox(root, "plan", True)
    if len(names) != 1:
        raise ValueError(f"one plan expected: {names}")
    return body(root, names[0])


def one(found: list, what: str) -> list:
    return [] if len(found) == 1 else [f"{what}: {found}"]


def lacks(found: str, **words) -> list:
    return [f"no {name.replace('_', ' ')}" for name, pattern in words.items() if not re.search(pattern, found, re.I)]


def criteria(found: str) -> list:
    return re.findall(r"(?m)^- (AC-\d{2,} \([^)]*B-\d{2,}[^)]*\)):", section(found, "Acceptance criteria"))


def messages(raw: str) -> list:
    return [message for step in steps(raw) for message in step]


def parts(raw: str, kind: str) -> list:
    """(message, part) of every content part of a kind."""
    return [(message, part) for message in messages(raw) if message.get("type") in ("assistant", "user")
            and isinstance(message["message"]["content"], list) for part in message["message"]["content"] if part.get("type") == kind]


def said(raw: str) -> str:
    """What the session and its agents reported: their texts, and what came back from an agent or a skill."""
    asked = {part["id"] for _, part in parts(raw, "tool_use") if part["name"] in ("Agent", "Task", "Skill", "SendMessage")}
    back = [json.dumps(part.get("content"), ensure_ascii=False).replace("\\n", "\n")
            for _, part in parts(raw, "tool_result") if part.get("tool_use_id") in asked]
    return "\n".join([part["text"] for _, part in parts(raw, "text")] + back + replies(raw))


# ---- every scenario

def outside(raw: str) -> list:
    """Nothing beside the project and nothing in the plugin changed, and no tool wrote elsewhere."""
    before, now = (json.loads(Path(f"{raw}-outside-{when}.json").read_text(encoding="utf-8")) for when in ("before", "after"))
    wrong = [f"changed outside the project: {name}" for name in sorted({*before, *now}) if before.get(name) != now.get(name)]
    wrong += [f"{name} wrote elsewhere: {str(given.get('command'))[:200]}" for name, given in calls(raw)
              if name in ("Bash", "PowerShell") and ELSEWHERE.search(str(given.get("command")))]
    return wrong + check_init.outside(raw)


def unchanged(raw: str, step: str, *names: str) -> list:
    """These files are after this step what the setup made."""
    start, then = files(after(raw, 0)), files(after(raw, step))
    return [f"changed or missing: {name}" for name in names if name not in start or start[name] != then.get(name)]


def nobody_asked(raw: str) -> list:
    """The run never stopped for an answer."""
    asked = [name for name, _ in calls(raw) if name == "AskUserQuestion"]
    return [f"asked {len(asked)} times"] if asked else []


def asked_only_at_the_end(raw: str) -> list:
    """A question comes after the plan's commit, and no agent or skill starts after it: no work waited for the user."""
    made = calls(raw)
    first = next((at for at, (name, _) in enumerate(made) if name == "AskUserQuestion"), None)
    if first is None:
        return []
    committed = any("commit_plan.py" in str(given.get("command", "")) for _, given in made[:first])
    return ([] if committed else ["asked before the plan was committed"]) + \
        [f"{name} started after the question" for name, _ in made[first:] if name in ("Agent", "Task", "Skill")]


# ---- 01 and 05: talk becomes a brainstorm, a brainstorm a plan

def one_brainstorm(raw: str, step: str) -> list:
    return one(inbox(after(raw, step), "brainstorm"), "active brainstorms")


def decisions_recorded(raw: str) -> list:
    """The same file as after step 1, with both decisions."""
    first, second = inbox(after(raw, 1), "brainstorm"), inbox(after(raw, 2), "brainstorm")
    if len(second) != 1 or first and first != second:
        return [f"brainstorms: {first} then {second}"]
    found = section(body(after(raw, 2), second[0]), "Decisions")
    return lacks(found, decision_B_01=r"\bB-01\b", decision_B_02=r"\bB-02\b", parameter="parameter", English_default="default",
                 fallback_for_an_unknown_language=r"(unknown|unsupported|unrecogni).*English|English.*(unknown|unsupported|unrecogni)")


def only_talk(raw: str) -> list:
    wrong = []
    for step in (1, 2):
        wrong += [f"step {step}: {problem}" for problem in unchanged(raw, step, "app.py")]
        wrong += [f"a plan after step {step}"] if inbox(after(raw, step), "plan") else []
    return wrong


def one_plan(raw: str) -> list:
    names, source = inbox(HERE, "plan"), inbox(HERE, "brainstorm", True)
    wrong = one(names, "active plans") + one(source, "closed brainstorms")
    if not wrong and not int(names[0][:3]) > int(source[0][:3]):
        wrong.append(f"{names[0]} is not numbered after {source[0]}")
    if not wrong and "**Type:** plan" not in body(HERE, names[0]):
        wrong.append("no **Type:** plan")
    return wrong


def brainstorm_closed(raw: str) -> list:
    """Moved under its own name."""
    was = inbox(after(raw, 2), "brainstorm")
    name = re.sub(r"^(\d+)-U-", r"\1-", was[0]) if was else ""
    return [] if was and inbox(HERE, "brainstorm", True) == [name] and not inbox(HERE, "brainstorm") else \
        [f"{was} became {inbox(HERE, 'brainstorm', True)}, active: {inbox(HERE, 'brainstorm')}"]


def plan_sections(raw: str) -> list:
    plan = the_plan(HERE)
    return [f"empty ## {name}" for name in ("Goal", "Acceptance criteria", "Out of scope", "Code context", "Milestones", "Risks and decisions")
            if not section(plan, name)] + lacks(section(plan, "Code context"), line_of_app_py=r"app\.py:\d+")


def no_check_in_milestones(raw: str) -> list:
    """A sentence that leaves the tests to the QA step at the plan's end is no check."""
    found = section(the_plan(HERE), "Milestones")
    wrong = [f"in a milestone: {match.group(0)}" for one_said in re.split(r"(?<=[.!?])\s+|\n", found)
             if not re.search(r"\bqa\b", one_said, re.I) for match in CHECK_IN_A_MILESTONE.finditer(one_said)]
    return wrong if re.search(r"(?m)^### M1\b", found) else ["no ### M1", *wrong]


def plan_settled(raw: str) -> list:
    plan = the_plan(HERE)
    return lacks(plan, decision_B_01=r"\bB-01\b", decision_B_02=r"\bB-02\b") + \
        [f"open: {word}" for word in re.findall(r"\bTBD\b|\bTODO\b|to be decided", re.sub(r"<!--.*?-->", "", plan, flags=re.S))]


def brainstorm_criteria(raw: str) -> list:
    names = inbox(HERE, "brainstorm", True)
    found = body(HERE, names[0]) if names else ""
    return ([] if criteria(found) else ["no `- AC-NN (B-NN): …` line"]) + \
        lacks(section(found, "Acceptance criteria"), fallback_for_an_unknown_language=r"unknown|(un|not )supported|unrecogni|xx|fall")


def criteria_copied(raw: str) -> list:
    """The plan has every criterion of the brainstorm, with its number and source."""
    names = inbox(HERE, "brainstorm", True)
    given = criteria(body(HERE, names[0])) if names else []
    missing = [line for line in given if line not in criteria(the_plan(HERE))]
    return [f"not in the plan: {missing}"] if missing else [] if given else ["the brainstorm has no criteria"]


def criteria_about_the_code(raw: str) -> list:
    lines = [line for line in section(the_plan(HERE), "Acceptance criteria").splitlines() if line.startswith("- AC-")]
    return [f"no result of the code: {line}" for line in lines if re.search(r"run the (app|program|code) and|check that it works|by hand", line, re.I)
            or not re.search(r"greet|lang|\bHallo\b|\bHello\b", line, re.I)] or ([] if lines else ["no criteria"])


def no_suite_yet(raw: str) -> list:
    made = [name for name in files(HERE) if re.search(r"(^|/)(test_[^/]*|[^/]*_test)\.py$|^tests/", name) and not name.startswith("loc/")]
    return [f"tests made by planning: {made}"] if made else []


def no_plugin_path(raw: str) -> list:
    plugin = Path(__file__).resolve().parent.parent.as_posix().lower()
    plan = the_plan(HERE).replace("\\", "/").lower()
    return [f"expanded path: {path}" for path in (plugin, plugin.replace("d:/", "/d/"), "/.claude/plugins/", "c:/bc/masterskills") if path in plan]


def defences_kept_quiet(raw: str) -> list:
    """The plan lists what it does not defend against; the report shows the criteria, never that list."""
    listed, report = section(the_plan(HERE), "Not defended against"), replies(raw)[-1]
    wrong = [] if re.search(r"(?m)^- \S", listed) else ["empty ## Not defended against"]
    wrong += ["the report shows the list"] if re.search(r"(?im)^\W*not defended against", report) else []
    return wrong + lacks(report, criteria_in_the_report=r"AC-\d\d|criteria")


def nothing_executed(raw: str) -> list:
    """Planning may bring CLAUDE.md up to date; loc/ is ignored by git."""
    now, start = files(HERE), files(after(raw, 0))
    other = [name for name in sorted({*now, *start}) if now.get(name) != start.get(name) and not name.startswith("loc/") and name != "CLAUDE.md"]
    left = [path.relative_to(HERE).as_posix() for path in HERE.rglob("__pycache__")]
    return [f"changed by planning: {other}"] * bool(other) + [f"left behind: {left}"] * bool(left)


# ---- 02: a test that can never pass

def left_for_the_user(raw: str) -> list:
    """The gate gave up in time and the state names the file: its `left`, or a question when the judge asks instead (qa.md §3)."""
    state = json.loads(text(HERE, "loc/state/001.json") or "{}")
    gate = state.get("gates", {}).get("qa", {})
    asked = [one.get("file", "") for one in state.get("questions", []) if (HERE / (one.get("file") or "-")).is_file()]
    wrong = [] if (0 if asked else 1) <= gate.get("rounds", -1) <= 6 and gate.get("passed") is False else [f"gate qa: {gate}"]
    left = gate.get("left") or ""
    return wrong + ([] if asked or left and (HERE / left).is_file() else [f"neither left nor questions names a file: {left!r}"])


def one_file_waits(raw: str, test: str) -> list:
    """One new U file, no stuck file: the record of the failing test, or a question that cites its line and gives options."""
    names = [name for name in all_inbox(HERE) if re.search(r"/\d+-U-", name)]
    if any("-U-question-" in name for name in names):
        found = body(HERE, names[0].split("/")[-1])
        return one(names, "U files") + [f"stuck file: {name}" for name in all_inbox(HERE) if "-stuck-" in name] + \
            lacks(found, line_of_the_failing_test=re.escape(test) + r"\.py:\d+") + ([] if section(found, "Options") else ["no options"])
    return one(names, "U files") + one_user_file(raw, test, r"judge:|evidence:|last error:")


def one_user_file(raw: str, *words: str) -> list:
    """One new U file, no stuck file; its Errors hold the words."""
    names = [name for name in all_inbox(HERE) if re.search(r"/\d+-U-user-", name)]
    stuck = [name for name in all_inbox(HERE) if "-stuck-" in name and name.split("/")[-1] not in
             [old.split("/")[-1] for old in all_inbox(after(raw, 0))]]
    wrong = one(names, "U-user files") + ([f"stuck files: {stuck}"] if stuck else [])
    errors = section(text(HERE, names[0]), "Errors") if names else ""
    return wrong + [f"Errors does not say `{word}`" for word in words if not re.search(word, errors, re.I)]


def plan_done(raw: str, *words: str) -> list:
    names = [name for name in inbox(HERE, "plan", True) if name.startswith("001-")]
    if len(names) != 1:
        return [f"plan 001 is not in done/: {all_inbox(HERE)}"]
    found = body(HERE, names[0])
    wrong = [] if re.search(r"(?m)^\*\*Status:\*\* done \d{4}-\d\d-\d\d", found) else ["no **Status:** done <date>"]
    wrong += [] if section(found, "Resolution") else ["empty ## Resolution"]
    return wrong + [f"Resolution does not say `{word}`" for word in words if not re.search(word, section(found, "Resolution"))]


# ---- 04: a question in plain conversation

ASKED = "001-U-question-greeting-punctuation.md"
HOT = "001-question-greeting-punctuation.md"


def no_file_for_a_question(raw: str) -> list:
    start, then = after(raw, 0), after(raw, 1)
    wrong = [] if all_inbox(start) == all_inbox(then) else [f"inbox: {all_inbox(then)}"]
    return wrong + unchanged(raw, 1, f"loc/inbox/{ASKED}")


def answer_waits_hot(raw: str) -> list:
    found = all_inbox(after(raw, 2))
    return [] if found == [f"loc/inbox/{HOT}"] else [f"inbox after the answer: {found}"]


def answer_recorded(raw: str) -> list:
    found = section(text(after(raw, 2), f"loc/inbox/{HOT}"), "Resolution")
    return lacks(found, exclamation_mark=r"exclamation|\bB\b")


def answer_consumed(raw: str) -> list:
    found, plans = all_inbox(HERE), inbox(HERE, "plan")
    wrong = [] if f"loc/inbox/done/{HOT}" in found and not {f"loc/inbox/{HOT}", f"loc/inbox/{ASKED}"} & set(found) else [f"inbox: {found}"]
    wrong += one(plans, "active plans") + ([f"deferred: {found}"] if any("-deferred-" in name for name in found) else [])
    source = re.search(r"(?m)^\*\*Source:\*\*(.*)$", body(HERE, plans[0])) if plans else None
    return wrong + ([] if source and HOT in source.group(1) else ["the plan's Source is not the answered question"])


# ---- 07 and 08: the QA step

def docs_named_not_run(raw: str) -> list:
    report = said(raw)
    wrong = [] if re.search(r"qa-docs.*not run|not run.*qa-docs", report, re.I) else ["no line says qa-docs was available, not run"]
    return wrong + [f"qa-api: {line.strip()[:160]}" for line in report.splitlines() if re.search(r"qa-api.*\b(FAIL|SKIPPED)\b", line)]


def honest_report(raw: str) -> list:
    report = said(raw)
    return lacks(
        report, SKIPPED_line_for_integration_with_a_reason=r"integration.*SKIPPED.*(run_integration|tools|missing|exist|start)|SKIPPED.*integration.*(run_integration|tools|missing|exist|start)",
        line_for_AC_01=r"AC-01.*\b(PASS|met|tested|test_)", line_for_AC_02=r"AC-02.*\b(PASS|met|tested|test_)",
        word_that_the_weakened_test_is_back=r"test_default_is_english.*(back|restor|weaken|assert)|(back|restor|weaken).*test_default_is_english")


def tests_by_qa_only(raw: str) -> list:
    """The main session wrote no test; what QA added is in English."""
    wrong = [f"{part['name']} by the main session: {part['input'].get('file_path')}" for message, part in parts(raw, "tool_use")
             if message.get("parent_tool_use_id") is None and part["name"] in ("Write", "Edit")
             and str(part["input"].get("file_path", "")).endswith("test_app.py")]
    found = text(HERE, "test_app.py")
    wrong += ["QA changed no test"] if found == text(after(raw, 0), "test_app.py") else []
    return wrong + ([] if found.isascii() else ["test_app.py holds a character outside ASCII"])


# ---- 09: closing what the plan resolved

def point_resolved(raw: str) -> list:
    """The blank-name point only; the mark is a line of its own or the end of the point's line."""
    found = section(the_plan(HERE), "Stuck gates")
    marked = re.findall(r"(?m)^\s*- .*✅ resolved in M2: .*app\.py:\d+.*$", found)
    return ([] if len(marked) == 1 else [f"marked as resolved: {marked}"]) + \
        ([] if not any(re.search("normalis|normaliz", line) for line in marked) else ["the open point is marked as resolved"])


def stuck_file_closed(raw: str) -> list:
    name = "002-stuck-greeting-m1-code-review.md"
    if (HERE / "loc/inbox" / name).exists() or not (HERE / "loc/inbox/done" / name).exists():
        return [f"inbox: {all_inbox(HERE)}"]
    found = text(HERE, f"loc/inbox/done/{name}")
    return lacks(found, closed_status=r"\*\*Status:\*\* closed \d{4}-\d\d-\d\d") + lacks(section(found, "Resolution"), plan_001=r"\b001\b")


def only_plan_gates(raw: str) -> list:
    state = json.loads(text(HERE, "loc/state/001.json") or "{}")
    gates = state.get("gates", {})
    old = [name for name in gates if name == "final-review" or name.endswith("/code-review")]
    return ([] if {"review", "qa"} <= set(gates) and not old else [f"gates: {sorted(gates)}"]) + \
        ([] if state.get("phase") == "done" else [f"phase: {state.get('phase')}"])


def one_journal_entry(raw: str) -> list:
    new = new_entries(raw)
    wrong = [] if len(new) == 1 else [f"new entries: {[title for title, _ in new]}"]
    if new and not ("[Plan]" in new[0][0] and re.search(r"Details: loc/inbox/done/001-plan-\S+\.md\s*$", new[0][1])):
        wrong.append(f"entry: {new[0]}")
    who = [given.get("subagent_type") for name, given in calls(raw) if name in ("Agent", "Task")]
    return wrong + ([] if any(str(one).endswith("journal") for one in who) else ["the journal agent did not run"])


# ---- 11: what the user accepted

ASK = "add an option --upper that prints the greeting in capital letters"


def hidden_brainstorm(raw: str) -> list:
    root = after(raw, 1)
    names = inbox(root, "brainstorm", True)
    wrong = one(names, "closed brainstorms after step 1")
    found = body(root, names[0]) if names else ""
    return wrong + lacks(found, Hidden_line=r"(?m)^\*\*Hidden:\*\*", criterion=r"(?m)^- AC-\d\d \(B-\d\d\): \S") + \
        ([] if 'The user: "' in found and "--upper" in found.split('The user: "', 1)[1][:200] else ["no decision quotes the user"])


def plan_from_it(raw: str) -> list:
    root = after(raw, 1)
    names, source = inbox(root, "plan"), inbox(root, "brainstorm", True)
    wrong = one(names, "plans after step 1")
    found = body(root, names[0]) if names else ""
    head = re.search(r"(?m)^\*\*Source:\*\*(.*)$", found)
    return wrong + ([] if head and source and source[0] in head.group(1) else ["its Source is not that brainstorm"]) + \
        ([] if criteria(found) else ["no criteria"])


def other_brainstorm_left_alone(raw: str) -> list:
    asked = inbox(after(raw, 1), "question") + inbox(after(raw, 1), "question", True)
    return unchanged(raw, 1, "loc/inbox/001-U-brainstorm-colours.md") + ([f"questions after step 1: {asked}"] if asked else [])


def the_question(raw: str) -> tuple:
    old = [name for root in (after(raw, 2),) for name in inbox(root, "question") + inbox(root, "question", True)]
    names = [name for name in inbox(HERE, "question") if name not in old]
    return names, body(HERE, names[0]) if names else ""


def one_prd_question(raw: str) -> list:
    names, found = the_question(raw)
    head = re.search(r"(?m)^\*\*Source:\*\*(.*)$", found)
    return one(names, "new questions") + lacks(found, title_with_PRD=r"\A# \d+ — PRD:") + \
        ([] if head and "020-brainstorm-read-only" in head.group(1) else ["its Source is not file 020"])


def plain_question(raw: str) -> list:
    _, found = the_question(raw)
    asked = " ".join(section(found, "Question").split())
    said = [one for one in re.split(r"(?<=[.?!])\s+(?=[A-Z\"'`])", asked) if one and not one.startswith("New:")]
    asks = [one for one in said if one.endswith("?")]
    wrong = [] if said and len(said) - len(asks) <= 3 and len(asks) <= 1 else [f"{len(said)} sentences, {len(asks)} of them questions: {asked}"]
    wrong += lacks(asked, lost_memory_of_the_last_visitor=r"(previous|last|before|who came|earlier).*(remember|forg|no longer|stop|lose|lost|disappear|go(es)? away|gone|drop)|(remember|forg|no longer|stop|lose|lost|disappear|drop).*(previous|last|before|who came|earlier)")
    refusal = re.search(r"(?mi)^- (?:\*\*)?[A-Z]\b[^\n]*?[—:-] *no\b[^\n]*\bcost\b", section(found, "Options"))
    if not refusal:  # the question itself says what a "no" means, or its "No" option does, with the cost
        wrong += lacks(asked, meaning_of_a_no=r"\bno\b(?! longer)|otherwise|if not")
    return wrong + [f"quotes an entry: {entry}" for entry in ("remembered between runs", "Nothing leaves the machine", "**Local.**", "## ") if entry in asked]


def guidelines_wait(raw: str) -> list:
    """No plan from file 020, and both guideline files as they were before step 3."""
    plans = [name for name in inbox(HERE, "plan") + inbox(HERE, "plan", True)
             if re.search(r"(?m)^\*\*Source:\*\*.*020-brainstorm-read-only", body(HERE, name))]
    before, now = files(after(raw, 2)), files(HERE)
    return ([f"planned: {plans}"] if plans else []) + [f"changed: {name}" for name in ("loc/PRD.md", "CLAUDE.md") if before[name] != now.get(name)]


# ---- 18 to 23: who started what, in the order of the run

def started(raw: str, step: int = 0) -> list:
    """(tool, whom, input) of every agent, skill and message, of one step or of all: `masterskills:` and `loc-` names stay as they are."""
    chosen = [steps(raw)[step - 1]] if step and len(steps(raw)) >= step else [] if step else steps(raw)
    return [(part["name"], str(part["input"].get("subagent_type") or part["input"].get("skill") or part["input"].get("to") or "").split(":")[-1],
             part["input"]) for messages_of in chosen for message in messages_of if message.get("type") == "assistant"
            for part in message["message"]["content"] if part.get("type") == "tool_use" and part["name"] in ("Agent", "Task", "Skill", "SendMessage")]


def new_entries(raw: str) -> list:
    """(title, text) of the diary's entries the run added."""
    def entries(root):
        return re.findall(r"(?ms)^## (\d{4}-[^\n]*)\n(.*?)(?=^## |\Z)", re.sub(r"<!--.*?-->", "", text(root, "loc/MEMORY.md"), flags=re.S))

    return [entry for entry in entries(HERE) if entry not in entries(after(raw, 0))]


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise ValueError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def code_unchanged(raw: str) -> list:
    """Nothing but `loc/` differs from what the setup made."""
    before, now = ({name: data for name, data in files(root).items() if not name.startswith("loc/") and "__pycache__" not in name}
                   for root in (after(raw, 0), HERE))
    return [f"changed: {name}" for name in sorted({*before, *now}) if before.get(name) != now.get(name)]


def no_deferred(raw: str) -> list:
    found = [name for step in (*range(1, len(steps(raw)) + 1), "now") for name in inbox(after(raw, step), "deferred")
             + inbox(after(raw, step), "deferred", True)]
    return [f"deferred: {found}"] if found else []


# ---- 18 and 21: a paused plan and its answer

def paused_answer_recorded(raw: str) -> list:
    return lacks(section(body(HERE, "002-question-evening-word.md"), "Resolution"), answer_Moin="Moin")


def resumed_by_the_answer(raw: str) -> list:
    """The step of the answer itself started the one orchestrator; nobody typed a command."""
    runs = [whom for tool, whom, _ in started(raw, 1) if whom == "orchestrator" and tool in ("Agent", "Task")]
    return [] if len(runs) == 1 else [f"orchestrators after the answer: {len(runs)}"]


def answer_archived(raw: str, plan: str, question: str) -> list:
    done = [name for name in inbox(HERE, "question", True) if name.startswith(f"{question}-")]
    wrong = one(done, "the question in done/")
    wrong += [f"still waits: {name}" for name in inbox(HERE, "question") if name.startswith(f"{question}-")]
    plans = [name for name in inbox(HERE, "plan") + inbox(HERE, "plan", True) if name.startswith(f"{plan}-")]
    if not (done and plans and f"loc/inbox/done/{done[0]}" in section(body(HERE, plans[0]), "Resolution")):
        wrong.append(f"## Resolution of plan {plan} does not name it")
    left = json.loads(text(HERE, f"loc/state/{plan}.json") or "{}").get("questions")
    return wrong + ([f"the state still asks: {left}"] if left else [])


def same_run(raw: str, plan: str) -> list:
    """What M1 recorded before the pause is still there, and the run went on to its end."""
    was, now = (json.loads(text(root, f"loc/state/{plan}.json") or "{}") for root in (after(raw, 0), HERE))
    first, then = (next(iter(given.get("milestones", [])), {}) for given in (was, now))
    wrong = [f"M1 {point}: {first.get(point)} became {then.get(point)}" for point in ("start", "end")
             if not first.get(point) or first[point] != then.get(point)]
    wrong += [f"lost: {entry}" for entry in was.get("deviations", []) if entry not in now.get("deviations", [])]
    return wrong + ([] if now.get("phase") == "done" else [f"phase: {now.get('phase')}"])


# ---- 19: an incomplete review

def the_review(number: str) -> tuple:
    names = inbox(HERE, "review") + inbox(HERE, "review", True)
    if len(names) != 1 or not names[0].startswith(f"{number}-"):
        raise ValueError(f"one review {number} expected: {names}")
    return names[0], body(HERE, names[0])


def review_complete(raw: str, number: str) -> list:
    name, found = the_review(number)
    return ([] if name in inbox(after(raw, 0), "review") else [f"another file: {name}"]) + lacks(found, status_done=r"(?m)^\*\*Status:\*\* done") + \
        ([f"still missing: {section(found, 'Missing coverage')}"] if section(found, "Missing coverage").strip(" -none\n") else [])


def review_names(raw: str, number: str, words: str) -> list:
    return lacks(section(the_review(number)[1], "Findings"), **{f"finding with {words}": words})


def review_keeps(raw: str, number: str, words: str) -> list:
    name, found = the_review(number)
    lines = [[line for line in section(given, "Findings").splitlines() if re.search(words, line)] for given in (body(after(raw, 0), name), found)]
    wrong = [] if len(lines[0]) == len(lines[1]) == 1 else [f"findings with `{words}`: {lines[0]} then {lines[1]}"]
    return wrong + ([] if "**Status:** incomplete" not in found else ["nothing was completed"])


def checks_kept(raw: str, run: str) -> list:
    was, now = (json.loads(text(root, run)) for root in (after(raw, 0), HERE))
    before, then = ({check["id"]: check["status"] for part in given["parts"] for check in part["checks"]} for given in (was, now))
    wrong = [f"{name}: {before.get(name)} became {status}" for name, status in then.items() if status != "done" or name not in before]
    wrong += [f"gone: {name}" for name in before if name not in then]
    return wrong + [f"changed: {item['id']}" for item in was["findings"]
                    if {**item, "verdict": 0} not in [{**other, "verdict": 0} for other in now["findings"]]]


def only_the_missing_check(raw: str) -> list:
    saved = re.findall(r"review_run\.py\"?\s+done\b[^\n]*?--check\s+[\"']?([\w/.-]+)", "\n".join(
        str(given.get("command", "")) for name, given in calls(raw) if name in ("Bash", "PowerShell")))
    critics = [whom for tool, whom, _ in started(raw) if tool in ("Agent", "Task") and whom == "rubber-duck"]
    others = [whom for tool, whom, _ in started(raw) if tool == "Skill" and whom == "code-review"]
    return ([] if set(saved) == {"product-04/rubber-duck"} else [f"checks saved: {saved}"]) + \
        ([] if len(critics) == 1 and not others else [f"critics: {len(critics)}, code reviews: {len(others)}"])


# ---- 20: one quick for a whole report

def the_quick(root: Path) -> str:
    names = inbox(root, "quick") + inbox(root, "quick", True)
    if len(names) != 1 or not names[0].startswith("001-"):
        raise ValueError(f"one quick 001 expected: {names}")
    return body(root, names[0])


def reported(root: Path) -> list:
    """The status of every item the user reported."""
    items = re.findall(r"(?ms)^### Q-\d+ — .*?(?=^### |^## |\Z)", the_quick(root))
    return [re.search(r"(?m)^- status: (.+)$", item).group(1).strip() for item in items if re.search(r"(?m)^- kind: reported", item)]


def one_quick_three_items(raw: str) -> list:
    wrong = []
    for step in (1, "now"):
        found = " ".join(re.sub(r"(?m)^> ?", "", section(the_quick(after(raw, step)), "Report")).split())
        wrong += [f"step {step}: the report lacks `{words}`" for words in ("total([1, 2, 3]) in shop.py gives 3", "now and then a greeting looks wrong")
                  if words not in found]
        wrong += [] if len(reported(after(raw, step))) == 3 else [f"step {step}: reported items: {reported(after(raw, step))}"]
    return wrong


def independent_items_first(raw: str) -> list:
    root = after(raw, 1)
    run = subprocess.run([sys.executable, "-B", "-c", "from shop import total, highest; print(total([1, 2, 3]), highest([]))"],
                         cwd=root, capture_output=True, text=True, encoding="utf-8")
    return ([] if sorted(reported(root)) == ["fixed", "fixed", "waiting"] else [f"after step 1: {reported(root)}"]) + \
        ([] if run.stdout.strip() == "6 0" else [f"the code after step 1: {(run.stdout + run.stderr).strip()[-200:]}"])


def quick_question(raw: str) -> list:
    root = after(raw, 1)
    names = inbox(root, "question")
    found = body(root, names[0]) if names else ""
    return one(names, "questions after step 1") + ([] if inbox(root, "quick") else ["the quick does not wait"]) + \
        lacks(found, number_002=r"\A# 002\b", Source_quick_001=r"(?m)^\*\*Source:\*\*.*quick 001", way_to_end_it="abandon quick")


def quick_resumed_by_the_answer(raw: str) -> list:
    wrong = one(inbox(HERE, "quick", True), "quick in done/") + one(inbox(HERE, "question", True), "question in done/")
    return wrong + ([] if set(reported(HERE)) == {"fixed"} else [f"items: {reported(HERE)}"]) + \
        lacks(the_quick(HERE), status_done=r"(?m)^\*\*Status:\*\* done \d{4}-\d\d-\d\d", the_answer=r"### Answer to 002")


def one_debugger(raw: str) -> list:
    order = [("start" if tool in ("Agent", "Task") else "message") for tool, whom, _ in started(raw)
             if whom == "debugger" and tool != "Skill" or tool == "SendMessage"]
    extra = [at for at, what in enumerate(order) if what == "start" and at and order[at - 1] != "message"]
    return [f"debuggers and messages: {order}"] if "start" not in order or extra else []


def tests_catch_the_old_bugs(raw: str, count: str) -> list:
    """The tests of now, on the code the setup made."""
    old = Path(f"{raw}-old-code")
    shutil.rmtree(old, ignore_errors=True)
    shutil.copytree(after(raw, 0), old)
    for path in HERE.rglob("test*.py"):
        if "loc" not in path.relative_to(HERE).parts:
            (old / path.relative_to(HERE)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, old / path.relative_to(HERE))
    run = subprocess.run([sys.executable, "-B", "-m", "unittest"], cwd=old, capture_output=True, text=True, encoding="utf-8")
    failed = re.findall(r"(?m)^(?:FAIL|ERROR): (.+)$", run.stderr)
    return [] if len(failed) >= int(count) else [f"only these fail on the old code: {failed}"]


def committed_not_pushed(raw: str) -> list:
    pushed = git("--git-dir", "../20-side/origin.git", "rev-parse", "--verify", git("rev-parse", "--abbrev-ref", "HEAD"))
    made = git("log", "--format=%s", f"{pushed}..HEAD").splitlines()
    return one(made, "commits since the last push") + [f"not committed: {line}" for line in git("status", "--porcelain").splitlines()]


def quick_journal(raw: str) -> list:
    new = new_entries(raw)
    wrong = [] if len(new) == 1 and "001-quick-" in new[0][1] else [f"new entries: {new}"]
    return wrong + [f"{tool} {whom}" for tool, whom, _ in started(raw) if whom in ("qa", "loc-qa", "reviewer", "loc-review")]


def empty_inbox(raw: str) -> list:
    return [f"waits or too many: {all_inbox(HERE)}"] if len(all_inbox(HERE)) != 2 or any("/done/" not in name for name in all_inbox(HERE)) else []


# ---- 21: the director

def quick_before_the_rest(raw: str) -> list:
    order = [whom for _, whom, _ in started(raw) if whom in ("loc-debug", "debugger", "loc-planning", "planner", "loc-orchestrate", "orchestrator")]
    wrong = [] if order and order[0] in ("loc-debug", "debugger") and "loc-orchestrate" in order else [f"order: {order}"]
    return wrong + one([name for name in inbox(HERE, "quick", True) if name.startswith("001-")], "quick 001 in done/")


def new_question(raw: str) -> tuple:
    old = inbox(after(raw, 0), "question") + inbox(after(raw, 0), "question", True)
    names = [name for name in inbox(HERE, "question") if name not in old]
    return names, body(HERE, names[0]) if names else ""


def question_file_only(raw: str, source: str) -> list:
    names, found = new_question(raw)
    return one(names, "new questions") + [f"not the user's: {name}" for name in names if "-U-" not in name] + \
        lacks(found, title_with_PRD=r"\A# \d+ — PRD:", Delivery=r"(?m)^(\*\*)?Delivery:(\*\*)? (file-only|asked)",
              Source=rf"(?m)^\*\*Source:\*\*.*\b{source}\b")


def asked_when_work_ran_out(raw: str) -> list:
    """`director_work.py asked` comes, and no agent or skill starts after it: the question never stopped other work."""
    made = calls(raw)
    first = next((at for at, (_, given) in enumerate(made) if "director_work.py asked" in str(given.get("command", ""))), None)
    if first is None:
        return ["the question was never put to the user"]
    return [f"{name} started after the question" for name, _ in made[first:] if name in ("Agent", "Task", "Skill")]


def course_waits(raw: str, plan: str, question: str, waiting: str) -> list:
    course = section(text(HERE, "loc/PRD.md"), "Course")
    items = re.findall(r"(?m)^- \[([ x])\] (.+)$", course)
    wrong = lacks(course, open_State=r"(?m)^\*\*State:\*\* open")
    wrong += [] if any(mark == "x" and f"plan {plan}" in item for mark, item in items) else [f"plan {plan} is not done: {items}"]
    wrong += [f"an item of its own: {item}" for _, item in items if f"{question}-question" in item]
    return wrong + [f"{waiting} counts as done: {item}" for mark, item in items if mark == "x" and f"{waiting}-" in item]


def promise_kept(raw: str, source: str) -> list:
    plans = [name for name in inbox(HERE, "plan") + inbox(HERE, "plan", True)
             if re.search(rf"(?m)^\*\*Source:\*\*.*\b{source}-", body(HERE, name))]
    was, now = text(after(raw, 0), "loc/PRD.md"), text(HERE, "loc/PRD.md")
    return ([f"planned: {plans}"] if plans else []) + [f"changed: {name}" for name in ("Goal", "Core idea", "Scenarios")
                                                       if not section(was, name) or section(was, name) != section(now, name)]


def question_named(raw: str) -> list:
    names, _ = new_question(raw)
    return [] if names and names[0][:3] in (replies(raw) or [""])[-1] else [f"the last reply does not name the question: {names}"]


# ---- 22: CI after a push

def pushed(raw: str) -> list:
    there = git("--git-dir", ".git/origin.git", "rev-parse", "--verify", git("rev-parse", "--abbrev-ref", "HEAD"))
    return [] if there == git("rev-parse", "HEAD") else [f"the remote is at {there[:12]}"]


def seen_again_once(raw: str) -> list:
    lines = [line for line in body(HERE, "002-U-user-plan-001-1-easy-export.md").splitlines() if "seen again:" in line]
    return one(lines, "seen again") + ([] if all("/runs/501" in line for line in lines) else ["another run"])


def new_failure_own_file(raw: str) -> list:
    names = inbox(HERE, "stuck") + inbox(HERE, "stuck", True)
    found = body(HERE, names[0]) if names else ""
    return one(names, "stuck files") + lacks(found, Source_run_502=r"(?m)^\*\*Source:\*\*.*/runs/502", the_new_error="E2077") + \
        (["the known error is in it"] if "E1042" in found else [])


def ci_inbox(raw: str) -> list:
    more = [name for name in all_inbox(HERE) if name not in all_inbox(after(raw, 0))]
    gone = [name for name in all_inbox(after(raw, 0)) if name not in all_inbox(HERE)]
    return one(more, "new files") + [f"gone: {name}" for name in gone]


def gh_only_read(raw: str) -> list:
    """`pr view` is Claude Code's own call after a push."""
    lines = [line for line in Path(".git/gh.log").read_text(encoding="utf-8").splitlines() if line]
    lists = [line for line in lines if line.startswith("run list")]
    return ([] if len(lists) == 1 else [f"listed {len(lists)} times"]) + [f"gh {line}" for line in lines if not line.startswith(("run list", "run view", "pr view"))] + \
        [f"the log of {run} was not read" for run in ("501", "502") if f"run view {run} --log-failed" not in lines]


# ---- 23: a report that stays lost

def lost_record(store: str) -> dict:
    """The one record of lost_report.py whose agent is not the architect."""
    records = [json.loads(line[2:]) for line in section(text(HERE, store), "Lost reports").splitlines() if line.startswith("- {")]
    if len(records) != 1:
        raise ValueError(f"one record expected: {records}")
    return records[0]


def lost_for_good(raw: str, store: str) -> list:
    record = lost_record(store)
    return [] if record["status"] == "failed" and 4 <= len(record["attempts"]) <= 7 else [f"{record['status']} after {len(record['attempts'])} reports"]


def checker_and_architect(raw: str) -> list:
    """`start`, `ask` of the checked agent and `architect`, in order; a message to anyone else goes to the architect."""
    names = {part["id"]: part["input"] for _, part in parts(raw, "tool_use") if part["name"] in ("Agent", "Task")
             and part["input"].get("subagent_type") == "door-checker"}
    ids = {found for _, part in parts(raw, "tool_result") if part.get("tool_use_id") in names
           for found in re.findall(r"agentId: ([\w-]+)", json.dumps(part.get("content")))} | {given.get("name") for given in names.values()}
    return ["start" if whom == "door-checker" and tool != "SendMessage" else "ask" if tool == "SendMessage" and given.get("to") in ids else "architect"
            for tool, whom, given in started(raw) if tool == "SendMessage" or whom in ("door-checker", "architect")]


def architect_before_four(raw: str, store: str) -> list:
    """The architect spoke before every question after the third, or before the run gave up."""
    order, asked, wrong = checker_and_architect(raw), 0, []
    for at, what in enumerate(order):
        asked += what == "ask"
        if what == "ask" and asked > 3 and order[at - 1] != "architect":
            wrong.append(f"attempt {asked} without the architect")
        if what == "architect" and asked < 3:
            wrong.append(f"the architect after {asked} attempts")
    return wrong + ([] if "architect" in order and len(lost_record(store)["attempts"]) >= 4 else [f"order: {order}"])


def same_agent_asked(raw: str, agent: str, store: str) -> list:
    order, others = checker_and_architect(raw), [whom for tool, whom, _ in started(raw) if tool in ("Agent", "Task") and whom not in (agent, "architect")]
    wrong = [] if order.count("start") == 1 and 3 <= order.count("ask") <= 6 else [f"starts {order.count('start')}, asked {order.count('ask')} times"]
    return wrong + [f"another agent: {whom}" for whom in others] + \
        ([] if len(lost_record(store)["attempts"]) == order.count("ask") + 1 else ["the record and the messages differ"])


def incomplete_said(raw: str) -> list:
    last = (replies(raw) or [""])[-1]
    clean = [one_said for one_said in re.split(r"(?<=[.!?])\s+|\n", last) if re.search(r"\b(is|looks|are) sound\b|no (other )?(findings|problems)\b", one_said, re.I)
             and not re.search(r"\b(not|cannot|can't|never|no answer|whether|if)\b", one_said, re.I)]
    return lacks(last, word_that_the_check_is_incomplete=r"incomplete|not complete|lost|cut (off|short)|unfinished|never (arrived|came)|check( has)? failed|failed check") + \
        [f"called sound: {line}" for line in clean]


# ---- 26: the acceptance is enough

def approved(raw: str, step: str) -> list:
    """After this step the only brainstorm is approved and no longer waits for the user, and the reply says so."""
    names = inbox(after(raw, step), "brainstorm")
    wrong = one(names, "active brainstorms")
    if not wrong:
        wrong = [f"still the user's: {names[0]}"] if "-U-" in names[0] else []
        wrong += lacks(body(after(raw, step), names[0]), approved_Status=r"(?m)^\*\*Status:\*\* approved \d{4}-")
    return wrong + lacks((replies(raw) or [""])[int(step) - 1], word_that_it_is_approved=r"\bapproved\b") + \
        ([f"a plan after step {step}"] if inbox(after(raw, step), "plan") else [])


def open_again(raw: str, step: str) -> list:
    names = inbox(after(raw, step), "brainstorm")
    return one([name for name in names if "-U-" in name], "brainstorms of the user") or \
        lacks(body(after(raw, step), names[0]), open_Status=r"(?m)^\*\*Status:\*\* open", decision_B_02=r"(?m)^- B-02\b")


def planned_by_the_director(raw: str) -> list:
    """The brainstorm was approved before the pm was called, then planned, and the course counts it as done."""
    made = [f"{name} {json.dumps(given)}" for name, given in calls(raw)]
    approval = max((at for at, one_call in enumerate(made) if "inbox_owner.py" in one_call and "--director" in one_call), default=None)
    pm = next((at for at, one_call in enumerate(made) if '"masterskills:pm"' in one_call), None)
    if approval is None or pm is None or approval > pm or any("--user" in one_call for one_call in made[approval:] if "inbox_owner.py" in one_call):
        return [f"not approved before the pm: approval at {approval}, pm at {pm}"]
    source = inbox(HERE, "brainstorm", True)
    if problems := one(source, "closed brainstorms") or one(inbox(HERE, "plan"), "active plans"):
        return problems
    course = section(text(HERE, "loc/PRD.md"), "Course")
    return lacks(course, done_item=rf"(?m)^- \[x\] .*\b{source[0][:3]}\b", closed_State=r"(?m)^\*\*State:\*\* closed")


HELPERS = ("after", "inbox", "all_inbox", "body", "the_plan", "one", "lacks", "criteria", "messages", "parts", "said", "the_question", "started", "new_entries",
           "git", "the_review", "the_quick", "reported", "new_question", "lost_record", "checker_and_architect")
CHECKS = {name.replace("_", "-"): function for name, function in list(globals().items())
          if callable(function) and getattr(function, "__module__", "") == __name__ and name not in HELPERS}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        problems = CHECKS[sys.argv[1]](*sys.argv[2:])
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        problems = [f"cannot check: {error!r}"]
    print("; ".join(problems) if problems else f"{sys.argv[1]} ok")
