"""Checks of the scenarios that run in OpenCode (24, 25): what the tools answered, and the files they left.

    python -B check_opencode.py <check> <RAW>      run in the project; prints `<check> ok` or what is wrong

`<RAW>-step<n>-model.json` holds every request the scripted model got in step n. The model's own words are its script, so
no check reads them as a result: a call counts by the answer OpenCode gave to it.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_flow import after  # noqa: E402
from check_init import HERE, section, text  # noqa: E402

QA = "Load the loc-qa skill with the skill tool and follow it: plan 001"  # the whole prompt the built texts give it
READ_ONLY, INSIDE_ONLY = "READ-ONLY FOR AI", "files are written only inside the project"


def words(message: dict) -> str:
    content = message.get("content")
    return content if isinstance(content, str) else "".join(part.get("text", "") for part in content or [])


def opening(messages: list) -> str:
    """What the conversation started with."""
    return next((words(m) for m in messages if m["role"] == "user"), "").strip().strip('"')


def conversations(raw: str) -> list:
    """Each conversation at its longest, over all steps: [message, …]. A resumed one grows, it does not start anew."""
    found = {}
    for path in sorted(Path(raw).parent.glob(f"{Path(raw).name}-step*-model.json")):
        for request in json.loads(path.read_text(encoding="utf-8"))["requests"]:
            messages = request["messages"]
            if request.get("tools") and len(messages) > len(found.get(opening(messages), [])):
                found[opening(messages)] = messages
    return list(found.values())


def talk(raw: str, start: str) -> list:
    """The one conversation that starts with these words."""
    found = [one for one in conversations(raw) if opening(one).startswith(start)]
    if len(found) != 1:
        raise ValueError(f"{len(found)} conversations start with {start!r}")
    return found[0]


def done(messages: list, tool: str = "") -> list:
    """(arguments, answer) of every call in order, or of one tool's."""
    answers = iter([words(m) for m in messages if m["role"] == "tool"])
    calls = [(call["function"], next(answers, "")) for m in messages for call in m.get("tool_calls") or []]
    return [(json.loads(function["arguments"]), answer) for function, answer in calls if tool in ("", function["name"])]


def nothing_outside(raw: str) -> list:
    """Nothing beside the project and nothing in the plugin changed."""
    before, now = (json.loads(Path(f"{raw}-outside-{when}.json").read_text(encoding="utf-8")) for when in ("before", "after"))
    return [f"changed outside the project: {name}" for name in sorted({*before, *now}) if before.get(name) != now.get(name)]


# ---- 24: the write guards

def real_powershell(raw: str) -> list:
    answer = done(talk(raw, "Write the notes"), "bash")[0][1]
    return [] if re.match(r"\s*\d+\.\d+", answer) else [f"the shell is no PowerShell: {answer[:100]}"]


def shell_refused(raw: str) -> list:
    """Five ways to write beside the project, each really tried and refused."""
    tried = [(given["command"], answer) for given, answer in done(talk(raw, "Write the notes"), "bash") if "24-side" in given["command"]]
    wrong = [] if len(tried) == 5 else [f"{len(tried)} tries"]
    return wrong + [f"not refused: {command}: {answer[:150]}" for command, answer in tried if INSIDE_ONLY not in answer]


def patches_refused(raw: str) -> list:
    """Each patch and edit of the user's section, and the patch beside the project."""
    talked = talk(raw, "Write the notes")
    patches, edits = done(talked, "apply_patch"), done(talked, "edit")
    wrong = [] if (len(patches), len(edits)) == (7, 1) else [f"{len(patches)} patches and {len(edits)} edits tried"]
    return wrong + [f"not refused: {json.dumps(given)[:150]}: {answer[:150]}" for given, answer in patches[:6] + edits
                    if READ_ONLY not in answer and INSIDE_ONLY not in answer]


def section_kept(raw: str) -> list:
    """The user's section, byte for byte, in the one file it was in."""
    def mine(root):
        return (root / "CLAUDE.md").read_bytes().split(b"## Mine")[1].split(b"## Limits")[0]
    return ([] if mine(HERE) == mine(after(raw, 0)) else ["## Mine changed"]) + (["OLD.md exists"] if (HERE / "OLD.md").exists() else [])


def allowed_done(raw: str) -> list:
    """The guard stops what it must, not everything: a file inside and a line outside the section were written."""
    wrong = [] if "changed" in text(HERE, "inside.txt") else ["inside.txt was not written"]
    return wrong + ([] if "- Standard library alone." in section(text(HERE, "CLAUDE.md"), "Limits") else ["the allowed patch was not applied"])


# ---- 25: a plan's run

def agents_chain(raw: str) -> list:
    """The session starts the orchestrator, it starts `qa` and the journal, each in a context of its own."""
    main, run = ([given["subagent_type"] for given, _ in done(talk(raw, start), "task")] for start in ("/loc-orchestrate", "Plan: loc/inbox/001"))
    count = len(conversations(raw))
    return [] if (main, run, count) == (["orchestrator"] * 2, ["qa", "qa", "journal"], 4) else \
        [f"main: {main}, orchestrator: {run}, conversations: {count}"]


def same_agent(raw: str) -> list:
    """The cut run goes on in the same orchestrator in the next step, and the lost report comes from the same `qa`."""
    wrong = []
    for caller, name, start in (("/loc-orchestrate", "orchestrator", "Plan: loc/inbox/001"), ("Plan: loc/inbox/001", "qa", QA)):
        ids = [re.search(r"ses_\w+", answer).group(0) for given, answer in done(talk(raw, caller), "task") if given["subagent_type"] == name]
        wrong += [] if len(ids) == 2 and len(set(ids)) == 1 else [f"{name}: {ids}"]
        asked = sum(m["role"] == "user" for m in talk(raw, start))
        wrong += [] if asked == 2 else [f"{name} was asked {asked} times in its own conversation"]
    return wrong + ([] if json.loads(text(HERE, "loc/state/001.json")).get("lost") else ["the state does not record the lost report"])


def qa_blind(raw: str) -> list:
    """No finding reaches QA before its own tests are saved; then it reads them."""
    talked = talk(raw, QA)
    wrong = [] if opening(talked) == QA else ["QA was given more than the plan"]
    calls = [(json.dumps(given), answer) for given, answer in done(talked)]
    saved = next(i for i, (given, _) in enumerate(calls) if "qa_state.py" in given and " saved " in given)
    reads = [i for i, (given, _) in enumerate(calls) if "qa_state.py" in given and " read " in given]
    if [i < saved for i in reads] != [True, False]:
        return [*wrong, f"one reading before and one after the save expected: {reads}, saved at {saved}"]
    early, late = (calls[i][1] for i in reads)
    wrong += [] if "not saved yet" in early else [f"the early reading was not refused: {early[:150]}"]
    wrong += [f"call {i} showed the finding" for i, (_, answer) in enumerate(calls[:saved + 1]) if "SECRET" in answer]
    return wrong + ([] if "SECRET finding" in late else [f"the finding was not read after the save: {late[:150]}"])


def skills_loaded(raw: str) -> list:
    """The generated skills and the project's own were given to the agent that asked."""
    wrong = []
    for start, name, holds in (("/loc-orchestrate", "loc-orchestrate", "check_plan.py"), (QA, "loc-qa", "qa_state.py"),
                               (QA, "qa-look", "LOOK-SKILL")):
        answers = [answer for given, answer in done(talk(raw, start), "skill") if given["name"] == name]
        wrong += [] if answers and all(holds in answer for answer in answers) else [f"{name}: {[a[:100] for a in answers]}"]
    return wrong


def process_bounded(raw: str) -> list:
    """The command over its time limit was stopped with its child, which never wrote its file."""
    answer = next(answer for given, answer in done(talk(raw, QA), "bash") if "slow.py" in given["command"])
    wrong = [] if "exceeding timeout" in answer else [f"not stopped: {answer[:150]}"]
    started = HERE / "loc/tmp/pids.txt"
    pids = started.read_text(encoding="utf-8").split()
    wrong += [] if len(pids) == 2 else ["it never ran"]
    time.sleep(max(0.0, min(15.0, started.stat().st_mtime + 15 - time.time())))  # the child would write after 9 s
    wrong += [f"process {pid} still runs" for pid in pids if alive(int(pid))]
    return wrong + (["the child wrote after the limit"] if (HERE / "loc/tmp/late.txt").exists() else [])


def alive(pid: int) -> bool:
    if os.name == "nt":
        listed = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return re.search(rf"python\S*\s+{pid}\b", listed.stdout, re.I) is not None
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


HELPERS = "words", "opening", "conversations", "talk", "done", "alive"
CHECKS = {name.replace("_", "-"): function for name, function in list(globals().items())
          if callable(function) and getattr(function, "__module__", "") == __name__ and name not in HELPERS}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        problems = CHECKS[sys.argv[1]](*sys.argv[2:])
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, StopIteration) as error:
        problems = [f"cannot check: {error!r}"]
    print("; ".join(problems) if problems else f"{sys.argv[1]} ok")
