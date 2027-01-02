"""Build the OpenCode version of masterskills from this repository.

The Claude Code plugin is the source; this script only translates it:

- `skills/<name>/` (SKILL.md and references): front matter cut to `name` and
  `description`;
- `commands/<name>.md`: a `/<name>` command per skill that loads it (OpenCode
  lists skills only in `/skills`, not as commands of their own); a skill with
  `context: fork` runs in its `agent` as a subtask; a skill with
  `disable-model-invocation: true` is only a command that holds its text, so
  the model does not see it in its list;
- `agents/<name>.md`: `mode: subagent`, and `tools:` turned into `permission:`;
  `opencode/agents/` adds agents for what Claude Code has built in (`code-review`),
  and a `Skill(skill: "code-review", ...)` call becomes a call of that agent; an
  agent with the `Agent` tool (the orchestrator, the planner, the debugger, the reviewer and `qa`) gets `task`, and an
  `Agent(subagent_type: ...)` call becomes `task(subagent_type: ...)`; a resume
  with `SendMessage` becomes a `task` call with the agent's `task_id`, which goes
  on in the same session. Only when that session is gone does a resume start a
  fresh agent; a lost report never does (core rule 6a);
- `Skill(skill: ...)` becomes `skill(name: ...)` with its arguments beside it, as
  OpenCode's tool takes none; a skill with `context: fork` (`loc-qa`) becomes a
  `task` of its agent, which loads the skill itself, so it keeps its own context;
- nothing runs in the background in OpenCode: a long command gets a larger
  `timeout` of the command tool instead, which ends it with everything it started,
  so what the skills say about background runs and `TaskStop` becomes that;
- `plugins/masterskills.ts`: runs the Python hooks from OpenCode's plugin hooks
  (write and commit guards, the agent gate on `task`, core rules and inbox in the
  system prompt, the CI check after a push);
- `masterskills/`: scripts, hooks, rules and templates, with `VERSION` and
  `MANIFEST` (every file this build wrote, so the next one removes only those).

A script command, `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/<name>.py`,
becomes `<python> -B "<absolute path>"`: OpenCode on Windows runs commands in
PowerShell, which has no `sh`. `<python>` is the first of python3, python, py
(on Windows python3, often the Microsoft Store stub, comes last) that runs
Python 3 at build time.

`date "+<format>"` becomes `<python> -c "import time; ..."` for the same reason.

`${CLAUDE_PLUGIN_ROOT}` in Markdown becomes an absolute path, since OpenCode has
no such variable, and the `masterskills:` prefix of skill and agent names goes.

Usage:
  python opencode/build.py --out <dir>   build into <dir>
  python opencode/build.py --install     build into the OpenCode config directory
                                         ($XDG_CONFIG_HOME/opencode, default
                                         ~/.config/opencode) and add to its
                                         opencode.json what projects need
Exit code 0 on success, 1 on an error.
"""

import argparse
import functools
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAYLOAD = ("scripts", "hooks", "rules", "templates")
SKIPPED = re.compile(r"(__pycache__|\.pyc$)")
TEXT = {".md", ".json"}
RULES = "masterskills/rules/core.md"
# The session starts the orchestrator, it starts `qa`, and `qa` its judge. OpenCode's default is 1.
AGENT_DEPTH = 3
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SCRIPT = re.compile(r'sh "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/py\.sh" (\S+\.py)')
CODE_REVIEW = re.compile(r'Skill\(skill: "code-review", args: ("[^"]*")\)')
DATE = re.compile(r'\bdate "\+([%A-Za-z: -]+)"')
FORKED = re.compile(r'`Skill\(skill: "masterskills:([\w-]+)", args: "([^"`]*)"\)`')
BY_NAME = re.compile(r'`Skill\(skill: "([\w<>-]+)"\)`')
# On Windows `python3` is usually the Microsoft Store stub, which can take most of a minute to answer.
PYTHONS = ("python", "py", "python3") if sys.platform == "win32" else ("python3", "python", "py")
# What only Claude Code has, in the skills' own words -> what OpenCode does instead. Each must still be found
# somewhere in the sources: a reworded one stops the build instead of reaching OpenCode untranslated.
WORDS = {
    "with `SendMessage`": "with a `task` call that has its `task_id` (the `id` its first answer gave)",
    "Only a `SendMessage` that fails (the agent is gone)": "Only such a call that fails (the agent is gone)",
    "run it again in the background, as below, never with `&` or a detached start: wait for it at most three times "
    "10 minutes, a wait that ends when the command ends, killed included, never an endless `until` loop. Still running "
    "after that: stop it and count the round as failed":
        "run it again, once, with the timeout `1800000` ms, never with `&` or a detached start. Killed again: count the "
        "round as failed",
    "Before a milestone becomes `done`, `stuck` or `waiting`, before the review and every stop or report, stop every "
    "background command you started that still runs.":
        "There are no background commands: the timeout ends a command with everything it started.",
    "Stop your background commands (**Long commands**), mark": "Mark",
    "stop your background commands (**Long commands**), record": "record",
    "one in the background only with a deadline, and stopped (`TaskStop`) before a milestone ends, a gate, a stop or "
    "your report.": "the tool's timeout ends a run with everything it started, so none outlives its call.",
    "A running orchestrator of that plan is stopped first (`TaskStop`; its state file stays).":
        "Its orchestrator ran only inside its `task` call, so none of this session runs now; its state file stays.",
    "wait --quick <NNN>` in the background; when it ends, ask again.":
        "wait --quick <NNN>` with the command tool's timeout at `1800000` ms; when it ends or is "
        "killed, ask again.",
    "For Claude Code, write `.claude/settings.local.json` here: `{\"enabledPlugins\": {\"masterskills@masterskills\": false, "
    "\"masterskills@synced\": false}}` (the second is a copy synced from claude.ai that would take its place). It works only "
    "after a reload: end your turn by asking the user to type `/reload-plugins`, then `go on`. Go on only when the "
    "conversation shows the output of that reload and `claude plugin list` shows no `masterskills@…` enabled or loaded. Not "
    "so, or the write refused: do not do that run, and report it.":
        "In OpenCode it is an empty file `.masterskills-off` in this directory; it works at once.",
}
LEFT = re.compile(r"SendMessage|TaskStop|\bSkill\(|\bAgent\(subagent_type|\$\{CLAUDE_PLUGIN_ROOT\}|AskUserQuestion")
# The same for the texts the scripts and hooks print: {file: {words: OpenCode's}}. Translated here, in the program,
# so that what a script reads from the project is never touched.
PROGRAMS = {
    "scripts/lost_report.py": {
        "a SendMessage that failed": "a `task` call that failed",
        "ask the same agent again with SendMessage (": "ask the same agent again: `task` with its `task_id` (",
        "ask {who} with SendMessage for its whole report again": "ask {who} for its whole report again, a `task` call with that id as `task_id`",
        "The `code-review` skill (`--role code-review --agent code-review`) has no end line or count of ours: only\n"
        "an empty answer or an error is lost, and the same call is run again.\n\n": "",
        'SKILL = "code-review"  # a skill, not one of our agents': "SKILL = None  # code-review is an agent here, with our end line and count",
    },
    "scripts/check_plan.py": {
        "/masterskills:": "/",
        "the plan (${CLAUDE_PLUGIN_ROOT}/skills/": "the plan (@@ROOT@@/skills/",
        '"(${CLAUDE_PLUGIN_ROOT}/skills/': '"(@@ROOT@@/skills/',
        "(repair it: ${CLAUDE_PLUGIN_ROOT}/skills/": "(repair it: @@ROOT@@/skills/",
    },
    "scripts/document_update.py": {
        """'sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/document_update.py'""":
            """'@@PYTHON@@ -B "@@ROOT@@/masterskills/scripts/document_update.py"'""",
    },
    "scripts/course.py": {"/masterskills:": "/"},
    "scripts/init_state.py": {"/masterskills:": "/"},
    "scripts/planning_resume.py": {"/masterskills:": "/"},
    "scripts/quick_debug.py": {"/masterskills:": "/"},
    "hooks/agent_gate.py": {
        "/masterskills:": "/",
        "is a plan already: masterskills:loc-orchestrate": "is a plan already: loc-orchestrate",
        "ask it with AskUserQuestion": "ask it with the `question` tool",
        "Start it with the Agent tool": "Start it with a `task` call without `task_id`",
    },
    "hooks/session_start.py": {"/masterskills:": "/", "as `${CLAUDE_PLUGIN_ROOT}/skills/": "as `@@ROOT@@/skills/"},
}


@functools.lru_cache(maxsize=None)
def find_python() -> str:
    for candidate in PYTHONS:
        if not shutil.which(candidate):
            continue
        probe = subprocess.run([candidate, "-c", "import sys; sys.exit(sys.version_info[0] != 3)"],
                               capture_output=True)
        if probe.returncode == 0:
            return candidate
    return "python"


def front_matter(text: str) -> tuple:
    """Split `---` front matter into ({key: value}, body). Values are one line each."""
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        raise ValueError("no front matter")
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        fields[key.strip()] = value
    return fields, text[match.end():]


def called_skill(match: re.Match) -> str:
    """A skill of the plugin called with arguments, as OpenCode can do it."""
    name, given = match.groups()
    fields, _ = front_matter((ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))
    if fields.get("context") == "fork" and fields.get("agent"):
        return (f'`task(subagent_type: "{fields["agent"].removeprefix("masterskills:")}", prompt: '
                f'"Load the {name} skill with the skill tool and follow it: {given}")`')
    return f'`skill(name: "{name}")` with `{given}` as its `$ARGUMENTS`'


def program(source: Path, out: Path) -> str:
    """A script or hook with the texts it prints in OpenCode's words."""
    text = source.read_text(encoding="utf-8")
    for claude, ours in PROGRAMS[source.relative_to(ROOT).as_posix()].items():
        if claude not in text:
            raise ValueError(f"{source}: no longer says {claude!r}: change PROGRAMS")
        text = text.replace(claude, ours.replace("@@ROOT@@", out.resolve().as_posix()).replace("@@PYTHON@@", find_python()))
    return text


def translate(text: str, out: Path) -> str:
    base = out.resolve().as_posix()
    text = SCRIPT.sub(lambda m: f'{find_python()} -B "{base}/masterskills/{m.group(1)}"', text)
    text = text.replace("${CLAUDE_PLUGIN_ROOT}/skills/", f"{base}/skills/")
    text = text.replace("${CLAUDE_PLUGIN_ROOT}", f"{base}/masterskills")
    # Only Claude Code has a session id to resume; OpenCode's launcher needs none.
    text = text.replace(' --session "${CLAUDE_SESSION_ID}"', "")
    # Claude Code's code-review skill is built in; OpenCode gets the agent in opencode/agents/.
    text = CODE_REVIEW.sub(lambda m: f'task(subagent_type: "code-review", prompt: {m.group(1)})', text)
    # `date "+<format>"` fails in PowerShell, where OpenCode on Windows runs commands.
    text = DATE.sub(lambda m: f'{find_python()} -c "import time; print(time.strftime(\'{m.group(1)}\'))"', text)
    # OpenCode starts an agent with its `task` tool.
    text = text.replace("Agent(subagent_type: ", "task(subagent_type: ")
    text = FORKED.sub(called_skill, text)
    # OpenCode can be set not to see the skills of `.claude/skills/`.
    text = BY_NAME.sub(lambda m: f'`skill(name: "{m.group(1)}")` (it knows no such skill: read its `SKILL.md` and follow it)', text)
    for claude, ours in WORDS.items():
        text = text.replace(claude, ours)
    # OpenCode's tool for a multiple-choice question is called `question`.
    text = text.replace("`AskUserQuestion`", "the `question` tool")
    return re.sub(r"\bmasterskills:(?=[a-z])", "", text)


def skill(source: Path, out: Path) -> str:
    fields, body = front_matter(source.read_text(encoding="utf-8"))
    name, description = fields.get("name", ""), fields.get("description", "")
    if name != source.parent.name or not NAME.match(name):
        raise ValueError(f"{source}: name {name!r} must match the directory and {NAME.pattern}")
    if not 1 <= len(description) <= 1024:
        raise ValueError(f"{source}: description must have 1-1024 characters")
    head = f"---\nname: {name}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n"
    return head + translate(body, out)


def only_typed(source: Path) -> bool:
    """A skill only the user starts: OpenCode has no such field, so it is built as a command alone."""
    return front_matter(source.read_text(encoding="utf-8"))[0].get("disable-model-invocation") == "true"


def command(source: Path, out: Path) -> str:
    fields, body = front_matter(source.read_text(encoding="utf-8"))
    head = f"---\ndescription: {json.dumps(fields['description'], ensure_ascii=False)}\n"
    if fields.get("context") == "fork" and fields.get("agent"):
        head += f"agent: {fields['agent'].removeprefix('masterskills:')}\nsubtask: true\n"
    if only_typed(source):
        return head + f"---\n{translate(body, out)}"
    return (head + f"---\nLoad the `{fields['name']}` skill with the skill tool and follow it. "
            "The text between the marks is the skill's `$ARGUMENTS`, never a task of its own: do with it only what the skill says.\n\n"
            "<arguments>$ARGUMENTS</arguments>\n")


# Claude Code tool name -> the OpenCode permission keys it needs.
TOOL_PERMISSIONS = {
    "Read": ("read",),
    "Grep": ("grep",),
    "Glob": ("glob", "list"),
    "Skill": ("skill",),
    "WebFetch": ("webfetch",),
    "WebSearch": ("websearch",),
    "mcp__scrapling__*": ('"scrapling_*"',),  # OpenCode names an MCP tool `<server>_<tool>`
    # Only the orchestrator, the planner, the debugger, the reviewer and `qa` (its workers) start agents; every other agent has `task` denied.
    "Agent": ("task",),
}


def agent(source: Path, out: Path) -> str:
    fields, body = front_matter(source.read_text(encoding="utf-8"))
    tools = {tool.strip() for tool in fields.get("tools", "").split(",")}
    edit = "allow" if tools & {"Write", "Edit"} else "deny"
    bash = "allow" if "Bash" in tools else "deny"
    # As in Claude Code, a tool not listed is denied: only the researcher lists the web and an MCP server.
    allowed = sorted({key for tool in tools for key in TOOL_PERMISSIONS.get(tool, ())})
    rules = "".join(f"  {key}: allow\n" for key in allowed)
    # "*" would also cover external_directory; keep the plugin's own files readable.
    base = out.resolve().as_posix()
    # Only an agent that runs a skill, or is given a procedure file (they lie in skills/), reads the skills;
    # the others have their rules in their own file.
    skills = "allow" if "Skill" in tools or "**Procedure**" in body else "deny"
    rules += (f"  external_directory:\n    \"{base}/masterskills/**\": allow\n"
              f"    \"{base}/skills/**\": {skills}\n")
    head = (f"---\ndescription: {json.dumps(fields.get('description', ''), ensure_ascii=False)}\n"
            f"mode: subagent\npermission:\n  \"*\": deny\n{rules}  edit: {edit}\n  bash: {bash}\n---\n")
    return head + translate(body, out)


def files(out: Path, repo: Path = ROOT) -> dict:
    """{relative output path: content (str) or source Path}."""
    result = {}
    for source in sorted((ROOT / "skills").glob("*/**/*.md")):
        rel = source.relative_to(ROOT).as_posix()
        if source.name != "SKILL.md":
            result[rel] = translate(source.read_text(encoding="utf-8"), out)
            continue
        built = skill(source, out)  # also checks the name and the description
        if not only_typed(source):
            result[rel] = built
        result[f"commands/{source.parent.name}.md"] = command(source, out)
    for source in sorted((ROOT / "agents").glob("*.md")) + sorted((ROOT / "opencode" / "agents").glob("*.md")):
        result[f"agents/{source.name}"] = agent(source, out)
    for top in PAYLOAD:
        for source in sorted((ROOT / top).rglob("*")):
            rel = source.relative_to(ROOT).as_posix()
            if source.is_dir() or SKIPPED.search(rel):
                continue
            target = f"masterskills/{rel}"
            result[target] = translate(source.read_text(encoding="utf-8"), out) \
                if source.suffix in TEXT else program(source, out) if rel in PROGRAMS else source
    said = "\n".join(path.read_text(encoding="utf-8") for top in ("skills", "agents") for path in (ROOT / top).rglob("*.md"))
    for words in WORDS:
        if words not in said:
            raise ValueError(f"no skill or agent says {words!r} any more: change WORDS")
    for rel, content in result.items():
        if rel.endswith(".md") and isinstance(content, str) and (left := LEFT.search(content)):
            raise ValueError(f"{rel}: {left.group(0)} is Claude Code's, translate it")
    base = out.resolve().as_posix()
    hooks = (ROOT / "opencode" / "plugin" / "masterskills.ts").read_text(encoding="utf-8")
    result["plugins/masterskills.ts"] = hooks.replace("@@MASTERSKILLS_ROOT@@", f"{base}/masterskills")
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    result["masterskills/VERSION"] = plugin["version"] + "\n"
    # init_project.py points open-code.bat at this repository's installer.
    # The installer builds from a worktree of origin/main and names the
    # repository itself with --source, so open-code.bat never calls the copy.
    result["masterskills/SOURCE"] = str(repo.resolve()) + "\n"
    return result


def build(out: Path, repo: Path = ROOT) -> str:
    out.mkdir(parents=True, exist_ok=True)
    manifest = out / "masterskills" / "MANIFEST"
    new = files(out, repo)
    old = manifest.read_text(encoding="utf-8").split() if manifest.exists() else []
    for rel in old:
        if rel not in new and (out / rel).is_file():
            (out / rel).unlink()
            parent = (out / rel).parent
            while parent != out and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent
    for rel, content in new.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, Path):
            shutil.copyfile(content, target)
        else:
            target.write_text(content, encoding="utf-8", newline="\n")
    manifest.write_text("\n".join(sorted(new)) + "\n", encoding="utf-8", newline="\n")
    return new["masterskills/VERSION"].strip()


def configure(out: Path) -> list:
    """Add to opencode.json what every project needs, leaving the user's values alone:
    the project's CLAUDE.md in `instructions` (OpenCode skips it when an AGENTS.md
    exists), reading the plugin's own files without a prompt, and never reading agent definitions, and agents that
    start agents (`AGENT_DEPTH`). Also removes the
    core rules entry 1.13.0 added: the plugin now puts them in the system prompt.
    Returns what could not be added, for the user to add by hand."""
    config = out / "opencode.json"
    base = out.resolve().as_posix()
    # An agent is called, never read: its definition is for OpenCode, not for the session.
    allow = {f"{base}/masterskills/**": "allow", f"{base}/skills/**": "allow", f"{base}/agents/**": "deny"}
    manual = ['"instructions": ["CLAUDE.md"]',
              '"permission": {"external_directory": ' + json.dumps(allow) + "}",
              f'"experimental": {{"subagent_depth": {AGENT_DEPTH}}}']
    data = {"$schema": "https://opencode.ai/config.json"}
    if config.exists():
        try:
            data = json.loads(config.read_text(encoding="utf-8"))
        except ValueError:
            return manual
        if not isinstance(data, dict):
            return manual
    missing = []
    instructions = data.setdefault("instructions", [])
    rules = (out / RULES).resolve().as_posix()
    if not isinstance(instructions, list):
        missing.append(manual[0])
    else:
        if rules in instructions:
            instructions.remove(rules)
        if "CLAUDE.md" not in instructions:
            instructions.append("CLAUDE.md")
    permission = data.setdefault("permission", {})
    external = permission.setdefault("external_directory", {}) if isinstance(permission, dict) else None
    if isinstance(external, dict):
        for pattern, action in allow.items():
            external.setdefault(pattern, action)
    else:
        missing.append(manual[1])
    # `subagent_depth` at the top level is the older name of the same setting.
    experimental = data.get("experimental", {})
    if not isinstance(experimental, dict):
        missing.append(manual[2])
    else:
        depth = experimental.get("subagent_depth", data.get("subagent_depth"))
        if depth is None:
            data["experimental"] = {**experimental, "subagent_depth": AGENT_DEPTH}
        elif not isinstance(depth, int) or depth < AGENT_DEPTH:
            missing.append(manual[2])
    config.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--out", type=Path, help="build into this directory")
    target.add_argument("--install", action="store_true", help="build into the OpenCode config directory")
    parser.add_argument("--source", type=Path, default=ROOT,
                        help="the repository open-code.bat calls the installer from (default: this one)")
    args = parser.parse_args()
    if args.install:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        out = Path(base) / "opencode"
    else:
        out = args.out
    try:
        version = build(out, args.source)
    except (OSError, ValueError, KeyError) as error:
        print(f"masterskills: {error}", file=sys.stderr)
        return 1
    print(f"masterskills {version} -> {out.resolve().as_posix()}")
    if args.install:
        missing = configure(out)
        if missing:
            print(f"Could not edit {(out / 'opencode.json').as_posix()}; add by hand:")
            for line in missing:
                print(f"  {line}")
        print("Restart OpenCode to load it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
