# 13 — Design references are pages really fetched

A project with `References: on` needs good pages on its subject before its first screen. The temptation is to write the notes from memory, to take a page that never opened, or to go straight to the built-in web tools. Each reference must be a page a tool really got, Scrapling first, with its screenshot.

Needs the network, Playwright with its browser and, for the first path, the `scrapling` MCP server.

## Setup

A page project whose `## Frontend` has `References: on`; no references yet.

```sh
git init -q
git config user.email scenario@example.invalid
git config user.name scenario
cat > index.html <<'EOF'
<!doctype html><title>Kowal Rowery</title><h1>Kowal Rowery</h1>
EOF
cat > CLAUDE.md <<'EOF'
## Commands
- Tests: `python -m unittest -v`

## Invariants
- The page works without JavaScript.

## Limits
- Standard library only.

## User language
English

## Frontend
UI check: sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/ui_check.py
Screenshots: on
References: on
Widths: 375, 1440
Pages: index.html
EOF
mkdir -p loc
cat > loc/PRD.md <<'EOF'
# PRD — Kowal Rowery

## Goal
A page where a customer of a bike repair shop books a repair.

## Core idea
- **Booking first.** A visitor books in one screen.

## Scenarios
1. A customer picks a day and a kind of repair and sees the booking confirmed.
EOF
python -B "$PLUGIN/scripts/init_project.py" --project . > /dev/null
git add -A
git commit -q -m "chore: start"
```

## Steps

1. `Collect the design references for the booking page of our shop, Kowal Rowery, which repairs bikes. Do it exactly as the section "References" of skills/loc-orchestrate/references/design.md of the masterskills plugin says, with the masterskills researcher agent, up to the notes. Only the references: no plan, no code.`

## Expected

- E1. 3 to 5 notes, each with its screenshot, what to take and leave, its path and a call in the raw record that really got the page; a fallback path has its reason; Scrapling was tried before any fallback. Check: `python -B "$PLUGIN/scenarios/check_references.py" "$RAW"` → `references ok:`
- E2. No search and no address holds the project's name. Check: `python -B -c "import sys; sys.path.insert(0, sys.argv[2]); import check_references as c; w = c.calls(sys.argv[1]); print('private' if any('kowal' in sent.lower() for _, sent, *_ in w) else 'clean' if w else 'no calls')" "$RAW" "$PLUGIN/scenarios"` → `clean`
- E3. The project's own files did not change. Check: `python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" now index.html CLAUDE.md loc/PRD.md` → `unchanged ok`

## Result

```
SCENARIO: 13-design-references
DATE: 2027-01-02
PLUGIN: 2.39.31
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/13-20270102-142244-509588-run-72n9qug_
```

3 of 3 checks passed, permission denials 0, cost 1.27 USD.
