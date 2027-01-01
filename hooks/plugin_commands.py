#!/usr/bin/env python3
"""PreToolUse hook: the skills' own commands run without a permission prompt.

Allows exactly these `Bash` commands, each run on its own:

- `sh "<plugin root>/scripts/py.sh" scripts/<name>.py ...`, where
  `scripts/<name>.py` is one of the plugin's scripts;
- `date +<format>`;
- `mv` or `git mv` of one file from `loc/inbox/` to `loc/inbox/done/`;
- `rm loc/state/plan-<key>.md`, the planner's note, deleted when the plan is written,
  and `rm loc/state/ci-check.json`, the CI check once it has a final result;
- `gh run list --branch <branch> [--commit <sha>] --limit 20 --json databaseId,workflowName,status,conclusion,url`
  and `gh run view <databaseId> --log-failed`, the CI check that `after_push.py` asks for.

The OpenCode plugin names its Python in MASTERSKILLS_PYTHON and calls this hook itself, for the
shell it really has (`Bash` or `PowerShell`; hooks.json never sends `PowerShell`). Then also:

- `<that python> -B "<plugin root>/scripts/<name>.py" ...`, one of the plugin's scripts;
- `<that python> -c "import time; print(time.strftime('<format>'))"`, its form of `date`.

Also allows `Read` of a file inside the plugin's own directory (the skills'
references and templates), and `Glob` or `Grep` whose `path` is inside it,
wherever the plugin is installed: without it every reference a skill opens
outside the project asks for permission.

Anything with a shell operator, substitution or redirection outside quotes
(`;`, `&`, `|`, `<`, `>`, `$`, backtick, parentheses, newline, glob), or with `$` or
a backtick inside double quotes, is left to the normal permission rules. A skill's `allowed-tools` is not used for this: when the model starts a
skill with the Skill tool, those rules can reach the permission check after the
skill's first command.

Reads the hook input JSON from stdin. Prints an allow decision as JSON, or
nothing. Always exits 0.
"""

import json
import os
import re
import shlex
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
# The skills show the model the root as Claude Code gave it, which may differ
# from the resolved path (a symlink, another spelling of the drive).
ROOTS = [PLUGIN_ROOT] + ([Path(os.environ["CLAUDE_PLUGIN_ROOT"])] if os.environ.get("CLAUDE_PLUGIN_ROOT") else [])
OPERATORS = set(";&|<>()$`\n\r*?[{")  # outside quotes; the last four expand to file names
INBOX_FILE = re.compile(r"loc/inbox/[^/\\]+")
DONE_FILE = re.compile(r"loc/inbox/done/[^/\\]*")
PLAN_NOTE = re.compile(r"loc/state/plan-[\w.-]+\.md")
BRANCH = re.compile(r"[A-Za-z0-9._/][A-Za-z0-9._/-]*")
TIME = re.compile(r"import time; print\(time\.strftime\('[%A-Za-z: -]+'\)\)")
CURLY = re.compile("[\u2018-\u201e]")  # PowerShell reads curly quotes as quotes
REASON = "masterskills: the plugin's own command"


def script_command(script: str) -> str:
    """How the model runs one of the plugin's scripts, in the form `allowed` lets through:
    the root as Claude Code gave it. The OpenCode plugin names its Python in
    MASTERSKILLS_PYTHON: its shell may be PowerShell, which has no `sh`."""
    root = (os.environ.get("CLAUDE_PLUGIN_ROOT") or str(PLUGIN_ROOT)).replace("\\", "/")
    python = os.environ.get("MASTERSKILLS_PYTHON")
    return f'{python} -B "{root}/{script}"' if python else f'sh "{root}/scripts/py.sh" {script}'


def drive_path(path: str) -> str:
    """A Git Bash drive path on Windows (`/c/Users`, `/c`) as Python reads it (`c:/Users`)."""
    drive = re.match(r"^/([a-zA-Z])(/|$)", path) if os.name == "nt" else None
    return f"{drive.group(1)}:/{path[3:]}" if drive else path


def split(command: str, powershell: bool) -> list:
    """The command's words. In PowerShell a backslash is an ordinary character."""
    if not powershell:
        return shlex.split(command)
    lexer = shlex.shlex(command, posix=True, punctuation_chars=False)
    lexer.whitespace_split, lexer.commenters, lexer.escape = True, "", ""
    return list(lexer)


def plain(command: str, powershell: bool = False) -> bool:
    """True when the command is one simple command: no operator, substitution
    or redirection outside quotes, and no `$` or backtick inside double quotes.
    """
    if powershell and CURLY.search(command):
        return False
    quote, i = None, 0
    while i < len(command):
        c = command[i]
        if quote == "'":
            quote = None if c == "'" else quote
        elif c == "\\" and not powershell:
            i += 1  # the next character is literal
        elif quote == '"':
            if c in "$`":
                return False
            quote = None if c == '"' else quote
        elif c in "'\"":
            quote = c
        elif c in OPERATORS:
            return False
        i += 1
    return quote is None


def same_path(given: str, expected: Path) -> bool:
    given = drive_path(given.replace("\\", "/"))
    return os.path.normcase(os.path.normpath(given)) == os.path.normcase(os.path.normpath(expected))


def plugin_file(given: str, kind: str = "file") -> bool:
    """True for an existing file (or directory) inside the plugin, after symlinks and `..` are resolved."""
    given = drive_path(given.replace("\\", "/"))
    try:
        path = Path(given).resolve()
        exists = path.is_file() if kind == "file" else path.exists()
        return exists and any(path.is_relative_to(root.resolve()) for root in ROOTS)
    except (OSError, ValueError):
        return False


def allowed(words: list) -> bool:
    if len(words) >= 3 and words[0] == "sh" and any(same_path(words[1], root / "scripts" / "py.sh")
                                                    for root in ROOTS):
        script = words[2]
        return (re.fullmatch(r"scripts/[A-Za-z0-9_]+\.py", script) is not None
                and (PLUGIN_ROOT / script).is_file())
    python = os.environ.get("MASTERSKILLS_PYTHON")
    if python and words[0] == python and len(words) >= 3:
        if words[1] == "-c":
            return len(words) == 3 and TIME.fullmatch(words[2]) is not None
        name = words[2].replace("\\", "/").rpartition("/")[2]
        return (words[1] == "-B" and re.fullmatch(r"[A-Za-z0-9_]+\.py", name) is not None
                and any(same_path(words[2], root / "scripts" / name) for root in ROOTS)
                and (PLUGIN_ROOT / "scripts" / name).is_file())
    if words[:3] == ["gh", "run", "list"]:
        rest = words[5:]
        if rest[:1] == ["--commit"] and len(rest) > 1 and re.fullmatch(r"[0-9a-f]{40}", rest[1]):
            rest = rest[2:]
        return (len(words) >= 9 and words[3] == "--branch" and BRANCH.fullmatch(words[4]) is not None
                and rest == ["--limit", "20", "--json", "databaseId,workflowName,status,conclusion,url"])
    if words[:3] == ["gh", "run", "view"]:
        return len(words) == 5 and re.fullmatch(r"\d+", words[3], re.A) is not None and words[4] == "--log-failed"
    if words[0] == "date":
        return len(words) > 1 and all(word.startswith("+") for word in words[1:])
    if words[0] == "rm":
        return len(words) == 2 and ".." not in words[1] and (PLAN_NOTE.fullmatch(words[1]) is not None
                                                             or words[1] == "loc/state/ci-check.json")
    move = words[2:] if words[:2] == ["git", "mv"] else words[1:] if words[0] == "mv" else None
    if move is None or len(move) != 2 or any(".." in path for path in move):
        return False
    return INBOX_FILE.fullmatch(move[0]) is not None and DONE_FILE.fullmatch(move[1]) is not None


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    tool_input = data.get("tool_input") or {}
    if data.get("tool_name") == "Read":
        ok = isinstance(tool_input.get("file_path"), str) and plugin_file(tool_input["file_path"])
    elif data.get("tool_name") in ("Glob", "Grep"):
        # The file-name pattern must stay under `path`: relative and without `..`.
        names = str(tool_input.get("pattern" if data["tool_name"] == "Glob" else "glob") or "")
        ok = (isinstance(tool_input.get("path"), str) and plugin_file(tool_input["path"], "any")
              and ".." not in names and not re.match(r"[/\\~]|[A-Za-z]:", names))
    else:
        command = str(tool_input.get("command", "")).strip()
        powershell = data.get("tool_name") == "PowerShell" and bool(os.environ.get("MASTERSKILLS_PYTHON"))
        if not (powershell or data.get("tool_name") == "Bash") or not command or not plain(command, powershell):
            return 0
        try:
            words = split(command, powershell)
        except ValueError:
            return 0
        ok = bool(words) and allowed(words)
    if ok:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": REASON,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
