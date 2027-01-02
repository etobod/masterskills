"""Tests for opencode/build.py: the OpenCode version built from the Claude Code plugin."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Scratch directories stay inside the repository (nothing is written outside it), in an ignored directory.
SCRATCH = ROOT / "tmp" / "scratch" / "tests"


def front(text: str) -> str:
    return re.match(r"^---\n(.*?)\n---\n", text, re.S).group(1)


class OpenCodeBuildTest(unittest.TestCase):
    shared = None  # one build of the plugin that tests only read, made on first use

    @classmethod
    def tearDownClass(cls):
        if cls.shared:
            shutil.rmtree(cls.shared, True)
            cls.shared = None

    def built(self) -> Path:
        """The build output for a test that only reads it: built once per class, never changed."""
        if OpenCodeBuildTest.shared is None:
            SCRATCH.mkdir(parents=True, exist_ok=True)
            out = Path(tempfile.mkdtemp(dir=SCRATCH))
            self.run_build("--out", str(out))
            OpenCodeBuildTest.shared = out
        return OpenCodeBuildTest.shared

    def scratch(self) -> Path:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        path = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, path, True)
        return path

    def run_build(self, *args: str, config_home: Path = None) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        if config_home:
            env["XDG_CONFIG_HOME"] = str(config_home)
        result = subprocess.run([sys.executable, "-B", str(ROOT / "opencode" / "build.py"), *args],
                                capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_every_skill_and_agent_is_built_without_the_plugin_root(self):
        out = self.built()
        for skill in (ROOT / "skills").iterdir():
            typed = "\ndisable-model-invocation: true\n" in (skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertEqual((out / "skills" / skill.name / "SKILL.md").is_file(), not typed, skill.name)
            self.assertTrue((out / "commands" / f"{skill.name}.md").is_file(), skill.name)
        for agent in (ROOT / "agents").glob("*.md"):
            self.assertTrue((out / "agents" / agent.name).is_file(), agent.name)
        self.assertTrue((out / "masterskills" / "scripts" / "py.sh").is_file())
        self.assertTrue((out / "masterskills" / "rules" / "core.md").is_file())
        for path in out.rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("CLAUDE_PLUGIN_ROOT", text, path)
            self.assertNotRegex(text, r"masterskills:[a-z]", path)
        orchestrate = (out / "skills" / "loc-orchestrate" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"{out.resolve().as_posix()}/masterskills/scripts/check_plan.py", orchestrate)

    def test_skill_front_matter_is_what_opencode_reads(self):
        out = self.built()
        for path in (out / "skills").glob("*/SKILL.md"):
            head = front(path.read_text(encoding="utf-8"))
            name = re.search(r"^name: (.+)$", head, re.M).group(1)
            self.assertEqual(name, path.parent.name)
            self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
            description = json.loads(re.search(r"^description: (.+)$", head, re.M).group(1))
            self.assertTrue(1 <= len(description) <= 1024, path)
            for field in ("argument-hint", "context", "agent", "metadata"):
                self.assertNotRegex(head, rf"^{field}:", path)
            command = (out / "commands" / f"{name}.md").read_text(encoding="utf-8")
            self.assertIn(f"Load the `{name}` skill", command)
            # 036 B-04: the text after the command is the skill's input, not a second task.
            self.assertIn("<arguments>$ARGUMENTS</arguments>", command)
            self.assertIn("never a task of its own", command)
        qa = front((out / "commands" / "loc-qa.md").read_text(encoding="utf-8"))
        self.assertIn("agent: qa", qa)
        self.assertIn("subtask: true", qa)

    def test_agents_are_subagents_with_permissions(self):
        out = self.built()
        judge = front((out / "agents" / "judge.md").read_text(encoding="utf-8"))
        self.assertIn("mode: subagent", judge)
        self.assertIn("edit: deny", judge)
        self.assertIn("bash: deny", judge)
        self.assertNotRegex(judge, r"^tools:")
        qa = front((out / "agents" / "qa.md").read_text(encoding="utf-8"))
        self.assertIn("edit: allow", qa)
        self.assertIn("bash: allow", qa)

    def test_agents_get_only_their_listed_tools(self):
        # Claude Code limits an agent to its `tools:`; OpenCode would otherwise give it
        # the web and every MCP server.
        out = self.built()
        for name in ("rubber-duck", "judge", "code-review"):
            head = front((out / "agents" / f"{name}.md").read_text(encoding="utf-8"))
            lines = head.splitlines()
            self.assertIn('  "*": deny', lines, name)
            self.assertLess(lines.index('  "*": deny'), lines.index("  read: allow"), name)
            for tool in ("grep", "glob", "list"):
                self.assertIn(f"  {tool}: allow", lines, name)
            for tool in ("webfetch", "websearch", "task", "skill"):
                self.assertNotIn(f"  {tool}: allow", lines, name)
        qa = front((out / "agents" / "qa.md").read_text(encoding="utf-8")).splitlines()
        self.assertIn("  skill: allow", qa)
        base = out.resolve().as_posix()
        self.assertIn(f'    "{base}/masterskills/**": allow', qa)
        self.assertIn(f'    "{base}/skills/**": allow', qa)
        duck = front((out / "agents" / "rubber-duck.md").read_text(encoding="utf-8")).splitlines()
        self.assertIn(f'    "{base}/skills/**": deny', duck, "an agent without Skill never reads the skills")
        for path in (ROOT / "agents").glob("*.md"):
            if "Skill" not in front(path.read_text(encoding="utf-8")):  # qa and orchestrator run skills
                self.assertIn("Never read the plugin's skills", path.read_text(encoding="utf-8"), path.name)

    def test_only_the_researcher_reaches_the_web(self):  # 035 B-15
        out = self.built()
        web = ('  "scrapling_*": allow', "  webfetch: allow", "  websearch: allow")
        for path in (out / "agents").glob("*.md"):
            lines = front(path.read_text(encoding="utf-8")).splitlines()
            with self.subTest(agent=path.stem):
                self.assertEqual([line for line in web if line in lines], list(web) if path.stem == "researcher" else [])

    def test_only_the_orchestrator_and_planner_start_agents(self):
        # The orchestrator and the planner run workers with `task`; code-review is one of them, so no third level.
        out = self.built()
        for name in ("orchestrator.md", "planner.md"):
            lines = front((out / "agents" / name).read_text(encoding="utf-8")).splitlines()
            self.assertIn("mode: subagent", lines)
            self.assertIn("  task: allow", lines, name)
        body = (out / "agents" / "orchestrator.md").read_text(encoding="utf-8")
        self.assertNotIn("`code-review`, `loc-review`", body)  # code-review is an agent here, not a skill
        self.assertIn("`code-review` you run as the procedure calls it", body)
        for path in (out / "agents").glob("*.md"):
            if path.name not in ("orchestrator.md", "planner.md", "qa.md", "debugger.md", "reviewer.md"):
                self.assertNotIn("  task: allow", front(path.read_text(encoding="utf-8")).splitlines(), path.name)
        skill = (out / "skills" / "loc-orchestrate" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('task(subagent_type: "orchestrator"', skill)
        self.assertNotIn("Agent(", skill)
        review = (out / "skills" / "loc-review" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('task(subagent_type: "reviewer"', review)
        steps = (out / "skills" / "loc-review" / "references" / "review.md").read_text(encoding="utf-8")
        self.assertIn('task(subagent_type: "code-review"', steps)
        debug = (out / "skills" / "loc-debug" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('task(subagent_type: "debugger"', debug)
        self.assertIn("one fresh debugger with the same prompt as §1", debug)
        frame = (out / "skills" / "loc-init" / "references" / "frame.md").read_text(encoding="utf-8")
        self.assertIn('task(subagent_type: "framer"', frame)
        self.assertIn("one fresh framer with the same prompt as §2", frame)

    def test_an_agent_can_read_its_procedure(self):
        # A procedure file lies in skills/: an agent denied that directory starts with nothing to follow.
        out = self.built()
        given = 0
        for skill in (out / "skills").rglob("*.md"):
            for name, path in re.findall(r'task\(subagent_type: "([\w-]+)", prompt: "[^"]*?Procedure: (\S+?\.md)"',
                                         skill.read_text(encoding="utf-8")):
                given += 1
                self.assertTrue(Path(path).is_file(), path)
                head = front((out / "agents" / f"{name}.md").read_text(encoding="utf-8"))
                self.assertIn(f'"{out.resolve().as_posix()}/skills/**": allow', head, name)
        self.assertEqual(given, 5)  # planner, orchestrator, debugger, framer, reviewer

    def test_a_resume_goes_on_in_the_same_agent(self):  # 035 B-20
        # `SendMessage` is a `task` call with the agent's `task_id`; only a resume whose agent is gone starts a fresh one.
        out = self.built()
        planning = (out / "skills" / "loc-planning" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('task(subagent_type: "planner"', planning)
        self.assertIn("Only such a call that fails (the agent is gone) starts one fresh planner with the same prompt as §3", planning)
        orchestrate = (out / "skills" / "loc-orchestrate" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Answers: <done paths, or none>", orchestrate)
        self.assertIn("appends them to `next_action`", orchestrate)
        self.assertIn("preserving its existing text", orchestrate)
        self.assertIn("Then resume the same `orchestrator` with a `task` call that has its `task_id`", orchestrate)
        self.assertIn("Only such a call that fails (the agent is gone) starts one fresh orchestrator", orchestrate)
        self.assertIn("Pass `Answers: <done paths>` in that fresh prompt too", orchestrate)
        self.assertLess(orchestrate.index("appends them to `next_action`"),
                        orchestrate.index("moves every answered file to `loc/inbox/done/`"))
        self.assertLess(orchestrate.index("moves every answered file to `loc/inbox/done/`"),
                        orchestrate.index("clears `questions`"))
        self.assertLess(orchestrate.index("clears `questions`"),
                        orchestrate.index("Pass `Answers: <done paths>` in that fresh prompt too"))
        self.assertIn("it goes on from the note. Its report goes back to §3's list", planning)
        run = (out / "skills" / "loc-orchestrate" / "references" / "run.md").read_text(encoding="utf-8")
        self.assertIn("reads the recorded answer paths from the plan's `## Resolution`, `next_action` and the prompt's `Answers:`", run)
        for path in out.rglob("*.md"):
            for claude in ("SendMessage", "TaskStop", "Skill(", "Agent(subagent_type"):
                self.assertNotIn(claude, path.read_text(encoding="utf-8"), path.name)

    def test_nothing_waits_in_a_background_opencode_does_not_have(self):  # 035 B-20
        out = self.built()
        for rel in ("skills/loc-orchestrate/references/run.md", "agents/orchestrator.md", "skills/loc-debug/SKILL.md",
                    "skills/loc-director/SKILL.md"):
            text = (out / rel).read_text(encoding="utf-8")
            self.assertNotIn("in the background", text, rel)
            self.assertNotIn("your background commands", text, rel)
        self.assertIn("`1800000` ms", (out / "skills/loc-orchestrate/references/run.md").read_text(encoding="utf-8"))

    def test_a_lost_report_is_asked_from_the_same_session(self):  # 035 B-20
        out = self.built()
        store = self.scratch() / "loc" / "tmp"
        store.mkdir(parents=True)
        for role in ("judge", "code-review"):  # code-review is an agent here, with our end line
            (store / "answer.txt").write_text("Findings: 2\n1. one", encoding="utf-8")
            result = subprocess.run([sys.executable, "-B", str(out / "masterskills" / "scripts" / "lost_report.py"),
                                     "--project", str(store.parent.parent), "report", "--store", f"loc/tmp/{role}.md",
                                     "--task", "t", "--role", role, "--agent", "ses_1", "--report", "loc/tmp/answer.txt"],
                                    capture_output=True, text=True, encoding="utf-8")
            said = json.loads(result.stdout)
            self.assertEqual(said["next"], "retry_same", said)
            self.assertIn(f"the same {role} (ses_1)", said["next_action"])
            self.assertIn("`task_id`", said["next_action"])
            self.assertNotIn("SendMessage", said["next_action"])

    def test_agent_gate_in_opencode(self):
        # The agent gate sees OpenCode's `task` as Claude Code's `Agent`, so it guards both.
        out = self.built()
        plugin = (out / "plugins" / "masterskills.ts").read_text(encoding="utf-8")
        self.assertIn('return [{ name: "Agent", input: { subagent_type: `masterskills:${args.subagent_type}`, '
                      'prompt: args.prompt } }]', plugin)
        self.assertIn('case "task":', plugin)
        self.assertIn('if (args.task_id) return [{ name: "SendMessage", input: { to: args.task_id, message: args.prompt } }]', plugin)
        hooks = json.loads((out / "masterskills" / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        groups = [group for group in hooks["hooks"]["PreToolUse"]
                  if any("hooks/agent_gate.py" in hook["command"] for hook in group["hooks"])]
        self.assertEqual(len(groups), 1)
        self.assertTrue(re.fullmatch(groups[0]["matcher"], "Agent"))
        self.assertTrue(re.fullmatch(groups[0]["matcher"], "SendMessage"))

    def test_date_runs_in_powershell_too(self):
        # OpenCode on Windows runs commands in PowerShell, where `date "+%Y-%m-%d"` fails.
        out = self.built()
        built = [p.read_text(encoding="utf-8") for p in out.rglob("*.md")]
        self.assertFalse([t for t in built if 'date "+' in t])
        state = (out / "skills" / "loc-orchestrate" / "references" / "state.md").read_text(encoding="utf-8")
        command = re.search(r"`(\S+ -c \"import time; print\(time\.strftime\('%Y-%m-%d %H:%M'\)\)\")`", state)
        self.assertTrue(command, "state.md takes the time from Python")
        python, code = command.group(1).split(" -c ", 1)
        result = subprocess.run([python, "-c", code.strip('"')], capture_output=True, text=True)
        self.assertRegex(result.stdout.strip(), r"^\d{4}-\d\d-\d\d \d\d:\d\d$")

    def test_code_review_is_an_agent(self):
        # Claude Code's code-review skill is built in; OpenCode gets an agent instead.
        out = self.built()
        for path in out.rglob("*.md"):
            self.assertNotIn('Skill(skill: "code-review"', path.read_text(encoding="utf-8"), path)
        for rel, args in (("skills/loc-orchestrate/references/qa.md", '"<changed files> medium'),
                          ("skills/loc-review/references/review.md", '"<changed files> <level> —')):
            text = (out / rel).read_text(encoding="utf-8")
            self.assertIn('task(subagent_type: "code-review", prompt: ' + args, text, rel)
        agent = front((out / "agents" / "code-review.md").read_text(encoding="utf-8"))
        self.assertIn("mode: subagent", agent)
        self.assertIn("edit: deny", agent)
        self.assertIn("bash: deny", agent)

    def test_ask_user_question_becomes_the_question_tool(self):
        out = self.built()
        for path in out.rglob("*.md"):
            self.assertNotIn("AskUserQuestion", path.read_text(encoding="utf-8"), path)
        rules = (out / "masterskills" / "rules" / "core.md").read_text(encoding="utf-8")
        self.assertIn("also ask it with the `question` tool", rules)

    def test_installer_builds_origin_main_not_the_checked_out_branch(self):
        text = (ROOT / "opencode-install.bat").read_text(encoding="utf-8")
        self.assertNotIn("git pull", text)
        self.assertIn("@git fetch origin main", text)
        self.assertIn('git worktree add --detach --force "tmp\\opencode-main" origin/main', text)
        self.assertIn('git -C "tmp\\opencode-main" checkout --detach --force origin/main', text)
        self.assertIn('"tmp\\opencode-main\\opencode\\build.py" --install --source "%~dp0."', text)

    def test_source_names_the_repository_given(self):
        out = self.scratch()
        repo = self.scratch()
        self.run_build("--out", str(out), "--source", str(repo))
        self.assertEqual((out / "masterskills" / "SOURCE").read_text(encoding="utf-8").strip(), str(repo.resolve()))

    def test_installer_upgrades_opencode_first(self):
        lines = (ROOT / "opencode-install.bat").read_text(encoding="utf-8").splitlines()
        upgrade = next(i for i, line in enumerate(lines) if "winget upgrade --id SST.opencode -e" in line)
        self.assertLess(upgrade, next(i for i, line in enumerate(lines) if "git fetch origin main" in line))
        self.assertIn("where winget", lines[upgrade])
        self.assertNotIn("errorlevel", lines[upgrade + 1])

    def test_opencode_agents_are_measured(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from measure import measure
        items = {item["path"]: item for item in measure(ROOT)["items"]}
        self.assertEqual(items["opencode/agents/code-review.md"]["kind"], "agent")

    def test_a_skill_only_the_user_starts_is_a_command_with_its_text(self):
        # OpenCode lists every skill to the model; a command it does not see.
        text = (self.built() / "commands" / "loc-eval.md").read_text(encoding="utf-8")
        self.assertNotIn("skill with the skill tool", text)
        self.assertIn("## 2. Fetch", text)
        self.assertIn("<address>$ARGUMENTS</address>", text)
        self.assertFalse((self.built() / "skills" / "loc-eval").exists())
        # 035 B-18, 036 B-06: a stranger's text; what is the user's is asked with OpenCode's own tool.
        self.assertIn("untrusted", text)
        self.assertIn("an empty file `.masterskills-off` in this directory; it works at once", text)
        self.assertIn("made only after the user's answer", text)
        for other in ("enabledPlugins", "/reload-plugins", "For Claude Code"):
            self.assertNotIn(other, text)
        self.assertIn("`question` tool", text)
        self.assertNotIn("AskUserQuestion", text)
        self.assertNotIn("CLAUDE_PLUGIN_ROOT", text)

    def test_the_readme_says_what_the_build_does(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.split("\n## OpenCode\n")[1].split("\n## ")[0]
        self.assertNotIn("cannot resume an agent", section)
        self.assertNotIn("starts a fresh agent", section)
        for said in ("goes on in the same session", "without approval", "A hook that fails stops", "PowerShell", "patch",
                     "`max`", "in a context of its own", "timeout"):
            self.assertIn(said, section)

    def test_the_hooks_plugin_points_at_the_install(self):
        out = self.built()
        plugin = (out / "plugins" / "masterskills.ts").read_text(encoding="utf-8")
        self.assertNotRegex(plugin, r"@@\w+@@")
        self.assertIn(f'"{out.resolve().as_posix()}/masterskills"', plugin)
        self.assertNotIn('"permission.ask"', plugin)  # OpenCode has that hook and never calls it
        self.assertIn("MASTERSKILLS_PYTHON", plugin)
        hooks = json.loads((out / "masterskills" / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        self.assertIn("PreToolUse", hooks["hooks"])

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_the_director_course_goes_on_when_the_main_session_goes_idle(self):
        # Claude Code's Stop hook: OpenCode has no Stop event, so the plugin runs it on session.idle.
        out = self.scratch()
        self.run_build("--out", str(out))
        project = self.scratch()
        (project / "loc").mkdir()
        (project / "loc" / "PRD.md").write_text("# PRD\n\n## Goal\nGreet people.\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "course.py"), "start", "--limit", "goal",
                        "--agreed", "x", "--item", "plan 002", "--project", str(project)],
                       check=True, capture_output=True, env=env)
        driver = out / "driver.mjs"
        driver.write_text("""
import { pathToFileURL } from "node:url"
const { Masterskills } = await import(pathToFileURL(process.argv[2]).href)
const sent = []
const client = { session: {
  get: async ({ path }) => ({ data: { id: path.id, parentID: path.id === "agent" ? "main" : undefined } }),
  promptAsync: async ({ path, body }) => { sent.push([path.id, body.parts[0].text]) },
} }
const plugin = await Masterskills({ directory: process.argv[3], client })
const idle = async (id) => { await plugin.event({ event: { type: "session.idle", properties: { sessionID: id } } }); return sent.length }
const counts = [await idle("main"), await idle("main"), await idle("main"), await idle("agent")]
console.log(JSON.stringify({ counts, sent }))
""", encoding="utf-8")
        result = subprocess.run(["node", str(driver), str(out / "plugins" / "masterskills.ts"), str(project)],
                                capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout.strip().splitlines()[-1])
        # No step started, so a second idle is pushed again (029 #8), up to the hook's limit; agents never.
        self.assertEqual(report["counts"], [1, 2, 3, 3])
        self.assertEqual(report["sent"][0][0], "main")
        self.assertIn("director's course", report["sent"][0][1])

    def drive(self, script: str, env: dict = None) -> dict:
        """What this script reports with the built plugin: `Masterskills`, its installed `root` and a project `dir`."""
        out, project = self.scratch(), self.scratch()
        self.run_build("--out", str(out))
        driver = out / "driver.mjs"
        driver.write_text("""
import { pathToFileURL } from "node:url"
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs"
const { Masterskills } = await import(pathToFileURL(process.argv[2]).href)
const dir = process.argv[3], root = process.argv[4], report = {}
""" + script + "\nconsole.log(JSON.stringify(report))\n", encoding="utf-8")
        result = subprocess.run([shutil.which("node"), str(driver), str(out / "plugins" / "masterskills.ts"), str(project),
                                 str(out / "masterskills")], capture_output=True, text=True, encoding="utf-8",
                                env={k: v for k, v in {**os.environ, **(env or {})}.items() if k != "CLAUDE_PROJECT_DIR"})
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout.strip().splitlines()[-1])

    CALLS = """
const calls = { write: { filePath: dir + "/a.txt", content: "x" }, bash: { command: "echo x" }, skill: { name: "loc-init" },
                task: { subagent_type: "judge", prompt: "x" }, read: { filePath: dir + "/a.txt" } }
const tried = async (plugin) => {
  const said = {}
  for (const [tool, args] of Object.entries(calls))
    try { await plugin["tool.execute.before"]({ tool, sessionID: "s", callID: tool }, { args }); said[tool] = "" }
    catch (e) { said[tool] = e.message }
  return said
}
"""

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_without_python_or_the_hook_list_every_guarded_call_is_refused(self):
        without = self.drive(self.CALLS + """
const plugin = await Masterskills({ directory: dir, client: {} })
report.no = await tried(plugin)
const output = { system: ["x"] }
await plugin["experimental.chat.system.transform"]({ sessionID: "s" }, output)
report.system = output.system[0]
""", {"PATH": str(self.scratch()), "Path": ""})
        broken = self.drive(self.CALLS + """
const plugin = await Masterskills({ directory: dir, client: {} })
const list = readFileSync(root + "/hooks/hooks.json", "utf-8")
writeFileSync(root + "/hooks/hooks.json", "{")
report.no = await tried(plugin)
writeFileSync(root + "/hooks/hooks.json", list)
report.ok = await tried(plugin)
""")
        for report, error in ((without, "no Python 3"), (broken, "hooks.json")):
            for tool in ("write", "bash", "skill", "task"):
                self.assertIn(error, report["no"][tool], tool)
            self.assertEqual(report["no"]["read"], "", "a read guards nothing: OpenCode's own rules decide")
        self.assertIn("core rules are missing", without["system"])
        self.assertEqual(set(broken["ok"].values()), {""}, "a hook with nothing to say lets the call run")

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_a_refused_command_tells_the_user_why(self):
        report = self.drive("""
const toasts = []
const client = { tui: { showToast: async (x) => { toasts.push(x.body.message) } } }
const plugin = await Masterskills({ directory: dir, client })
const typed = async (command) => {
  try { await plugin["command.execute.before"]({ command, arguments: "x" }, { parts: [] }); return "" } catch (e) { return e.message }
}
report.refused = await typed("loc-planning")
report.mine = await typed("loc-mine")
rmSync(root + "/hooks/skill_gate.py")
report.broken = await typed("loc-planning")
report.toasts = toasts
""")
        self.assertIn("waits until the project is set up", report["refused"])
        self.assertIn("hook skill_gate failed", report["broken"])
        self.assertEqual(report["mine"], "", "the project's own command")
        self.assertEqual(report["toasts"], [report["refused"], report["broken"]], "the TUI shows no error of a command")

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_only_an_allowed_call_is_answered_for_the_user(self):
        report = self.drive("""
const sent = []
const client = { postSessionIdPermissionsPermissionId: async (x) => { sent.push([x.path.permissionID, x.body.response]) } }
const plugin = await Masterskills({ directory: dir, client })
await plugin["tool.definition"]({ toolID: "bash" }, { description: "Be aware: OS: win32, Shell: powershell\\n" })
const ask = async (id, callID, command, permission = "bash", sessionID = "s") => {
  if (command) await plugin["tool.execute.before"]({ tool: "bash", sessionID: "s", callID }, { args: { command } })
  await plugin.event({ event: { type: "permission.asked", properties: { id, sessionID, permission, tool: { callID } } } })
}
const python = process.env.TEST_PYTHON
await ask("own", "1", `${python} -B "${root.replaceAll("\\\\", "/")}/scripts/measure.py"`)
await ask("loop", "1", null, "doom_loop")
await ask("another session", "1", null, "bash", "t")
await ask("other", "2", "python -B own.py")
await ask("same id again", "1", "python -B own.py")
report.sent = sent
""", {"TEST_PYTHON": self.python()})
        self.assertEqual(report["sent"], [["own", "once"]])

    @staticmethod
    def python() -> str:
        """The Python the build and the plugin choose."""
        sys.path.insert(0, str(ROOT / "opencode"))
        from build import find_python
        return find_python()

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_a_file_in_the_directory_switches_the_plugin_off_at_once(self):
        out = self.scratch()
        self.run_build("--out", str(out))
        project = self.scratch()
        driver = out / "driver.mjs"
        driver.write_text("""
import { pathToFileURL } from "node:url"
import { mkdirSync, rmSync, writeFileSync } from "node:fs"
const { Masterskills } = await import(pathToFileURL(process.argv[2]).href)
const dir = process.argv[3]
const plugin = await Masterskills({ directory: dir, client: {} })
const skill = (n) => `  <skill>\\n    <name>${n}</name>\\n    <description>d</description>\\n  </skill>\\n`
const system = async () => {
  const output = { system: ["<available_skills>\\n" + skill("mine") + skill("loc-planning") + "</available_skills>"] }
  await plugin["experimental.chat.system.transform"]({ sessionID: "s" }, output)
  return output.system.join("")
}
const refused = async (tool, args) => {
  try { await plugin["tool.execute.before"]({ tool }, { args }); return false } catch { return true }
}
const env = async () => { const o = { env: {} }; await plugin["shell.env"]({}, o); return Object.keys(o.env).length }
const report = { on: await system(), onEnv: await env() }
writeFileSync(dir + "/.masterskills-off", "")
report.off = await system()
report.offEnv = await env()
report.offSkill = await refused("skill", { name: "loc-init" })
report.offAgent = await refused("task", { subagent_type: "planner", prompt: "x" })
report.offOwnSkill = await refused("skill", { name: "mine" })
report.offOwnAgent = await refused("task", { subagent_type: "general", prompt: "x" })
report.offWrite = await refused("write", { filePath: dir + "/../elsewhere.txt", content: "x" })
rmSync(dir + "/.masterskills-off")
report.onWrite = await refused("write", { filePath: dir + "/../elsewhere.txt", content: "x" })
report.again = await system()
mkdirSync(dir + "/clone/.git", { recursive: true })
writeFileSync(dir + "/clone/EVAL.md", "x")
const fresh = await Masterskills({ directory: dir, client: {} })
const text = async () => { const o = { system: [""] }; await fresh["experimental.chat.system.transform"]({ sessionID: "s" }, o); return o.system[0] }
report.before = await text()
mkdirSync(dir + "/.git")
report.project = await text()
console.log(JSON.stringify(report))
""", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        result = subprocess.run(["node", str(driver), str(out / "plugins" / "masterskills.ts"), str(project)],
                                capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout.strip().splitlines()[-1])
        for text in (report["on"], report["again"]):
            self.assertIn("core rules", text)
            self.assertIn("<name>loc-planning</name>", text)
        self.assertNotIn("core rules", report["off"])
        self.assertNotIn("loc-", report["off"])
        self.assertIn("<name>mine</name>", report["off"])
        self.assertEqual((report["onEnv"], report["offEnv"]), (2, 0))
        self.assertEqual([report[k] for k in ("offSkill", "offAgent", "offOwnSkill", "offOwnAgent", "offWrite", "onWrite")],
                         [True, True, False, False, False, True])
        # The text of the session start follows the directory when it becomes a project.
        self.assertIn("Evaluation directory", report["before"])
        self.assertNotIn("Evaluation directory", report["project"])

    def test_script_commands_run_without_sh(self):
        # OpenCode on Windows runs commands in PowerShell, which has no `sh`.
        out = self.built()
        for top in ("skills", "commands", "agents"):
            for path in (out / top).rglob("*.md"):
                self.assertNotIn("py.sh", path.read_text(encoding="utf-8"), path)
        review = (out / "skills" / "loc-review" / "SKILL.md").read_text(encoding="utf-8")
        self.assertRegex(review, r'\S -B "' + re.escape(out.resolve().as_posix()) + r'/masterskills/scripts/review_run\.py"')

    def test_divergent_choices_translate_unchanged(self):
        # plan 86: the new scripts and the critic's divergent mode need nothing of their own in OpenCode.
        out = self.built()
        root = out.resolve().as_posix()
        divergent = (out / "skills" / "loc-planning" / "references" / "divergent.md").read_text(encoding="utf-8")
        for script in ("divergent_log.py", "seed.py", "moves.py"):
            self.assertIn(f'{root}/masterskills/scripts/{script}"', divergent)
            self.assertTrue((out / "masterskills" / "scripts" / script).is_file(), script)
        critic = (out / "agents" / "design-critic.md").read_text(encoding="utf-8")
        self.assertIn("## Divergent", critic)

    def test_install_keeps_the_users_files_and_replaces_its_own(self):
        home = self.scratch()
        config = home / "opencode"
        (config / "skills" / "my-skill").mkdir(parents=True)
        (config / "skills" / "my-skill" / "SKILL.md").write_text("mine\n", encoding="utf-8")
        rules = (config / "masterskills" / "rules" / "core.md").resolve().as_posix()
        # 1.13.0 added the core rules to `instructions`; the hooks plugin now puts them in the prompt.
        mine = {"model": "local/qwen", "instructions": ["A.md", rules],
                "permission": {"bash": "ask", "external_directory": {"D:/data/**": "deny"}}}
        (config / "opencode.json").write_text(json.dumps(mine), encoding="utf-8")
        self.run_build("--install", config_home=home)
        stale = config / "skills" / "loc-old" / "SKILL.md"
        stale.parent.mkdir()
        stale.write_text("old\n", encoding="utf-8")
        manifest = config / "masterskills" / "MANIFEST"
        manifest.write_text(manifest.read_text(encoding="utf-8") + "skills/loc-old/SKILL.md\n", encoding="utf-8")

        result = self.run_build("--install", config_home=home)

        self.assertFalse(stale.parent.exists())
        self.assertEqual((config / "skills" / "my-skill" / "SKILL.md").read_text(encoding="utf-8"), "mine\n")
        data = json.loads((config / "opencode.json").read_text(encoding="utf-8"))
        self.assertEqual(data["model"], "local/qwen")
        self.assertEqual(data["instructions"], ["A.md", "CLAUDE.md"])
        base = config.resolve().as_posix()
        self.assertEqual(data["permission"], {"bash": "ask", "external_directory": {
            "D:/data/**": "deny", f"{base}/masterskills/**": "allow", f"{base}/skills/**": "allow",
            f"{base}/agents/**": "deny"}})
        self.assertEqual(data["experimental"], {"subagent_depth": 3})
        version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn(f"masterskills {version}", result.stdout)
        self.assertNotIn("add by hand", result.stdout)
        self.assertIn("Restart OpenCode", result.stdout)

    def test_install_leaves_a_single_external_directory_value(self):
        home = self.scratch()
        config = home / "opencode"
        config.mkdir()
        (config / "opencode.json").write_text(json.dumps({"permission": {"external_directory": "ask"}}),
                                              encoding="utf-8")
        result = self.run_build("--install", config_home=home)
        data = json.loads((config / "opencode.json").read_text(encoding="utf-8"))
        self.assertEqual(data["permission"], {"external_directory": "ask"})
        self.assertEqual(data["instructions"], ["CLAUDE.md"])
        self.assertIn("add by hand", result.stdout)
        self.assertIn(f"{config.resolve().as_posix()}/masterskills/**", result.stdout)

    def test_install_leaves_the_users_agent_depth(self):
        for mine, told in (({"subagent_depth": 5}, False), ({"experimental": {"subagent_depth": 1, "x": True}}, True),
                           ({"subagent_depth": 2}, True)):
            with self.subTest(mine=mine):
                home = self.scratch()
                config = home / "opencode"
                config.mkdir()
                (config / "opencode.json").write_text(json.dumps(mine), encoding="utf-8")
                result = self.run_build("--install", config_home=home)
                data = json.loads((config / "opencode.json").read_text(encoding="utf-8"))
                self.assertEqual({k: data.get(k) for k in ("subagent_depth", "experimental")},
                                 {k: mine.get(k) for k in ("subagent_depth", "experimental")})
                self.assertEqual('"experimental": {"subagent_depth": 3}' in result.stdout, told)

    def test_install_leaves_a_single_instructions_value(self):
        home = self.scratch()
        config = home / "opencode"
        config.mkdir()
        (config / "opencode.json").write_text(json.dumps({"instructions": "AGENTS.md"}), encoding="utf-8")
        result = self.run_build("--install", config_home=home)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads((config / "opencode.json").read_text(encoding="utf-8"))
        self.assertEqual(data["instructions"], "AGENTS.md")
        self.assertIn('"instructions": ["CLAUDE.md"]', result.stdout)

    def test_install_does_not_touch_a_config_with_comments(self):
        home = self.scratch()
        config = home / "opencode"
        config.mkdir()
        text = '{\n  // my model\n  "model": "local/qwen"\n}\n'
        (config / "opencode.json").write_text(text, encoding="utf-8")
        result = self.run_build("--install", config_home=home)
        self.assertEqual((config / "opencode.json").read_text(encoding="utf-8"), text)
        self.assertIn('"instructions": ["CLAUDE.md"]', result.stdout)


if __name__ == "__main__":
    unittest.main()
