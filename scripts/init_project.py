#!/usr/bin/env python3
"""Set up the masterskills structure in a project, adding only what is missing.

Creates `loc/inbox/`, `loc/inbox/done/`, `loc/state/`, `loc/review/`, `loc/PRD.md`,
`loc/PATTERNS.md`, `loc/MEMORY.md`, `loc/moves.md`, `loc/TEST-PLAN.md` (its parts map
listing the project's test files as unmapped), the standard `CLAUDE.md` sections
(`## Tests` with the rule against testing what a `qa-*` skill checks), a `loc/` entry in
`.gitignore` and `.claude/settings.json` (no auto memory, no AI
attribution). A `loc-*` skill or command of the project's own (not one of the plugin's) moves,
unchanged, to `loc/tmp/`. Existing files are never overwritten: a missing `CLAUDE.md` section,
`.gitignore` entry or settings value is added, everything else is left alone,
so running it again is safe. A project without git is refused and nothing is
created.

On Windows it also leaves a launcher for the tool that runs it, unless one
exists: `claude.bat` resumes the Claude Code session given by `--session`
(plus `open-code.bat` when the OpenCode build is installed on this machine);
`open-code.bat` (plugin built for OpenCode, which records its source
repository in `SOURCE`) updates the plugin from that repository and starts
OpenCode. A launcher it creates names this machine's paths or session, so
it also goes into `.gitignore`.

An existing `open-code.bat` is upgraded, never renewed, when this machine's OpenCode
build is known: only its masterskills block (`@rem masterskills: begin` … `end`) is
replaced, so it updates the plugin from origin/main, and the project's own lines stay.

`format` is `format_check.check`: the format 8 items (`references/format.md` of
`loc-init`) and which of them still fail.

`empty` lists the sections that hold nothing but the template's comment or
`<placeholder>`: the ones `loc-init` may fill from a brainstorm.

A new project (no `loc/PRD.md`) starts with its brainstorm (024 B-11): without `--setup` only
`loc/inbox/` and `NNN-U-brainstorm-project.md` are created, once, with a `## Project` section
of five lines (`PROJECT_LINES`), and it prints {"ok": true, "stage": "brainstorm",
"brainstorm": ..., "missing": [...]}. `--setup` sets the project up only when none of the five
is missing; otherwise {"ok": false, "error": "brainstorm-incomplete", "missing": [...]}, exit 1.

What the setup or the frame waits for is kept in `loc/state/init.json` (`init_state.py`) and reported as
`waiting`; running again goes on from it and never resets it. `--wait` records it: `--question NNN` (an open
question file, repeatable), `--drafts loc/tmp/frame-drafts.md` (a new project's checked drafts, before the user
sees them). `--setup` refuses while a recorded question is open, or when the drafts are not the ones recorded.
`--settled`, once the drafts are written and their file is gone, moves the answered questions to
`loc/inbox/done/` and ends the wait; what is still open stays.

`--check` writes nothing. After filling sections from a brainstorm it prints
{"ok": true, "project": ..., "empty": {...}, "not_english": [...]}, where
`not_english` lists the `CLAUDE.md` sections holding Polish letters
(`CLAUDE.md` is written in English).

Prints JSON to stdout:
    {"ok": true, "project": ..., "created": [...], "updated": [{"path", "added"}],
     "existing": [...], "skipped": [{"path", "reason"}], "moved": [{"from", "to"}] (when any),
     "empty": {"CLAUDE.md": [...], "loc/PRD.md": [...]}, "format": {"ok", "items"}}
or, without git (exit code 2):
    {"ok": false, "project": ..., "error": "no-git", "message": ...}
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import init_state
from migrate import FORMAT

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = PLUGIN_ROOT / "templates"

DIRS = ["loc/inbox", "loc/inbox/done", "loc/diagrams", "loc/diagrams/tmp", "loc/state", "loc/review"]
DOCS = ["loc/PRD.md", "loc/PATTERNS.md", "loc/MEMORY.md", "loc/moves.md", "loc/TEST-PLAN.md"]
LOC_ENTRY = re.compile(r"^/?loc(/(\*\*?)?)?\s*$")
PRD_FRAME = ["Goal", "Core idea", "Scenarios"]  # Directions is work to plan, not the project's frame
POLISH = re.compile("[\u0104\u0105\u0106\u0107\u0118\u0119\u0141\u0142\u0143\u0144\u00d3\u00f3\u015a\u015b\u0179\u017a\u017b\u017c]")
PLACEHOLDER = re.compile(r"<!--.*?-->|^#*\s*<[^>\n]*>\s*$", re.S | re.M)

SESSION = re.compile(r"^[\w-]+$")
CLAUDE_BAT = """@rem Resumes the Claude Code session in which loc-init ran.
@cd /d "%~dp0"
@set "CLAUDE=claude.exe"
@where claude.exe >nul 2>nul || set "CLAUDE=%USERPROFILE%\\.local\\bin\\claude.exe"
@"%CLAUDE%" --resume {session} %*
@exit /b %ERRORLEVEL%
"""
# Launchers before 2.12.2 ran `claude`, which in the project directory is claude.bat itself.
OLD_CLAUDE_BAT = re.compile(r'\A@rem Resumes the Claude Code session in which loc-init ran\.\r?\n'
                            r'@cd /d "%~dp0"\r?\n@set "CLAUDE=claude"\r?\n'
                            r'@where claude >nul 2>nul \|\| set "CLAUDE=%USERPROFILE%\\\.local\\bin\\claude\.exe"\r?\n'
                            r'@"%CLAUDE%" --resume ([\w-]+) %\*\r?\n@exit /b %ERRORLEVEL%\r?\n\Z')
OPENCODE_BAT = """@rem Updates masterskills for OpenCode, then starts OpenCode in this project.
@rem masterskills: begin
@cd /d "%~dp0"
@call "{installer}"
@cd /d "%~dp0"
@rem masterskills: end
@call opencode %*
@exit /b %ERRORLEVEL%
"""
# The plugin's block of `open-code.bat`: loc-init replaces only it, so a project's own lines
# (e.g. a bridge that starts the project's local server) survive an upgrade.
BEGIN, END = "@rem masterskills: begin", "@rem masterskills: end"
INSTALLER_CALL = re.compile(r'^@call ".*opencode-install\.bat"\s*$', re.IGNORECASE)
CD_HERE = '@cd /d "%~dp0"'


# The plugin's own skills: the only `loc-*` skills a project may have (024 B-08).
PLUGIN_SKILLS = ("loc-brainstorm", "loc-debug", "loc-diagram", "loc-director", "loc-eval", "loc-init",
                 "loc-journal", "loc-orchestrate", "loc-planning", "loc-qa", "loc-review")


def plugin_skills() -> set:
    return set(PLUGIN_SKILLS)


def is_eval(project: Path) -> bool:
    """A directory `loc-eval` works in: its only clone has an `EVAL.md`, and it is no project itself.
    A folder of many clones is an ordinary workspace, whatever one of them holds."""
    if (project / ".git").exists() or (project / "loc" / "PRD.md").exists():
        return False
    clones = [path.parent for path in project.glob("*/.git")]
    return len(clones) == 1 and (clones[0] / "EVAL.md").is_file()


def foreign_skills(project: Path) -> list:
    """The project's own `loc-*` skills and commands (e.g. `loc-complete`), relative paths."""
    claude, own = project / ".claude", plugin_skills()
    found = [path for path in sorted((claude / "commands").glob("loc-*.md")) if path.stem not in own]
    found += [path for path in sorted((claude / "skills").glob("loc-*")) if path.is_dir() and path.name not in own]
    return [path.relative_to(project).as_posix() for path in found]


def move_foreign_skills(project: Path, report: dict) -> None:
    """024 B-09: a `loc-*` skill or command that is not the plugin's goes, unchanged, to `loc/tmp/`."""
    import shutil
    for rel in foreign_skills(project):
        target = project / "loc" / "tmp" / rel
        if target.exists():
            report["skipped"].append({"path": rel, "reason": f"loc/tmp/{rel} already exists"})
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(project / rel), str(target))
        report.setdefault("moved", []).append({"from": rel, "to": f"loc/tmp/{rel}"})

NO_GIT = (
    "This directory is not the root of a git repository. masterskills needs git: plans take a "
    "snapshot of every milestone with git, reviews read the diff "
    "and commits close the work. Nothing was created; with `git init` it can "
    "go on."
)


def has_git(project: Path) -> bool:
    # The project root must be the repository root: a `.git` further up belongs
    # to some other repository, not to this project.
    return (project / ".git").exists()


def newline_of(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def append(path: Path, text: str, block: str) -> None:
    nl = newline_of(text)
    if text and not text.endswith(("\n", "\r")):
        text += nl
    if text.strip():
        text += nl
    write(path, text + block.replace("\n", nl))


def opencode_installer(source: Path):
    """The `opencode-install.bat` of the repository an OpenCode build records in `SOURCE`, if it exists."""
    if not source.is_file():
        return None
    installer = Path(source.read_text(encoding="utf-8").strip()) / "opencode-install.bat"
    return installer if installer.is_file() else None


def opencode_launcher():
    """The `open-code.bat` text for this machine: its installer from the `SOURCE` of the OpenCode
    build (installed next to this Claude Code plugin, or this plugin itself), or None without one."""
    if (PLUGIN_ROOT / ".claude-plugin").is_dir():
        config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        installer = opencode_installer(config / "opencode" / "masterskills" / "SOURCE")
    elif (PLUGIN_ROOT / "SOURCE").is_file():
        installer = Path((PLUGIN_ROOT / "SOURCE").read_text(encoding="utf-8").strip()) / "opencode-install.bat"
    else:
        installer = None
    return OPENCODE_BAT.format(installer=installer) if installer else None


def ensure_launcher(project: Path, report: dict, session: str) -> None:
    if sys.platform != "win32":
        return
    launchers = []
    if (PLUGIN_ROOT / ".claude-plugin").is_dir():
        launchers.append(("claude.bat", CLAUDE_BAT.format(session=session) if SESSION.match(session) else None))
    opencode = opencode_launcher()
    if opencode:
        launchers.append(("open-code.bat", opencode))
    for name, text in launchers:
        write_launcher(project, report, name, text)


def upgrade_opencode(current: str, template: str) -> str:
    """`current` with the masterskills block of `template` in place of its own; every other line kept.

    A file without the markers (made before them) has its installer call, with the `cd` lines
    around it, replaced by the block; with no installer call the block goes after the leading
    `@rem`/`@echo` lines."""
    lines = template.splitlines()
    block = lines[lines.index(BEGIN):lines.index(END) + 1]
    have = current.splitlines()
    if BEGIN in have and END in have and have.index(BEGIN) < have.index(END):
        start, end = have.index(BEGIN), have.index(END) + 1
    else:
        calls = [i for i, line in enumerate(have) if INSTALLER_CALL.match(line.strip())]
        if calls:
            start, end = calls[0], calls[0] + 1
            while start > 0 and have[start - 1].strip() == CD_HERE:
                start -= 1
            while end < len(have) and have[end].strip() == CD_HERE:
                end += 1
        else:
            start = 0
            while start < len(have) and have[start].lower().startswith(("@rem", "@echo")):
                start += 1
            end = start
    return "\n".join(have[:start] + block + have[end:]) + "\n"


def write_launcher(project: Path, report: dict, name: str, text) -> None:
    path = project / name
    current = path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n") if path.is_file() else None
    old = OLD_CLAUDE_BAT.match(current) if name == "claude.bat" and current else None
    if old:
        write(path, CLAUDE_BAT.format(session=old.group(1)).replace("\n", "\r\n"))
        report["updated"].append({"path": name, "added": ["runs claude.exe, not claude.bat itself"]})
    elif name == "open-code.bat" and current is not None and text and upgrade_opencode(current, text) != current:
        # It must update from this machine's installer, which always builds origin/main.
        write(path, upgrade_opencode(current, text).replace("\n", "\r\n"))
        report["updated"].append({"path": name, "added": ["the masterskills block updates the plugin from "
                                                          "origin/main; the project's own lines are kept"]})
    elif path.exists():
        report["existing"].append(name)
    elif text is None:
        report["skipped"].append({"path": name, "reason": "no session id to resume: run it from the loc-init skill"})
    else:
        write(project / name, text.replace("\n", "\r\n"))
        report["created"].append(name)
        ignore(project, report, name)


def ignore(project: Path, report: dict, name: str) -> None:
    """A launcher this script made is personal (a path or a session of this machine): keep it out of git."""
    path = project / ".gitignore"
    text = path.read_bytes().decode("utf-8") if path.exists() else ""
    if any(line.strip().lstrip("/") == name for line in text.splitlines()):
        return
    append(path, text, f"# masterskills: launcher for this machine, never in git\n{name}\n")
    report["updated"].append({"path": ".gitignore", "added": [name]})


def claude_sections() -> list:
    """Split templates/CLAUDE.md into (heading, block) pairs."""
    text = (TEMPLATES / "CLAUDE.md").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^(?=## )", text)
    return [(p.splitlines()[0][3:].strip(), p.rstrip() + "\n") for p in parts if p.startswith("## ")]


def no_guessing() -> str:
    """The first sentence of templates/CLAUDE.md, above its first section."""
    return (TEMPLATES / "CLAUDE.md").read_text(encoding="utf-8").split("## ", 1)[0].strip()


def ensure_no_guessing(project: Path, report: dict) -> None:
    """Put the ban on guessing at the top of a `CLAUDE.md` that lacks it, under its title."""
    path = project / "CLAUDE.md"
    raw = path.read_bytes().decode("utf-8")
    if "DO NOT GUESS ANYTHING" in raw:
        return
    nl = newline_of(raw)
    bom, text = ("\ufeff", raw[1:]) if raw.startswith("\ufeff") else ("", raw)
    title = re.match(r"\s*# [^\n]*(?:\n|\Z)", text)
    head, rest = (title.group(0).rstrip() + nl * 2, text[title.end():]) if title else ("", text)
    write(path, bom + head + no_guessing() + nl * 2 + rest.lstrip("\r\n"))
    report["updated"].append({"path": "CLAUDE.md", "added": ["DO NOT GUESS ANYTHING, as its first sentence"]})


def ensure_claude_md(project: Path, report: dict) -> None:
    path = project / "CLAUDE.md"
    sections = claude_sections()
    if not path.exists():
        body = "\n".join(block for _, block in sections)
        write(path, f"# {project.name}\n\n{no_guessing()}\n\n{body}")
        report["created"].append("CLAUDE.md")
        return

    text = path.read_bytes().decode("utf-8")
    missing = [
        (name, block) for name, block in sections
        if not re.search(rf"(?mi)^#+\s*{re.escape(name)}\s*$", text)
    ]
    if not missing:
        report["existing"].append("CLAUDE.md")
        return
    append(path, text, "\n".join(block for _, block in missing))
    report["updated"].append({"path": "CLAUDE.md", "added": [name for name, _ in missing]})


OVERLAP_KEY = "skill never checks what the plugin's part and e2e tests"
# The 2.32.19 wording, the other way round; replaced by the rule above.
OLD_OVERLAP = re.compile(r"(?m)^- The plugin's part and e2e tests .*never cover what a project `qa-\*` skill checks.*\n?")


def overlap_rule() -> str:
    """The `## Tests` rule line of templates/CLAUDE.md: a `qa-*` skill never repeats a mapped test."""
    return next(line for name, block in claude_sections() if name == "Tests"
                for line in block.splitlines() if OVERLAP_KEY in line)


def ensure_overlap_rule(project: Path, report: dict) -> None:
    """Add the rule to a `## Tests` section of `CLAUDE.md` that lacks it (a missing section comes
    with it from `ensure_claude_md`), in place of the 2.32.19 rule that said it the other way round."""
    path = project / "CLAUDE.md"
    if not path.is_file():
        return
    raw = path.read_bytes().decode("utf-8")
    nl = newline_of(raw)
    text = raw.replace("\r\n", "\n")
    section = re.search(r"(?ms)^## Tests[ \t]*\n(.*?)(?=^## |\Z)", text)
    if not section or OVERLAP_KEY in section.group(1):
        return
    body = OLD_OVERLAP.sub("", section.group(1)).rstrip("\n")
    body = (body + "\n" if body else "") + overlap_rule() + "\n\n"
    write(path, (text[:section.start(1)] + body + text[section.end(1):]).replace("\n", nl))
    report["updated"].append({"path": "CLAUDE.md", "added": ["## Tests: a qa-* skill never checks what the plugin's tests cover"]})


def ensure_gitignore(project: Path, report: dict) -> None:
    path = project / ".gitignore"
    if not path.exists():
        write(path, "loc/\n")
        report["created"].append(".gitignore")
        return
    text = path.read_bytes().decode("utf-8")
    if any(LOC_ENTRY.match(line.strip()) for line in text.splitlines()):
        report["existing"].append(".gitignore")
        return
    append(path, text, "# masterskills: workflow files, never in git\nloc/\n")
    report["updated"].append({"path": ".gitignore", "added": ["loc/"]})


def merge(settings: dict, template: dict, prefix: str = "") -> list:
    """Add what the template has and settings lack; return the dotted names added.

    Objects are merged key by key and lists gain their missing items; a value
    the user already set is never changed.
    """
    added = []
    for key, value in template.items():
        name = prefix + key
        if key not in settings:
            settings[key] = value
            added.append(name)
        elif isinstance(value, dict) and isinstance(settings[key], dict):
            added += merge(settings[key], value, name + ".")
        elif isinstance(value, list) and isinstance(settings[key], list):
            for item in value:
                if item not in settings[key]:
                    settings[key].append(item)
                    added.append(f"{name}: {item}")
    return added


def ensure_settings(project: Path, report: dict) -> None:
    path = project / ".claude" / "settings.json"
    template = json.loads((TEMPLATES / "settings.json").read_text(encoding="utf-8"))
    if not path.exists():
        write(path, json.dumps(template, indent=2) + "\n")
        report["created"].append(".claude/settings.json")
        return
    try:
        text = path.read_bytes().decode("utf-8-sig")
        settings = json.loads(text)
    except ValueError as error:  # UnicodeDecodeError is a ValueError too
        report["skipped"].append({"path": ".claude/settings.json", "reason": f"not valid UTF-8 JSON: {error}"})
        return
    if not isinstance(settings, dict):
        report["skipped"].append({"path": ".claude/settings.json", "reason": "not a JSON object"})
        return
    missing = merge(settings, template)
    if not missing:
        report["existing"].append(".claude/settings.json")
        return
    nl = newline_of(text)
    write(path, (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").replace("\n", nl))
    report["updated"].append({"path": ".claude/settings.json", "added": missing})


def section_bodies(path: Path) -> dict:
    """Each `## ` section's body, template comments and placeholders removed."""
    return bodies_of(path.read_bytes().decode("utf-8", errors="replace")) if path.is_file() else {}


def bodies_of(text: str) -> dict:
    parts = re.split(r"(?m)^(?=## )", text)
    return {p.splitlines()[0][3:].strip(): PLACEHOLDER.sub("", p.partition("\n")[2]).strip()
            for p in parts if p.startswith("## ")}


def empty_sections(path: Path, names: list, missing_is_empty: bool = False) -> list:
    """The sections among `names` whose body is only template comments or placeholders.
    With `missing_is_empty`, a section without its heading counts too."""
    if not path.is_file():
        return []
    bodies = section_bodies(path)
    return [name for name in names if not bodies.get(name) and (name in bodies or missing_is_empty)]


def empty_report(project: Path) -> dict:
    return {
        "CLAUDE.md": empty_sections(project / "CLAUDE.md", [name for name, _ in claude_sections()]),
        # A PRD older than one of its frame sections lacks the heading: it is still to be filled.
        "loc/PRD.md": empty_sections(project / "loc" / "PRD.md", PRD_FRAME, missing_is_empty=True),
    }


def check(project: Path) -> dict:
    bodies = section_bodies(project / "CLAUDE.md")
    names = [name for name, _ in claude_sections()]
    return {"ok": True, "project": project.as_posix(), "empty": empty_report(project),
            "not_english": [name for name in names if POLISH.search(bodies.get(name, ""))]}


# 024 B-17: what a new project's brainstorm must say before the project is set up.
PROJECT_LINES = [("For", "what the project is for"), ("Users", "who uses it and how"),
                 ("Stands on", "the few points it stands on"), ("Built with", "what it is built with"),
                 ("First", "what to build first, and how to tell that it works")]
PROJECT_SECTION = re.compile(r"(?ms)^## Project\s*?$(.*?)(?=^## |\Z)")


def project_brainstorm(project: Path):
    """The brainstorm that describes a new project (it has `## Project`), or None."""
    for folder in (project / "loc" / "inbox", project / "loc" / "inbox" / "done"):
        for path in sorted(folder.glob("*-brainstorm-*.md")) if folder.is_dir() else []:
            if PROJECT_SECTION.search(path.read_text(encoding="utf-8", errors="replace")):
                return path
    return None


def project_missing(path) -> list:
    """The `## Project` lines still empty: none written, or only a `<placeholder>`."""
    section = PROJECT_SECTION.search(path.read_text(encoding="utf-8", errors="replace")) if path else None
    body = section.group(1) if section else ""
    missing = []
    for key, what in PROJECT_LINES:
        line = re.search(rf"(?m)^- \*\*{re.escape(key)}:\*\*(.*)$", body)
        if not line or not PLACEHOLDER.sub("", line.group(1)).strip():
            missing.append(what)
    return missing


def is_new(project: Path) -> bool:
    """No loc/ yet, or only what a new project starts with: its brainstorm in inbox/, a PRD.md, scratch files
    and the state of its setup."""
    state = project / "loc" / "state"
    return not any(path.name not in ("inbox", "PRD.md", "tmp", "state") for path in (project / "loc").glob("*")) \
        and not any(path.name != Path(init_state.STATE).name for path in state.glob("*"))


def seed(project: Path) -> dict:
    """024 B-11, B-12: a project without `loc/PRD.md` starts with its brainstorm, nothing else."""
    report = {"ok": True, "project": project.as_posix(), "stage": "brainstorm", "created": []}
    path = project_brainstorm(project)
    if path is None:
        import next_number
        for rel in ("loc/inbox", "loc/inbox/done"):
            if not (project / rel).is_dir():
                (project / rel).mkdir(parents=True)
                report["created"].append(rel + "/")
        number = next_number.next_number(project)
        path = project / "loc" / "inbox" / f"{number}-U-brainstorm-project.md"
        now = __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M")
        text = (TEMPLATES / "loc" / "inbox" / "brainstorm.md").read_text(encoding="utf-8")
        for key, value in (("{NNN}", number), ("{TITLE}", f"The project {project.name}"), ("{DATE}", now),
                           ("{SOURCE}", "loc-init"), ("{BY}", "loc-init")):
            text = text.replace(key, value)
        lines = "\n".join(f"- **{key}:** <{what}>" for key, what in PROJECT_LINES)
        text = text.replace("\n## Notes\n", f"\n## Project\n{lines}\n\n## Notes\n", 1)
        write(path, text)
        report["created"].append(path.relative_to(project).as_posix())
    report["brainstorm"] = path.relative_to(project).as_posix()
    report["missing"] = project_missing(path)
    state = init_state.load(project) or dict(init_state.EMPTY)
    state["brainstorm"] = report["brainstorm"]
    report["waiting"] = init_state.refreshed(project, state, report["missing"])
    init_state.save(project, report["waiting"])
    return report


def refused(project: Path, error: str, message: str, **more) -> dict:
    return {"ok": False, "project": project.as_posix(), "error": error, "message": message, **more}


def wait(project: Path, numbers: list, drafts: str) -> dict:
    """Record what the setup or the frame waits for; everything is checked before the first write."""
    new = not (project / "loc" / "PRD.md").exists()
    found = [(number, init_state.question(project, f"{int(number):03d}" if number.isdigit() else "-")) for number in numbers]
    if not numbers and not drafts:
        return refused(project, "nothing-to-wait-for", "--wait needs --question or --drafts. Nothing was recorded.")
    if lost := [number for number, path in found if path is None]:
        return refused(project, "no-question", f"No question file with number {', '.join(lost)}. Nothing was recorded.")
    if drafts and (not new or drafts != init_state.DRAFTS or not (project / drafts).is_file()):
        return refused(project, "no-drafts", f"--drafts takes {init_state.DRAFTS} of a project not set up yet. Nothing was recorded.")
    if new:
        seed(project)
    state = init_state.load(project) or dict(init_state.EMPTY)
    names = [path.relative_to(project).as_posix() for _, path in found]
    known = {Path(name).name.split("-")[0] for name in state["questions"]}
    state["questions"] = state["questions"] + [name for name in names if Path(name).name.split("-")[0] not in known]
    if drafts:
        state["drafts"] = {"path": drafts, "sha256": init_state.digest(project / drafts)}
        state["accepted"] = False
    state = init_state.refreshed(project, state, project_missing(project_brainstorm(project)) if new else ())
    init_state.save(project, state)
    return {"ok": True, "project": project.as_posix(), "waiting": state}


def settled(project: Path) -> dict:
    """End the wait: file the answered questions, keep waiting for the open ones."""
    state = init_state.load(project)
    if state is None:
        return {"ok": True, "project": project.as_posix(), "closed": []}
    if not (project / "loc" / "PRD.md").exists():
        return refused(project, "not-set-up", "The project is not set up yet. Nothing was changed.")
    if (project / init_state.DRAFTS).exists():
        return refused(project, "drafts-not-written", f"{init_state.DRAFTS} is still there: write what was accepted, "
                       "delete it, then run this again. Nothing was changed.")
    state = init_state.refreshed(project, {**state, "drafts": None, "accepted": False})
    closed = []
    for name in state["questions"]:
        path = project / name
        if init_state.is_open(project, name):
            continue
        if path.parent.name != "done":
            path.parent.joinpath("done").mkdir(exist_ok=True)
            path.rename(path.parent / "done" / path.name)
            closed.append(name)
    state["questions"] = [name for name in state["questions"] if (project / name).is_file()
                          and init_state.is_open(project, name)]
    if not state["questions"]:
        (project / init_state.STATE).unlink()
        return {"ok": True, "project": project.as_posix(), "closed": closed}
    state = init_state.refreshed(project, state)
    init_state.save(project, state)
    return {"ok": True, "project": project.as_posix(), "closed": closed, "waiting": state}


def accept(project: Path):
    """`--setup` is the user's word for the drafts they saw: a refusal, or None and the word is recorded."""
    state = init_state.load(project) or dict(init_state.EMPTY)
    waits = [name for name in init_state.refreshed(project, state)["questions"] if init_state.is_open(project, name)]
    if waits:
        return refused(project, "questions-open", f"Unanswered: {', '.join(waits)}. Nothing was set up.")
    path = project / init_state.DRAFTS
    now = init_state.digest(path) if path.is_file() else None
    if now != (state["drafts"] or {}).get("sha256"):
        return refused(project, "drafts-changed", f"{init_state.DRAFTS} is not what was recorded with `--wait --drafts`: "
                       "have it checked, record it and show it again. Nothing was set up.")
    if state["drafts"]:
        init_state.save(project, {**state, "accepted": True})
    return None


def init(project: Path, session: str = "") -> dict:
    report = {"ok": True, "project": project.as_posix(), "created": [], "updated": [], "existing": [],
              "skipped": []}

    fresh = is_new(project)
    for rel in DIRS:
        path = project / rel
        if path.is_dir():
            report["existing"].append(rel + "/")
        else:
            path.mkdir(parents=True)
            report["created"].append(rel + "/")

    for rel in DOCS:
        path = project / rel
        if path.exists():
            report["existing"].append(rel)
        else:
            text = (TEMPLATES / "loc" / path.name).read_text(encoding="utf-8")
            write(path, text.replace("{PROJECT}", project.name))
            report["created"].append(rel)

    if fresh:
        write(project / "loc" / "VERSION", f"{FORMAT}\n")
        report["created"].append("loc/VERSION")

    ensure_claude_md(project, report)
    ensure_no_guessing(project, report)
    ensure_overlap_rule(project, report)
    ensure_gitignore(project, report)
    ensure_settings(project, report)
    ensure_launcher(project, report, session)
    move_foreign_skills(project, report)
    import parts_map
    added, dropped = parts_map.update_unmapped(project)
    if added or dropped:
        report["updated"].append({"path": "loc/TEST-PLAN.md", "added": [f"unmapped: {name}" for name in added],
                                  **({"removed": [f"unmapped: {name}" for name in dropped]} if dropped else {})})
    report["empty"] = empty_report(project)
    import format_check
    report["format"] = format_check.check(project)
    if state := init_state.waiting(project):
        report["waiting"] = state
        init_state.save(project, state)
    else:
        (project / init_state.STATE).unlink(missing_ok=True)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--project",
        type=Path,
        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()),
        help="project root (default: $CLAUDE_PROJECT_DIR, then the current directory)",
    )
    parser.add_argument("--check", action="store_true",
                        help="write nothing; report empty sections and CLAUDE.md sections not in English")
    parser.add_argument("--session", default="", help="Claude Code session id for claude.bat to resume")
    parser.add_argument("--setup", action="store_true",
                        help="set up a new project (no loc/PRD.md yet) once its brainstorm says all of ## Project")
    parser.add_argument("--wait", action="store_true", help="record what the setup or the frame waits for")
    parser.add_argument("--question", action="append", default=[], metavar="NNN", help="with --wait: an open question file")
    parser.add_argument("--drafts", default="", help="with --wait: a new project's checked drafts")
    parser.add_argument("--settled", action="store_true", help="the answers are used: file them and end the wait")
    args = parser.parse_args()
    project = args.project.resolve()

    if not project.is_dir():
        print(json.dumps({"ok": False, "project": project.as_posix(), "error": "not-a-directory",
                          "message": f"{project} is not a directory. Nothing was created."}))
        return 2
    if not has_git(project):
        print(json.dumps({"ok": False, "project": project.as_posix(), "error": "no-git", "message": NO_GIT}))
        return 2

    if args.check:
        print(json.dumps(check(project), indent=2))
        return 0
    if args.wait or args.settled:
        report = wait(project, args.question, args.drafts) if args.wait else settled(project)
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1
    if not (project / "loc" / "PRD.md").exists():
        if not args.setup:
            print(json.dumps(seed(project), indent=2))
            return 0
        brainstorm = project_brainstorm(project)
        missing = project_missing(brainstorm)
        if brainstorm is None or missing:
            print(json.dumps({"ok": False, "project": project.as_posix(), "error": "brainstorm-incomplete",
                              "brainstorm": brainstorm.relative_to(project).as_posix() if brainstorm else None,
                              "missing": missing, "message": "The project's brainstorm does not say yet: "
                              + "; ".join(missing) + ". Nothing was set up."}, indent=2))
            return 1
        if refusal := accept(project):
            print(json.dumps(refusal, indent=2))
            return 1
    print(json.dumps(init(project, args.session), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
