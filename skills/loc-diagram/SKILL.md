---
name: loc-diagram
description: Use only when the user asks how something in the project works or flows ("how does saving an entry work", "jak dziala zapis wpisu", "show the flow of X", "skad sie bierze Y", "co sie dzieje po Z", "loc-diagram <topic>", "loc-diagram overview"). Starts the diagrammer agent, which draws a simple terminal diagram from the code in a clean context and keeps it in loc/diagrams/. Never started by another skill, a plan or a hook.
argument-hint: "<what to explain, e.g. saving an entry> | overview"
---

# loc-diagram

Shows the user a simple picture of how something works. Only on the user's own request: no skill, plan run or hook starts it, and you never offer it on your own.

The drawing happens in the `diagrammer` agent, with a clean context, so the picture shows the code as it is, not what this session meant or remembers.

## 1. Start the agent

`$ARGUMENTS` is the question; none: ask the user what to show, with an example ("how does saving an entry work").

```
Agent(subagent_type: "masterskills:diagrammer", prompt: "Question: <the user's words>
Project: <project directory>")
```

Its report ends with `End of report.` A lost report (core rule 6a): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/lost_report.py report --store loc/tmp/diagram-<few words>.md --task diagrammer --role diagrammer --agent <its id> [--report <file>]`, then its `next_action`; never a second diagrammer. `failed_round`: `Status: stopped: technical — <summary>` to the user, no inbox file.

When the user later asks to keep the diagram ("na stale", "keep it") or for more detail on one box, start the agent again with those words and the diagram's file path as the question: it works on the same file, and keeps it with `scripts/diagram_keep.py`, which moves it and names its topic in `CLAUDE.md`.

## 2. Answer

Show the agent's diagram block exactly as it is, then its numbered points in the user's language, short, then the file path (and the `.html` path for the browser, if any). Add nothing about the code: no function names or `file:line`; they are in the file, for the next model.
