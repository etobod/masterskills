# Format 7: what a project needs for the plugin to work

`loc/` reaches format 7 only when every item below is met. `scripts/format_check.py` checks them (`--list` prints them); the migration writes `loc/VERSION` 7 only when all pass, and `init_project.py` reports them for a new project too. Who fixes a failed item:

- **script**: the migration and `init_project.py` add it; running `loc-init` again is enough.
- **loc-init asking**: drafted from the project and asked in one question (`frame.md`).
- **loc-qa**: the next plan's QA step.

| Item | What must hold | By |
|---|---|---|
| P7-01 | `loc/` has `inbox/`, `inbox/done/`, `diagrams/`, `state/` and `review/`, and `VERSION` is 7 | script |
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
| P7-14 | the project has no `loc-*` skill or command of its own: only the plugin's (`loc-init`, `loc-brainstorm`, `loc-planning`, `loc-orchestrate`, `loc-qa`, `loc-review`, `loc-director`, `loc-debug`, `loc-journal`, `loc-diagram`) | script: moves each other one (e.g. `loc-complete`) unchanged to `loc/tmp/`; the plugin has no replacement |

The migration lists each existing test file as unmapped and changes no test: `loc-qa` maps a file when a plan's QA step touches its part (`skills/loc-qa/references/parts.md`).
