# Format 8: what a project needs for the plugin to work

`loc/` reaches format 8 only when every item below is met (format 7: the `P7` items). `scripts/format_check.py` checks them (`--list` prints them); the migration writes `loc/VERSION` only when all items of that format pass, and `init_project.py` reports them for a new project too. Who fixes a failed item:

- **script**: the migration and `init_project.py` add it; running `loc-init` again is enough.
- **loc-init asking**: drafted from the project and asked in one question (`frame.md`).
- **loc-init reviewing**: the review below.
- **loc-qa**: the next plan's QA step.

| Item | What must hold | By |
|---|---|---|
| P7-01 | `loc/` has `inbox/`, `inbox/done/`, `diagrams/`, `state/` and `review/`, and `VERSION` is 8 | script |
| P7-02 | `loc/PRD.md` `## Goal`, `## Core idea` and `## Scenarios` are filled | loc-init asking |
| P7-03 | `loc/PRD.md` has `## Decisions`, `## Priorities` and `## Directions` | script |
| P7-04 | `CLAUDE.md` has every section of the template, written in English | script (a section not in English: loc-init translates it) |
| P7-05 | `CLAUDE.md` `## Commands` has a test command | loc-init asking |
| P7-06 | `CLAUDE.md` `## Invariants`, `## Limits` and `## User language` are filled (`- none` counts) | loc-init asking |
| P7-07 | `CLAUDE.md` `## Tests` holds the rule: a project `qa-*` skill never checks what the plugin's part and e2e tests cover | script |
| P7-08 | `loc/TEST-PLAN.md` has sections (a) to (f); every test file in the project is in a row of the parts map or on its `Unmapped:` line | script |
| P7-09 | the parts map has each part once, with one test file, and no file under two parts | loc-qa |
| P7-10 | no open plan holds a milestone `**Criteria:**`, and no unfinished run has red, code-review or final-review gates (the flow before format 6) | script: the plan gets `needs rework`, the run is kept as `NNN.format6.json` |
| P7-11 | `claude.bat`, when there, runs `claude.exe`; `open-code.bat`, when there, has the masterskills block of the launcher `loc-init` writes, calling an `opencode-install.bat` that builds `origin/main` | script: only that block is upgraded from this machine's OpenCode build, the project's own lines stay; without one, run `opencode-install.bat`, then `loc-init` |
| P7-12 | `.gitignore` ignores `loc/`; `.claude/settings.json` has every value of the template | script |
| P7-13 | `loc/` has `PRD.md`, `PATTERNS.md`, `MEMORY.md` and `moves.md` | script |
| P7-14 | the project has no `loc-*` skill or command of its own: only the plugin's (`loc-init`, `loc-brainstorm`, `loc-planning`, `loc-orchestrate`, `loc-qa`, `loc-review`, `loc-director`, `loc-debug`, `loc-journal`, `loc-diagram`, `loc-eval`) | script: moves each other one (e.g. `loc-complete`) unchanged to `loc/tmp/`; the plugin has no replacement |
| P8-01 | `loc/PRD.md` and `CLAUDE.md` hold only what is current: no decision history, no state between plans, nothing the code no longer has | loc-init reviewing |

The migration lists each existing test file as unmapped and changes no test: `loc-qa` maps a file when a plan's QA step touches its part (`skills/loc-qa/references/parts.md`).

## The review (P8-01)

Once per project, when the migration to format 8 names P8-01:

1. Read `loc/PRD.md`, `CLAUDE.md` and the code they describe. List every line that:
   - tells a decision's history (`replaces D-03`, `extends`, `partly`, `→ replaced by`): the decision is rewritten in full under its own number; `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/prd_lint.py` finds most of them, and states between plans, in both files;
   - holds only between plans (`until plan 4`, `for now`, `not yet`): it goes, or says the target;
   - names a mechanism, file, step or name the code no longer has (check each with grep): it goes or is rewritten.
2. Ask the user once with `AskUserQuestion`, three short lists first, one line each: **Goes away**, **Changes**, **Stays** (with the reason); the full new wording below. A `Goal`, `Core idea` or `Scenarios` point changes only with this consent (core rule 9).
3. On yes: copy every old line into `loc/state/prd-review.md` (nothing in `loc/` is in git), and each line that stays though `prd_lint.py` lists it as `Kept: <the line> — <reason>`; write both files, run the project's tests (`Commands`: some pin PRD sentences) and fix what fails because of the new wording. Then add the line `PRD review: done <date>` to that file and run the migration again. Nothing to change: write the line all the same.
