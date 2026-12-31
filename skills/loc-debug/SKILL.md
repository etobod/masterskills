---
name: loc-debug
description: Use when the user reports a bug outside a plan and wants it found and fixed (e.g. "loc-debug", "this doesn't work", "fix this bug", "why does it crash"). Reproduces it with a command, pins it with a failing test, tests hypotheses cheapest first and fixes the cause, not the symptom.
argument-hint: "[what goes wrong | error text | failing command]"
---

# loc-debug

Starts the `debugger` agent on one bug. The agent reproduces, tests and fixes it; this session only passes on what the user said, asks what is missing and reports. **Never fix on a guess**, and never do the agent's work here: its reading and its failed attempts would fill this conversation.

## 1. Start

```
Agent(subagent_type: "masterskills:debugger", prompt: "Bug: <the user's own words, with the error text, command, file or screenshot path they gave>
Seen: <what this conversation already ran or read about it, with the output; or none>
Note: loc/tmp/debug-<bug, few words>.md
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-debug/references/debug.md")
```

`$ARGUMENTS` and what the user wrote before it are the bug. Nothing says what goes wrong: ask that one question first. Several bugs: one agent each, one after another, since they change the same tree. Never add a cause of your own: a guess in the prompt is what the agent would confirm.

A lost report (core rule 6a): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/lost_report.py report --store loc/tmp/debug-<bug, few words>.md --task debugger --role debugger --agent <its id> [--report <file>]`, then its `next_action`; never a second debugger. `failed_round`: `Status: stopped: technical — <summary>` to the user, no inbox file.

## 2. A question

`Status: waiting: …`: the bug could not be reproduced, or a recorded decision rests on a fact that changed (its `question` file is named; the answer goes there first, core rule 8). Ask the user that one question, with its example answer, in their language, and stop. With the answer, resume the same agent with `SendMessage`: `Answer: <the user's words>`. Only a `SendMessage` that fails (the agent is gone) starts one fresh debugger with the same prompt as §1 and the line `Answer: <the user's words>`: it goes on from the note.

## 3. Report

`Status: done`: briefly, in the user's language: the reproduction, the cause with `file:line`, the fix, the test that now passes and the other tests run and their result; or what was ruled out; and the file written. A file for a larger fix: name `/masterskills:loc-planning <NNN>` as the next step. Commit only when the user asks.
