# A quick run that cannot go on

For `loc-director` §1: `director_work.py` cannot tell whether the quick's session still runs (`escalate`), or the resumed run crashed. Do not guess and start nothing else.

1. Make the question, unless an open one already has this quick as its `**Source:**` (ask that one): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type question --slug "quick-<NNN>" --title "<what stopped it>" --source "quick <NNN>" --by loc-debug`. It holds the quick's path, the raw error unchanged, and the next action you recommend, taken from the quick's `**Next action:**`.
2. Tie the quick to it: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/quick_debug.py block --quick <NNN> --question <MMM>`. For `escalate` run this only after the user said that no other session works on it: it takes the quick over.
3. Ask it at once with `AskUserQuestion`, the recommended answer first. All other work waits.
4. Write the answer under `## Resolution`, then run `loc-debug <NNN>`: it takes the answer and goes on. `abandon quick` ends the run and leaves what is unfinished in one file for the user.

No answer: the question and the quick stay in `loc/inbox/`, and the quick is first in the next course.
