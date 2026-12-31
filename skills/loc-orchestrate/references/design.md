# Design: milestones that change what the user sees

With a user interface: the `designer` agent builds, `ui_check.py` measures, the `design-critic` agent judges, and the user looks at it from the plan's U file.

## `## Frontend` in `CLAUDE.md`

```
## Frontend
UI check: sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/ui_check.py
Screenshots: on
References: on
Tokens: src/styles/tokens.css
Widths: 375, 768, 1440
Pages: index.html
Scene views: none
Design plugin: none
```

- **Screenshots**: `on`, or `declined <date>` when the user refused the browser.
- **References**: `on` (look at good pages on the same subject) or `off`.
- **Tokens**: the one file holding every colour, size and space; the first UI milestone creates it.
- **Pages**: what to open, a file or a local address (`http://localhost:5173/`) with its start command.
- **Scene views**: the project's own screenshot command for states an address cannot reach (a 3D scene, a state set through controls) and its output directory, or `none`.
- **Design plugin**: an external design plugin and its review command, or `none`. It is an addition; the plugin's own agents always run.

## Filled by `loc-init`

`loc-init` fills an empty `## Frontend` as soon as it sees a user interface, with the Edit tool (never a script: Windows paths break its string escapes):

- `UI check`, `References: on`, `Widths: 375, 768, 1440` and `Design plugin: none` as above;
- `Screenshots`: after `ui_check.py --detect` and the question under Tools;
- `Pages`: the entry page (`index.html`), or the dev server address with its start command from `Commands`;
- `Tokens: none yet`: the first UI milestone creates the file and writes its path here.

## Tools

`ui_check.py --detect` says whether Playwright is installed. When it is not and `Screenshots` is not `declined`, ask once (a `question` file): `Install the browser` (recommended: the critic sees the page, the `U` file gets screenshots; the command is in `install`) or `No screenshots`; the run goes on without screenshots meanwhile. Record a refusal as `Screenshots: declined <date>` and never ask again. Without screenshots the critic judges from code.

## References

With `References: on`, before the first UI milestone of a plan and when `loc-planning` offers visual directions to pick from, the `researcher` agent, `Mode: references`, finds 3–5 good pages. Give it the subject in general words ("bike repair shop booking page"), never the project's name, files or the user's text. It uses Scrapling, and `WebSearch` or `WebFetch` only when Scrapling is missing or could not get the page. Screenshot each one it fetched:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/ui_check.py --url <address> --widths 1440,375 --out loc/tmp/design/references --name ref-<k>
```

Then a note per reference, `loc/tmp/design/references/ref-<k>.md`: its address, its `Path:` and `Fallback:` lines as reported, the principles worth taking (the grid, the type pairing, the density) and what not to take. A page not fetched, or whose screenshot failed, is no reference: ask the same agent for another. Still fewer than 3: say so in the report, with the errors. References give principles, never assets: no images, code, logos or text are copied. They stay for the next plans.

## A UI milestone

**Build**: the `designer` agent, with the milestone, the visual direction (the user's pick or a PRD decision), the tokens file, the reference notes and screenshots and the files it may change. No check here: the milestone ends when it is built.

## End of the plan

In the review at the plan's end (`references/qa.md`), when the plan changed what the user sees:

1. **Checks** of every changed page, each exiting 0 (with `Screenshots: declined`, only the second); a page from a dev server adds `--serve "<its start command>"`:

   ```sh
   sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/ui_check.py --url <page> --widths <Widths> --check
   sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/ui_check.py --tokens <Tokens> --files <changed UI files>
   ```

   A defect (horizontal scroll, cut-off text, contrast below WCAG AA, no visible focus, a raw colour or size outside the tokens) is a Blocking finding.
2. **Screenshots**: `ui_check.py --url <page> --widths <Widths> --out loc/tmp/design/shots/<NNN> --name M<n>`, and the `Scene views` command for such a state the plan changed. None with `Screenshots: declined`.
3. **Full review**: the `design-critic` agent in `full` mode, with the screenshots, the direction, the tokens, the references and the changed files. Its findings to fix join the findings file; `loc-qa` gives them to the `designer`, then the checks and screenshots run again and the critic looks once more (its `references/findings.md`).
4. **To look at**, after the review: what the screenshots and the critic did not settle, one point per changed screen, through the check at the end and `leftover.py --part look` (`references/qa.md`), naming the page, what the direction promised and the screenshots in `loc/tmp/design/shots/<NNN>/` beside a reference. The user looks when they like; a point they want changed becomes a `deferred` file.

## A design plugin

When `Design plugin` names one, its review command runs too, read-only, beside the full review; its findings join the critic's with the tag `[design]`.
