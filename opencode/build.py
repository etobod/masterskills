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
  `Agent(subagent_type: ...)` call becomes `task(subagent_type: ...)`; OpenCode
  cannot resume an agent with `SendMessage`, so that resume becomes its fallback,
  a fresh agent from the note or the state file;
- `plugins/masterskills.ts`: runs the Python hooks from OpenCode's plugin hooks
  (write and commit guards, the agent gate on `task`, core rules and inbox in the
  system prompt, the CI check after a push);
- `masterskills/`: scripts, hooks, rules and templates, with `VERSION` and
  `MANIFEST` (every file this build wrote, so the next one removes only those).

A script command, `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/<name>.py`,
becomes `<python> -B "<absolute path>"`: OpenCode on Windows runs commands in
PowerShell, which has no `sh`. `<python>` is the first of python3, python, py
that runs Python 3 at build time, as `py.sh` would choose.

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
PYTHONS = ("python3", "python", "py")
# "resume the same <agent> with `SendMessage`: ... Only a `SendMessage` that fails (...) starts " up to the fallback.
RESUME = re.compile(r"resume the same \S+ with `SendMessage`: [^\n]*?Only a `SendMessage` that fails \(the agent is gone\) starts ")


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
    # OpenCode has no `SendMessage`: the resume becomes its fallback, a fresh agent from the note or state file.
    text = RESUME.sub("start ", text)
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
    return head + f"---\nLoad the `{fields['name']}` skill with the skill tool and follow it.\n\n$ARGUMENTS\n"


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
                if source.suffix in TEXT else source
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
