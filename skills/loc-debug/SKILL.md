---
name: loc-debug
description: Use when the user reports bugs or small faults outside a plan and wants them found and fixed (e.g. "loc-debug", "this doesn't work", "fix this bug", "why does it crash"). Takes the whole report at once, reproduces every matter with a command, pins it with a failing test, tests hypotheses cheapest first, fixes the cause and commits.
argument-hint: "[what goes wrong | error text | failing command]"
---

# loc-debug

Starts one `debugger` agent on the user's whole report. The agent reproduces, tests and fixes; this session only passes on what the user said, asks what is missing and reports. **Never fix on a guess**, and never do the agent's work here: its reading and its failed attempts would fill this conversation.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`. `quick_debug.py` stands for `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/quick_debug.py`; its `--help` lists the rest.

## 1. Start

1. Write the report to `loc/tmp/report.md`, word for word: every matter in `$ARGUMENTS` and in what the user wrote before it, with the error texts, commands, files and screenshot paths they gave. Never split it, never shorten it, never add a cause of your own: a guess is what the agent would confirm. Nothing says what goes wrong: an unfinished `loc/inbox/*-quick-*.md` is resumed (step 4); none: ask that one question first.
2. `quick_debug.py start --slug "<few words>" --title "<title>" --report-file loc/tmp/report.md`, with `--declined "<their words>"` when the user wants no commit. It makes the run's working plan, a `quick` file, or adds the report to the unfinished one. It is refused while `loc-planning` runs: say so to the user with its `next_action`, and never stop planning for it.
3. `open_plans` in its answer: read each. One that already covers something of the report: ask the user with `AskUserQuestion` whether to take part or the whole of it into this run. A running orchestrator of that plan is stopped first (`TaskStop`; its state file stays). Then `quick_debug.py plan --quick <NNN> --plan <MMM> --tasks "<only the accepted tasks>"`, or `--whole`. The plan waits until this run gives it back.
4. Start the agent, one for the whole quick:

```
Agent(subagent_type: "masterskills:debugger", prompt: "Quick: <loc/inbox/NNN-quick-….md>
Seen: <what this conversation already ran or read about it, with the output; or none>
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-debug/references/debug.md")
```

A lost report (core rule 6a): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/lost_report.py report --store loc/inbox/<NNN>-quick-<slug>.md --task debugger --role debugger --agent <its id> [--report <file>]`, then its `next_action`; never a second debugger. `failed_round`: `Status: stopped: technical — <summary>` to the user, no inbox file; the quick stays.

## 2. Questions

`Status: waiting: <the question files>`: everything that did not depend on them is done. Ask them all in the user's language, each with its example answer, with `AskUserQuestion`; `abandon quick` is always one of the answers and ends the whole run.

- **An answer**: write it under `## Resolution` of its file in the user's words (`abandon quick` first, when chosen), run `quick_debug.py resume --quick <NNN>` and resume the same agent with `SendMessage`: `Answer: <the user's words>`. Only a `SendMessage` that fails (the agent is gone) starts one fresh debugger with the same prompt as §1: the answers are in the quick.
- **No answer** (ESC, another topic): the question files and the quick stay in `loc/inbox/`. The answer, whenever it comes, resumes the run at once.
- **`state` is `complete` after `abandon quick`**: start no agent; report what the command says was done and what went to the user's file.
- **The answer asks for something separate**: `quick_debug.py start --slug "<few words>" --title "<title>" --question <NNN>` makes a quick of its own, for after this one.

## 3. Report

`Status: done`: briefly, in the user's language, per matter: the reproduction, the cause with `file:line`, the fix, the test that now passes and the other tests run with their result; or what was ruled out and the file it went to. Then the commit, or that there is none and why. Never push.
