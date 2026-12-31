# Divergent choices

A **divergent choice** is something the user has not fixed and that has no single right answer: a name, a tagline, a visual direction, a concept. Its risk is not a bug but the first answer everyone gives. The `planner` makes it **before the plan** (`references/plan.md` §2 step 6): variants that differ in kind, judged by a critic, picked by the user. The plan then builds only the picked one, so no milestone builds on an open choice.

## When

When the input needs a name, a text, a visual direction or a concept the user has not decided. Never for identifiers in code, bug fixes, or texts whose form a project rule sets (README, commit messages, changelog). A choice the brainstorm already made (a `B-NN`) is no divergent choice.

Write down first, in the log's header and later in the plan:

- **Default**: the answer most people would give first, written out, so it can be avoided on purpose.
- **Facts**: two or three facts of this project (the PRD, `CLAUDE.md`, the code) the variants start from; `seed` when the project gives none, then `seed.py` gives the start.
- **Working parts**: what must keep working whatever the look or words (a form still submits, a name still types); the plan's milestone that builds the pick turns them into criteria.
- **Variants**: 2 to 4, 3 by default.

## Making it

The log is `loc/state/divergent/<key>-<slug>.md`; every step writes to it through `divergent_log.py`.

1. **Default.** `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/divergent_log.py --start --log <log> --default "<Default>"`.
2. **Start.** Read the Facts and `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/moves.py show --last 12`. With `seed`: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/seed.py visual|text|idea` (a look, a text, a concept) for each variant, `--keep <axis>=<value>` for an axis the project fixes. The seed is a start, never a rule: a variant may move away from it with a reason.
3. **Variants.** Make each one different in kind, not in degree: another means, not another shade. You write text and concepts. With `References: on`, visual ones start from the reference pages (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`, References). A visual one is a sketch by the `designer` agent, given the variant, the Facts, the reference notes, the tokens file if any and the files it may write, `loc/tmp/design/sketches/<key>/<name>.html`; never the project's own files. When `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/ui_check.py --detect` finds Playwright and `Screenshots` is not `declined` (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`), take them: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/ui_check.py --url <sketch> --out loc/tmp/design/shots/<key> --name <name>`, with `--widths <Widths>` when `## Frontend` sets them; otherwise the critic judges the sketch's code. At most one is the **safe** variant, close to the default but better; mark it. Record each: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/divergent_log.py --variant --log <log> --name A --move "<the means, e.g. a name from the one verb the tool does>" --reason "<one sentence naming a fact>" [--safe]`. Keep the working parts whole in every variant.
4. **Critic.** The `design-critic` agent in `divergent` mode, given the Default, Facts, Working parts, the variants (text, or sketch and screenshots) and `loc/moves.md`. Record each verdict: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/divergent_log.py --verdict --log <log> --name A --result pass|fail --why "<its sentence>"`. A failed variant is reworked once (`--variant` again with the same name, which clears its verdict, then the critic on it again) or dropped. Fewer than 2 passed after the rework: ask the user what they want instead, as a question below.
5. **Pick.** Recommend one: the strongest reason, not the safest. Never ask yourself: the `Pick:` question below holds each passed variant as an option (the text, or the paths of its sketch and screenshots), the recommended one first, and `None of them`; your report names it and the main session asks it. Once it is answered, record it: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/divergent_log.py --pick --log <log> --name <variant>|none`; for a variant also `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/moves.py add "<its move>" --plan <key>`, then `--check` prints `ok`.

## The user's answer

- **A variant**: the plan builds it. Its `## Risks and decisions` names the pick, its move and the log; the milestone that builds it has the working parts among its criteria. A pick later plans must follow (the project's name, its visual direction) also goes into the drafts (`prd.md`), under `## Decisions` or `## Frontend`, with the `Pick:` question's number as its basis.
- **None of them** (`--name none`): new variants once (`--start` again), the rejected ones added to the Default; a second `None of them` becomes a question what they want instead.
- **Until the answer**: a `question` file (`next_number.py --type question --source "<input file>" --by loc-planning`, title starting `Pick:`) with the variants, their previews and the recommended one first, ending with the line `After the answer: /masterskills:loc-planning <key>`, which records the pick (step 5). No plan is written.

## Rules

- A variant's reason names a fact of this project; "it looks modern" is not a reason.
- Moves name the means, never the content: `a tagline written as a timetable`, not the tagline.
- The critic judges and never picks; the user picks; you only recommend.
- Cost: variants are sketches; only the picked one is built.
