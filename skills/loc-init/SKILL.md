---
name: loc-init
description: Use when the user wants to set up masterskills in a project (optionally filling CLAUDE.md and the PRD's goal from a brainstorm, e.g. "loc-init 001"), or to bring an existing project up to date with the current plugin version (missing loc/ files, CLAUDE.md sections, the loc/ ignore entry or .claude/settings.json keys). Safe to rerun.
argument-hint: "[project directory] [brainstorm number or file | project description]"
---

# loc-init

Sets up the project structure. A script does the work; you run it and report.

## Migrate first

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/migrate.py --project "<dir>"
```

It brings an existing `loc/` to the current format and prints JSON. `from` equal to `to` (or null): nothing changed, go on. Otherwise it renamed the files and translated every heading, field and marker; the prose of each file in `translate` is still to be put into English. Report the migration (`from` → `to`, renamed and translated files) first.

`harvest` true (finished plans, no recorded decisions): call the `architect` agent in Harvest mode with `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/harvest.md`, `loc/PRD.md` and `CLAUDE.md`, and turn its report into one `question` file (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type question --slug "decisions" --title "Decision: record the project's decisions" --source "loc-init" --by "architect (Harvest)"`) with the candidates and reversed choices, ending with `After the answer: write the approved lines to loc/PRD.md ## Decisions.` Nothing enters the PRD before the user approves.

`failed` lists the format items still unmet (`references/format.md`): `loc/` stays at the old format until they are; the frame items and the review (P8-01) are drafted by the `framer` agent, which also translates the `translate` files, and checked by the `judge`: do now what `references/frame.md` says from §2, without asking (with `patterns`, below). Never read the code or old files for this yourself. Only files to translate: the same way. Called with `for <skill>`: hand `failed` and `translate` back to `frame.md` §2.

`deferred` lists old plans that fail the plan check on their own text: now `deferred` items for `loc-planning`. `regroup` true: the `pm` agent orders the whole queue; run the `plan_queue.py --set` command it returns. Report each deferred plan with its reason, and the new order.

## Run

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/init_project.py --project "<dir>" --session "${CLAUDE_SESSION_ID}"
```

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

`$ARGUMENTS` may hold a project directory and a brainstorm, in any order:

- a directory → `<dir>`; none → `${CLAUDE_PROJECT_DIR}`;
- a number `NNN` → `loc/inbox/NNN-brainstorm-*.md` (or in `loc/inbox/done/`);
- a path to a `.md` file → that file;
- `for <skill>`: another skill asked for the setup; after the report, go back to that skill, with no project brainstorm;
- any other text → a **description** of the project or its work, also when it reads as a task: do no part of it and open no file for it; the setup comes first. In a new project, step 1 below; else, after the report, `references/frame.md`, "From a description".

`stage: brainstorm` (no `loc/PRD.md`): "A new project". Otherwise run each script once (a brainstorm adds the read-only `--check`). Never create, rename or move a file yourself: the scripts decide and overwrite nothing. Exceptions: the decisions `question` after a migration, and filling sections from a brainstorm or a description.

## A new project

The script made or found the project's brainstorm (`brainstorm`), nothing else. Until setup, a hook refuses every plugin skill but `loc-init` and `loc-brainstorm`.

1. Write into it all you were given (the description whole, a task in it under `## Notes`; this conversation; a named brainstorm) and what the code shows (`README`, manifest, entry points, tests). Fill each `## Project` line you have a source for; never invent one.
2. Run the script again. `missing` not empty: refuse, naming each, and go on as `loc-brainstorm` ("A new project": how to ask); so on every call. `waiting` says where an earlier run stopped (`loc/state/init.json`): go on from its `next_action`, draft and ask nothing twice.
3. None missing: draft the PRD's `Goal`, `Core idea` and `Scenarios` (`references/brainstorm.md`) and the test command, `Invariants`, `Limits` and `User language` yourself into `loc/tmp/frame-drafts.md` (`references/draft.md`, "The missing parts"; no `framer` agent). The `architect`, then the `judge` (`Mode: entries`), get that file and the brainstorm by path; correct and check again by the golden rule (core rule 6). What has no source, or stays refused, is asked as `references/frame.md` §4 steps 1–3 say, never in a second brainstorm.
4. Everything checked and answered: the same command with `--wait --drafts loc/tmp/frame-drafts.md`. Show the drafts whole, then one blocking `AskUserQuestion`, "Is this everything? Should I set up the project?": `Set up` (recommended) or `Not yet`, which ends here; the drafts stay for the next run.
5. `Set up` accepts exactly those drafts: the same command with `--setup`, then "From a brainstorm" with that brainstorm (it writes them and ends with `--settled`), then the report.

## From a brainstorm

A brainstorm was given and `ok: true`: after `--setup`, `references/brainstorm.md`; in an existing project, `references/frame.md` from §2, `Missing`: the script's `empty`. One that does not exist: say so, stop.

## Report

The script prints JSON.

- **`ok: true`.** In one short list, tell the user:
  - what was **created** (`created`); a new `claude.bat` resumes this session, `open-code.bat` updates the plugin and starts OpenCode;
  - what was **added** to existing files (`updated`);
  - that the rest **already existed**;
  - `skipped` files and why;
  - each `moved` skill or command: not the plugin's, now in `loc/tmp/`;
  - `format`: each item not `ok`, with its `problem` and `by` (`references/format.md`), or "format 8: every item met".
  `.claude/settings.json` turns off auto memory and AI attribution in commits. Both lists empty: nothing changed. With a user interface (HTML, UI framework, canvas), fill an empty `## Frontend` before this report: in a new project yourself, in the drafts (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`, "Filled by loc-init"); else as one more `Missing` of `references/frame.md` §2. An existing project whose `loc/PATTERNS.md` has entries, called without `for <skill>`: `patterns` joins that `Missing`, even alone, once per run. Then point out the next step:
  - fill the empty `CLAUDE.md` sections (`Commands` first: skills run those commands and never guess them);
  - fill the empty parts of `loc/PRD.md` (`Goal`, `Core idea`, `Scenarios`, `Directions`); the judge weighs findings against the first three.
- **`ok: false`.** Show `message`, in the user's language. With `no-git`, `AskUserQuestion`: `Run git init in <dir>` (recommended) or `No`; run `git init "<dir>"`, then the script again. No, or another error: stop.

