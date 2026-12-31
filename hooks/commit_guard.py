#!/usr/bin/env python3
"""PreToolUse hook: no mention of AI in commits.

Denies a `git commit`, run from `Bash` or `PowerShell`, whose message mentions AI: a `Co-authored-by`, a
model or its maker, "AI", "generated with/by", a session link (`scripts/commit_plan.py` `ai_mention`, the same
rule as the plugin's own commits). The message is what `-m`, `--message`, `--author`, `--trailer` and the file
of `-F`/`--file` hold; a message the hook cannot read there (a variable, a here-document or here-string,
standard input, a missing file) is looked for in the rest of the command. The names `CLAUDE.md` and
`.claude/` are files, not a mention. The rest of the command, and a file that only holds such text, pass.

Reads the hook input JSON from stdin. Prints a deny decision as JSON, or
nothing when the call is allowed. Always exits 0.
"""

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from commit_plan import ai_mention  # noqa: E402
from plugin_commands import drive_path  # noqa: E402
from write_guard import tokens  # noqa: E402

COMMIT = re.compile(r"\bgit\b[^;&|\n]*?\bcommit\b")
TEXT_OPTIONS = ("--message", "--author", "--trailer")
SHELLS = ("bash", "sh", "zsh", "pwsh", "powershell", "cmd")
UNREAD = re.compile(r"\$|@['\"]|<<|`")
REASON = (
    "masterskills: a commit never mentions AI; remove this from the message and commit again: {found}"
)


def commit_arguments(words: list) -> list:
    """The words after `git … commit`, or None when this command is no commit."""
    names = [os.path.basename(word).lower().removesuffix(".exe") for word in words]
    if "git" not in names:
        return None
    i = names.index("git") + 1
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
    return words[i + 1:] if words[i:i + 1] == ["commit"] else None


def message(args: list, cwd: Path) -> tuple:
    """(the text of the commit's options, whether all of it could be read)."""
    text, whole, i = [], True, 0
    while i < len(args):
        name, equals, value = args[i].partition("=")
        if short := re.match(r"-[a-zA-Z]*?([mF])", args[i]):  # `-m`, `-am`, or its value joined: `-m"fix: x"`
            name = "--file" if short.group(1) == "F" else "--message"
            equals = value = args[i][short.end():]
        is_file = name == "--file"
        if not is_file and name not in TEXT_OPTIONS:
            i += 1
            continue
        if not equals:
            i += 1
            value = args[i] if i < len(args) else ""
        if is_file:
            path = Path(os.path.expanduser(drive_path(value)))
            try:
                text.append((path if path.is_absolute() else cwd / path).read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeDecodeError):
                whole = False
        else:
            text.append(value)
        i += 1
    return "\n".join(text), whole


def commit_text(command: str, cwd: Path, powershell: bool) -> str:
    """What the commits of this command say, or "" when it makes none."""
    found, words = [], []
    for kind, text in [*tokens(command, "`" if powershell else "\\"), ("op", "")]:
        if kind == "word":
            words.append(text)
            continue
        if kind != "op":
            continue
        args = commit_arguments(words)
        if args is not None:
            said, whole = message(args, cwd)
            found.append(said)
            if not whole or UNREAD.search(command):
                found.append(command[COMMIT.search(command).end():])
        elif words and os.path.basename(words[0]).lower().removesuffix(".exe") in SHELLS:
            found += [commit_text(word, cwd, powershell) for word in words[1:] if COMMIT.search(word)]
        words = []
    return "\n".join(found)


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    command = str((data.get("tool_input") or {}).get("command") or "")
    if data.get("tool_name") not in ("Bash", "PowerShell") or not COMMIT.search(command):
        return 0

    cwd = Path(data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    found = ai_mention(commit_text(command, cwd, data["tool_name"] == "PowerShell"))
    if found:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": REASON.format(found=found),
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
