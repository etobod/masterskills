# Checking loc/PATTERNS.md

Every plan reads `loc/PATTERNS.md`, so one wrong entry spoils many plans. Read the **whole** file and check every entry, not only the suspicious ones, against the code, the configuration and `CLAUDE.md` as they are now.

An entry **goes away** when:

- it is about a file, script or dependency the project once had and no longer has (the path is gone, `git log` or `loc/moves.md` shows it), and nothing took its place;
- the code, its tests or a configuration file show it is false;
- it repeats a line of `CLAUDE.md` or `loc/PRD.md`;
- it gives nothing to do or avoid next time;
- another entry says the same: the fuller one stays, with what only the other had.

An entry **changes** when:

- its lesson holds but a path, name or command in it is old: put in the current one;
- it contradicts another entry: the one the code confirms stays, the other goes;
- it has no **When to use**, and its text shows when: add it;
- it is under the wrong heading (`✅`, `❌`, `⚠️`).

Everything else **stays**. A `❌` entry about something the project does not use stays: its absence shows the entry works. A tool, option or command missing from the code proves nothing. An entry about the machine, the network, an outside service or a tool's behaviour often leaves no trace in the code: when nothing shows it is wrong, it stays, and the report counts it as `not checkable`. Old is no reason, and neither is doubt. Never run a command that changes something to try an entry out.

Each entry that goes or changes is one numbered draft: the old text in full, the new text (or `goes away`), and `Basis:` with the `file:line`, the path that is gone, the other entry, or the entry's own words that show it.

## Writing it, once the judge allows it

1. Copy the old text of each entry that goes or changes to the end of `loc/state/patterns-review.md`, under `## <date>`, before you change anything (`loc/` is not in git; this is the only copy).
2. Change `loc/PATTERNS.md`: only the allowed drafts, nothing else.

Report: how many entries were checked, removed, corrected and not checkable, and one line per removed or corrected entry with its reason.
