"""End-to-end: the hooks run inside a real OpenCode, driven by a local stand-in model.

Nothing leaves the machine: the model is tests/fake_model.py on 127.0.0.1, which
answers each prompt with scripted tool calls. All OpenCode state, its configuration
included, lives in `C:/BC/tmp/masterskills/opencode/e2e/`. Skipped without `opencode`.
"""

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also when run as tests.test_opencode_e2e
from fake_model import FakeModel  # noqa: E402
from test_agent_gate import CLAUDE, FORMAT, PRD  # noqa: E402
from test_hooks import VALID_STATE  # noqa: E402
from test_qa_state import FINDINGS, PLAN  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
E2E = Path("C:/BC/tmp/masterskills/opencode/e2e").resolve()  # as OpenCode names it, also behind a junction
OPENCODE = shutil.which("opencode")
ATTRIBUTION = "Co-authored-by: " + "Claude <noreply@anthropic.com>"


def remove(path: Path):
    """rmtree that also removes git's read-only object files on Windows."""
    def writable(func, name, _):
        os.chmod(name, stat.S_IWRITE)
        func(name)
    if path.exists():
        shutil.rmtree(path, onerror=writable)


def alive(pid: int) -> bool:
    if os.name == "nt":
        listed = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in listed.stdout
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def text_of(message: dict) -> str:
    content = message.get("content")
    return content if isinstance(content, str) else "".join(part.get("text", "") for part in content or [])


def first_user(messages: list) -> str:
    return next((text_of(m) for m in messages if m.get("role") == "user"), "")


def last_answer(messages: list) -> str:
    return text_of([m for m in messages if m.get("role") == "tool"][-1])


def bash(command: str, **extra) -> tuple:
    return "bash", {"command": command, "description": "run", **extra}


def task(agent: str, prompt: str, **extra) -> tuple:
    return "task", {"subagent_type": agent, "description": agent, "prompt": prompt, **extra}


def session_id(answer: str) -> str:
    """The id OpenCode's `task` tool gives with its result."""
    return re.search(r"ses_\w+", answer).group(0)


def built_call(text: str, tool: str) -> tuple:
    """(tool, arguments) of the first call of this tool written in a built text."""
    call = re.search(rf"\b{tool}\(((?:\w+: \"[^\"]*\"(?:, )?)+)\)", text)
    return tool, ({"description": "run"} if tool == "task" else {}) | dict(re.findall(r'(\w+): "([^"]*)"', call.group(1)))


@unittest.skipUnless(OPENCODE, "opencode is not on PATH")
class OpenCodeCase(unittest.TestCase):
    """One OpenCode with the plugin installed into its own configuration; no test of its own."""

    @classmethod
    def setUpClass(cls):
        cls.model = FakeModel()
        cls.env = dict(os.environ, OPENCODE_DISABLE_CLAUDE_CODE="1")
        for kind in ("config", "data", "cache", "state"):
            cls.env[f"XDG_{kind.upper()}_HOME"] = str(E2E / kind)
        cls.config = E2E / "config" / "opencode"
        remove(cls.config)
        cls.config.mkdir(parents=True)
        provider = {"npm": "@ai-sdk/openai-compatible", "name": "fake",
                    "options": {"baseURL": f"http://127.0.0.1:{cls.model.port}/v1", "apiKey": "none"},
                    # OpenCode gives a model called `gpt-…` the tool `apply_patch` in place of `write` and `edit`.
                    "models": {name: {"name": name, "tool_call": True} for name in ("fake", "gpt-5-fake")}}
        cls.shells = {"the system's own": {k: v for k, v in cls.env.items() if k not in ("SHELL", "MSYSTEM")}}
        if os.name == "nt" and shutil.which("git"):  # the system's own is PowerShell there
            cls.shells["Git Bash"] = {**cls.env, "SHELL": str(Path(shutil.which("git")).parents[1] / "bin" / "bash.exe")}
        (cls.config / "opencode.json").write_text(json.dumps(
            {"model": "fake/fake", "autoupdate": False, "share": "disabled", "provider": {"fake": provider}}))
        subprocess.run([sys.executable, "-B", str(ROOT / "opencode" / "build.py"), "--install"],
                       env=cls.env, check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.model.close()

    def setUp(self):
        self.project = E2E / "project"
        remove(self.project)
        self.project.mkdir(parents=True)
        for command in (["init", "-q"], ["config", "user.name", "Test"], ["config", "user.email", "test@example.com"]):
            subprocess.run(["git", "-C", str(self.project), *command], check=True)

    def opencode(self, prompt: str, *options: str, env: dict = None) -> subprocess.CompletedProcess:
        """`opencode run` with the prompt in the test project."""
        result = subprocess.run([OPENCODE, "run", prompt, *options, "--dir", str(self.project)], env=env or self.env,
                                capture_output=True, text=True, encoding="utf-8", timeout=300, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        return result

    def play(self, script: dict, prompt: str, *options: str, env: dict = None, auto: bool = True) -> subprocess.CompletedProcess:
        """A run in which every conversation follows its script; `answers` then finds what the tools answered."""
        self.model.requests.clear()
        self.model.log.clear()
        self.model.tool_call = None
        self.model.script = script
        self.addCleanup(self.model.script.clear)
        return self.opencode(prompt, *options, *(("--auto",) if auto else ()), env=env)

    def conversation(self, marker: str) -> list:
        """The longest message list the model got in the conversation whose first user message holds the marker."""
        found = [r["messages"] for r in self.model.requests if r.get("tools") and marker in first_user(r["messages"])]
        self.assertTrue(found, f"no conversation {marker}: {self.model.log}")
        return max(found, key=len)

    def answers(self, marker: str) -> list:
        """What the tools of that conversation answered, in order."""
        return [text_of(m) for m in self.conversation(marker) if m.get("role") == "tool"]

    def built(self, rel: str) -> str:
        return (self.config / rel).read_text(encoding="utf-8")

    def set_up_project(self, **files: str):
        """A project the plugin accepts, plus these files."""
        for rel, text in {"loc/VERSION": f"{FORMAT}\n", "loc/PRD.md": PRD, "CLAUDE.md": CLAUDE, **files}.items():
            path = self.project / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        (self.project / "loc" / "inbox").mkdir(exist_ok=True)

    def run_tool(self, tool: str, args: dict) -> str:
        """One OpenCode session in which the model calls `tool`; the result the model got back."""
        self.model.requests.clear()
        self.model.tool_call = (tool, args)
        result = subprocess.run([OPENCODE, "run", "go", "--auto", "--dir", str(self.project)], env=self.env,
                                capture_output=True, text=True, encoding="utf-8", timeout=180,
                                stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        answers = [m for m in self.model.requests[-1]["messages"] if m.get("role") == "tool"]
        self.assertEqual(len(answers), 1, "the model's tool call never ran")
        content = answers[0]["content"]
        return content if isinstance(content, str) else json.dumps(content)


class OpenCodeHooksTest(OpenCodeCase):
    def commits(self) -> int:
        log = subprocess.run(["git", "-C", str(self.project), "rev-list", "--all", "--count"],
                             capture_output=True, text=True)
        return int(log.stdout.strip() or 0)

    def test_write_outside_the_project_is_refused(self):
        target = E2E / "outside.txt"
        target.unlink(missing_ok=True)
        answer = self.run_tool("write", {"filePath": target.as_posix(), "content": "x"})
        self.assertIn("files are written only inside the project", answer)
        self.assertFalse(target.exists())
        answer = self.run_tool("write", {"filePath": (self.project / "inside.txt").as_posix(), "content": "x"})
        self.assertTrue((self.project / "inside.txt").exists(), answer)

    def test_state_file_is_checked_after_a_write(self):
        state = (self.project / "loc" / "state" / "007.json").as_posix()
        answer = self.run_tool("write", {"filePath": state, "content": "{\"plan\": 1}}"})
        self.assertIn("not valid JSON", answer)
        answer = self.run_tool("write", {"filePath": (self.project / "notes.json").as_posix(), "content": "{"})
        self.assertNotIn("not valid JSON", answer)

    def test_commit_with_ai_attribution_is_refused(self):
        answer = self.run_tool("bash", {"command": f'git commit --allow-empty -m x -m "{ATTRIBUTION}"',
                                        "description": "commit"})
        self.assertIn("a commit never mentions AI", answer)
        self.assertEqual(self.commits(), 0)
        self.run_tool("bash", {"command": "git commit --allow-empty -m x", "description": "commit"})
        self.assertEqual(self.commits(), 1)

    def test_core_rules_are_in_the_system_prompt_once(self):
        self.run_tool("bash", {"command": "echo hi", "description": "echo"})
        for request in self.model.requests:
            messages = [m for m in request["messages"] if m.get("role") == "system"]
            self.assertEqual(len(messages), 1, "strict chat templates accept one system message")
            system = json.dumps(messages, ensure_ascii=False)
            self.assertEqual(system.count("masterskills — core rules"), 1)

    def test_claude_md_is_read_next_to_agents_md(self):
        (self.project / "AGENTS.md").write_text("# Agents\nAGENTS-MARKER\n", encoding="utf-8")
        (self.project / "CLAUDE.md").write_text("# Project\nCLAUDE-MARKER\n", encoding="utf-8")
        self.run_tool("bash", {"command": "echo hi", "description": "echo"})
        system = json.dumps([m for m in self.model.requests[-1]["messages"] if m.get("role") == "system"])
        self.assertEqual(system.count("CLAUDE-MARKER"), 1)

    def test_loc_init_sets_up_the_project(self):
        skill = (self.config / "skills" / "loc-init" / "SKILL.md").read_text(encoding="utf-8")
        command = re.search(r"```sh\n(.+?init_project.+?)\n```", skill).group(1).replace("<dir>", self.project.as_posix())
        answer = self.run_tool("bash", {"command": command, "description": "loc-init"})
        # 024 B-11: a new project starts with its brainstorm, nothing else.
        self.assertTrue(list((self.project / "loc" / "inbox").glob("*-U-brainstorm-project.md")), answer)
        self.assertFalse((self.project / "CLAUDE.md").exists(), answer)

    def test_skills_are_slash_commands(self):
        self.model.requests.clear()
        self.model.tool_call = None
        result = subprocess.run([OPENCODE, "run", "--command", "loc-init", "ARG-MARKER", "--auto", "--dir",
                                 str(self.project)], env=self.env, capture_output=True, text=True,
                                encoding="utf-8", timeout=180, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        prompt = json.dumps([m for m in self.model.requests[-1]["messages"] if m.get("role") == "user"])
        self.assertIn("Load the `loc-init` skill", prompt)
        self.assertIn("ARG-MARKER", prompt)

    def test_agents_start_agents_down_to_the_judge_of_qa(self):
        # The session starts the orchestrator, it starts `qa`, and `qa` its judge: three levels.
        (self.project / "loc" / "inbox").mkdir(parents=True)
        (self.project / "loc" / "VERSION").write_text(f"{FORMAT}\n", encoding="utf-8")
        (self.project / "loc" / "PRD.md").write_text(PRD, encoding="utf-8")
        (self.project / "CLAUDE.md").write_text(CLAUDE, encoding="utf-8")

        def start(agent: str, prompt: str) -> tuple:
            return "task", {"subagent_type": agent, "description": agent, "prompt": prompt}

        self.model.requests.clear()
        self.model.chain = {"LEVEL-0": start("orchestrator", "LEVEL-1"), "LEVEL-1": start("qa", "LEVEL-2"),
                            "LEVEL-2": start("judge", "LEVEL-3")}
        self.addCleanup(self.model.chain.clear)
        result = subprocess.run([OPENCODE, "run", "LEVEL-0", "--auto", "--dir", str(self.project)], env=self.env,
                                capture_output=True, text=True, encoding="utf-8", timeout=180, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        answers = [m["content"] for r in self.model.requests for m in r["messages"] if m.get("role") == "tool"]
        started = {level for level in range(4) for r in self.model.requests
                   if f"LEVEL-{level}" in json.dumps([m for m in r["messages"] if m.get("role") == "user"])}
        self.assertEqual(started, {0, 1, 2, 3}, answers)

    def test_shell_commands_see_the_plugin_root(self):
        for shell, env in self.shells.items():
            powershell = os.name == "nt" and shell != "Git Bash"
            with self.subTest(shell=shell):
                self.play({"ROOT-RUN": [bash("echo ROOT=$env:CLAUDE_PLUGIN_ROOT" if powershell else "echo ROOT=$CLAUDE_PLUGIN_ROOT"),
                                        "ok"]}, "ROOT-RUN", env=env)
                self.assertIn(f"ROOT={(self.config / 'masterskills').resolve().as_posix()}", self.answers("ROOT-RUN")[0].splitlines())


class OpenCodeWorkflowTest(OpenCodeCase):
    """035 B-20: what the generated texts say really happens in OpenCode."""

    def command(self, rel: str, holds: str, **values: str) -> str:
        """The command of a built text that holds these words, its placeholders filled."""
        text = self.built(rel)
        command = next(c for c in re.findall(r"`([^`\n]+)`|^(\S+ -B .+)$", text, re.M) for c in c if holds in c)
        for name, value in values.items():
            command = command.replace(f"<{name}>", value)
        return command

    def test_qa_is_its_own_agent_and_blind_until_its_tests_are_saved(self):
        self.set_up_project(**{
            "loc/inbox/007-plan-1-easy-x.md": PLAN, "app.py": "def greet(name, lang):\n    return name\n",
            "loc/state/007.json": json.dumps({"plan": "loc/inbox/007-plan-1-easy-x.md", "phase": "qa", "milestones": [],
                                              "gates": {"review": {"rounds": 1, "passed": True,
                                                                   "findings": "loc/state/007-findings.md"}}}),
            ".claude/skills/qa-look/SKILL.md": "---\nname: qa-look\ndescription: the look\n---\nLOOK-SKILL\n"})
        qa_tool, qa_args = built_call(self.built("skills/loc-orchestrate/references/qa.md").split("## 5. loc-qa")[1], "task")
        self.assertEqual(qa_args["subagent_type"], "qa")
        prompt = qa_args["prompt"].replace("<NNN>", "007")
        self.assertIn("read its `SKILL.md` and follow it", self.built("skills/loc-qa/SKILL.md"))  # Claude Code's skills off
        read = self.command("skills/loc-qa/SKILL.md", "qa_state.py\" read", NNN="007")
        saved = self.command("skills/loc-qa/SKILL.md", "qa_state.py\" saved --plan <NNN> --tests", NNN="007")
        saved = re.sub(r"<file>.*", "tests/test_greet.py", saved)
        self.play({
            "BUILD-007": [
                ("write", {"filePath": (self.project / "loc/state/007-findings.md").as_posix(), "content": FINDINGS}),
                (qa_tool, {**qa_args, "prompt": prompt}), "Status: done\nEnd of report."],
            "START-007": [("skill", {"name": "loc-orchestrate"}), task("orchestrator", "BUILD-007"), "ok"],
            "plan 007": [
                ("skill", {"name": "loc-qa"}),
                bash(read),
                bash(self.command("skills/loc-qa/SKILL.md", "qa_state.py\" plan", NNN="007")),
                ("write", {"filePath": (self.project / "tests/test_greet.py").as_posix(), "content": "assert True\n"}),
                bash(saved), bash(read), ("skill", {"name": "qa-look"}), "APPROVED\nRounds: 1\nEnd of report."],
        }, "START-007", env={**{k: v for k, v in self.env.items() if not k.startswith("OPENCODE_DISABLE_CLAUDE_CODE")},
                             "OPENCODE_DISABLE_CLAUDE_CODE_PROMPT": "1"})  # as a user's: project skills in .claude/skills/
        messages = self.conversation("plan 007")
        self.assertEqual(first_user(messages).strip(), prompt, "QA is given only the plan's number")
        self.assertNotIn("finding", first_user(messages).lower())
        answers = self.answers("plan 007")
        self.assertIn("# loc-qa", answers[0])
        self.assertIn("the independent tests are not saved yet", answers[1])
        for early in answers[:5]:
            self.assertNotIn("SECRET", early)
        self.assertIn("AC-01", answers[2])
        self.assertIn("SECRET finding", answers[5], answers[3:5])
        self.assertIn("LOOK-SKILL", answers[6])
        state = json.loads((self.project / "loc/state/007.json").read_text(encoding="utf-8"))
        self.assertEqual(state["independent_tests_saved"]["tests"], ["tests/test_greet.py"])
        self.assertGreaterEqual(state["first_reads"]["loc/state/007-findings.md"], state["independent_tests_saved"]["at"])
        self.assertIn("APPROVED", self.answers("BUILD-007")[1])
        self.assertNotIn("LOOK-SKILL", json.dumps(self.conversation("BUILD-007")), "QA ran in the orchestrator's context")

    def test_the_skills_a_skill_calls_are_loaded(self):
        self.set_up_project()
        calls = [built_call(self.built(rel), "skill") for rel in ("skills/loc-debug/references/debug.md",
                                                                  "skills/loc-init/references/frame.md")]
        self.assertEqual([args for _, args in calls], [{"name": "loc-journal"}, {"name": "loc-init"}])
        self.play({"INTERNAL": [*calls, ("skill", {"name": "loc-planning"}), ("skill", {"name": "loc-orchestrate"}), "ok"]},
                  "INTERNAL")
        for name, answer in zip(("loc-journal", "loc-init", "loc-planning", "loc-orchestrate"), self.answers("INTERNAL")):
            self.assertIn(f"# {name}", answer)

    def test_a_lost_report_comes_back_from_the_same_agent_on_the_sixth_try(self):
        self.set_up_project()
        script = f'{sys.executable if " " not in sys.executable else "python"} -B "{(self.config / "masterskills").resolve().as_posix()}/scripts/lost_report.py"'.replace("\\", "/")
        store = '--store loc/tmp/run.md --task "weigh the findings"'
        judge = []  # the id of the judge, from its first answer

        def ask(messages):
            return task("judge", "Your report was lost: the whole report again.", task_id=judge[0])

        def report(messages):
            answer = last_answer(messages)
            judge.append(session_id(answer))
            body = re.search(r"<task_result>\s*(.*?)\s*</task_result>", answer, re.S).group(1)
            (self.project / "loc/tmp").mkdir(exist_ok=True)
            (self.project / "loc/tmp/answer.txt").write_text(body, encoding="utf-8")
            return bash(f"{script} report {store} --role judge --agent {judge[0]} --report loc/tmp/answer.txt")

        steps = [task("judge", "JUDGE-IT"), report]
        for attempt in range(1, 7):
            if attempt > 3:
                steps += [task("architect", f"TRIAGE-{attempt}"), bash(f'{script} ruling {store} --continue "answer shorter"')]
            steps += [ask, report]
        lost = "Findings: 2\n1. only one"
        self.play({"MAIN-RUN": steps + ["ok"], "JUDGE-IT": [lost] * 6 + ["Findings: 2\n1. one\n2. two\nEnd of report."],
                   "TRIAGE-": ["continue: answer shorter\nEnd of report."]}, "MAIN-RUN")
        said = [json.loads(a[a.index("{"):a.rindex("}") + 1])["next"] for a in self.answers("MAIN-RUN") if '"next"' in a]
        self.assertEqual(said, ["retry_same"] * 3 + ["assess", "retry_same"] * 3 + ["done"], self.answers("MAIN-RUN"))
        self.assertEqual(len(judge), 7)
        self.assertEqual(len(set(judge)), 1, "a lost report never gets a replacement")
        self.assertEqual(sum(m["role"] == "user" for m in self.conversation("JUDGE-IT")), 7)

    def test_an_agent_that_is_gone_is_an_error_not_a_silent_replacement(self):
        self.set_up_project()
        self.play({"GONE-RUN": [task("judge", "NEW-JUDGE", task_id="ses_gone000000000000000000000"), "ok"],
                   "NEW-JUDGE": ["End of report."]}, "GONE-RUN")
        self.assertIn("is gone", self.answers("GONE-RUN")[0])
        self.assertNotIn("NEW-JUDGE", [entry[0] for entry in self.model.log])

    def test_a_command_over_its_deadline_dies_with_its_children(self):
        late = self.project / "late.txt"
        pids = self.project / "pids.txt"
        child = f"import time; time.sleep(9); open({late.as_posix()!r}, 'w').write('late')"
        (self.project / "slow.py").write_text(
            "import os, subprocess, sys, time\n"
            f'child = subprocess.Popen([sys.executable, "-B", "-c", {child!r}])\n'
            f"open({pids.as_posix()!r}, 'w').write(f'{{os.getpid()}} {{child.pid}}')\ntime.sleep(60)\n", encoding="utf-8")
        for shell, env in self.shells.items():
            with self.subTest(shell=shell):
                pids.unlink(missing_ok=True)
                self.play({"SLOW-RUN": [bash("python -B slow.py", timeout=4000), lambda _: time.sleep(8) or "ok"]},
                          "SLOW-RUN", env=env)
                self.assertIn("terminated command after exceeding timeout", self.answers("SLOW-RUN")[0])
                self.assertFalse(late.exists(), "a process went on after the deadline")
                for pid in pids.read_text().split():
                    self.assertFalse(alive(int(pid)), pid)


class OpenCodePermissionTest(OpenCodeCase):
    """035 B-21: the plugin's own commands need no approval, and a hook that fails stops what it guards."""

    def script(self, name: str, given: str = "") -> str:
        python = re.search(r"(\w+) -B ", self.built("skills/loc-orchestrate/SKILL.md")).group(1)
        return f'{python} -B "{(self.config / "masterskills").resolve().as_posix()}/scripts/{name}.py" {given}'.strip()

    def break_hook(self, name: str, text: str = None):
        """The installed hook with this program, or gone; it is back after the test, or when the answer is called."""
        path = self.config / "masterskills" / "hooks" / f"{name}.py"
        whole = path.read_bytes()

        def repair():
            path.write_bytes(whole)
        self.addCleanup(repair)
        if text is None:
            path.unlink()
        else:
            path.write_text(text, encoding="utf-8")
        return repair

    def ask_for_every_command(self):
        (self.project / "opencode.json").write_text(json.dumps({"permission": {"bash": "ask"}}), encoding="utf-8")

    def refused(self, *run: str) -> str:
        """What `opencode run` says when it refuses to start; the model is never asked."""
        self.model.requests.clear()
        self.model.tool_call = None
        result = subprocess.run([OPENCODE, "run", *run, "--auto", "--dir", str(self.project)], env=self.env, timeout=180,
                                capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
        self.assertEqual([r for r in self.model.requests if r.get("tools")], [], "the model was asked")
        return result.stdout + result.stderr

    def test_only_the_plugins_exact_commands_run_without_approval(self):
        self.ask_for_every_command()
        (self.project / "loc/inbox").mkdir(parents=True)
        (self.project / "own.py").write_text("open('own.txt', 'w').write('x')\n", encoding="utf-8")
        date = re.search(r"`(\w+ -c \"import time; [^`]+)`", "".join(
            p.read_text(encoding="utf-8") for p in (self.config / "skills").rglob("*.md"))).group(1)
        for shell, env in self.shells.items():
            with self.subTest(shell=shell):
                new = self.script("next_number", '--type deferred --slug "a b" --title "T" --source "x" --by "y"')
                # `opencode run` still prints that it was asked; the plugin's answer comes before its refusal.
                self.play({"OWN-RUN": [bash(new), bash(date), "ok"]}, "OWN-RUN", env=env, auto=False)
                made = list((self.project / "loc/inbox").glob("*-deferred-a-b.md"))
                self.assertEqual(len(made), 1, self.answers("OWN-RUN"))
                made[0].unlink()
                self.assertRegex(self.answers("OWN-RUN")[1], r"\d{4}-\d\d-\d\d")
                for command in ("python -B own.py", f"{new}; python -B own.py", f"{new} \\; python -B own.py"):
                    result = self.play({"OWN-RUN": [bash(command), "ok"]}, "OWN-RUN", env=env, auto=False)
                    self.assertIn("permission requested", result.stdout + result.stderr, command)
                    self.assertFalse((self.project / "own.txt").exists(), command)
                    self.assertEqual(list((self.project / "loc/inbox").glob("*.md")), [], command)

    def test_a_hook_that_fails_stops_what_it_guards(self):
        self.set_up_project()
        self.break_hook("write_guard")
        self.break_hook("skill_gate", "print('{not json')\n")
        self.break_hook("agent_gate", "import time\ntime.sleep(30)\n")
        self.play({"BROKEN": [("write", {"filePath": (self.project / "a.txt").as_posix(), "content": "x"}),
                              bash("echo x > b.txt"), ("skill", {"name": "loc-journal"}), task("judge", "JUDGE-IT"), "ok"]},
                  "BROKEN")
        answers = self.answers("BROKEN")
        for answer, name, error in zip(answers, ("write_guard", "write_guard", "skill_gate", "agent_gate"),
                                       ("exit code 2", "exit code 2", "not JSON", "no answer within 10 s")):
            self.assertIn(f"hook {name} failed", answer)
            self.assertIn(error, answer)
            self.assertIn("nothing was run", answer)
        self.assertEqual([p.name for p in self.project.glob("*.txt")], [])
        self.assertNotIn("# loc-journal", answers[2])
        self.assertFalse([r for r in self.model.requests if r.get("tools") and "JUDGE-IT" == first_user(r["messages"])])

    def test_a_failing_commit_guard_stops_the_commit(self):
        self.break_hook("commit_guard", "import sys\nsys.exit('no module')\n")
        answer = self.run_tool("bash", {"command": "git commit --allow-empty -m x", "description": "commit"})
        self.assertIn("hook commit_guard failed", answer)
        self.assertIn("no module", answer)
        log = subprocess.run(["git", "-C", str(self.project), "rev-list", "--all", "--count"], capture_output=True, text=True)
        self.assertEqual(log.stdout.strip(), "0")

    def test_a_state_file_nobody_checked_stops_the_next_step(self):
        repair = self.break_hook("state_check", "import sys\nsys.exit(3)\n")
        state = (self.project / "loc/state/007.json").as_posix()

        def step(name, before=lambda: None):
            return lambda _: before() or bash(f"echo x > {name}.txt")
        self.play({"STATE-RUN": [("write", {"filePath": state, "content": "{bad"}), step("one"), step("two", repair),
                                 ("write", {"filePath": state, "content": json.dumps(VALID_STATE)}), step("three"), "ok"]},
                  "STATE-RUN")
        answers = self.answers("STATE-RUN")
        self.assertIn("hook state_check failed", answers[0])
        self.assertIn("not checked", answers[0])
        self.assertIn("not checked", answers[1])
        self.assertIn("not valid JSON", answers[2])
        self.assertNotIn("not valid JSON", answers[3])
        self.assertEqual([p.name for p in self.project.glob("*.txt")], ["three.txt"], answers)

    def test_a_typed_skill_is_gated_before_the_model_is_asked(self):
        for run in (("/loc-planning the export",), ("--command", "loc-planning", "the export")):
            self.assertIn("waits until the project is set up", self.refused(*run), run)
        self.set_up_project()
        for run in (("/loc-qa plan 007",), ("--command", "loc-qa", "plan 007")):
            self.assertIn("runs only within `loc-orchestrate`", self.refused(*run), run)
        result = self.play({"/loc-journal": ["ok"]}, "/loc-journal")  # an allowed one goes on
        self.assertTrue(self.conversation("/loc-journal"), result.stderr)

    def test_texts_of_the_hooks_name_opencodes_commands_and_leave_the_projects_words(self):
        said = "why /masterskills:loc-x, AskUserQuestion and ${CLAUDE_PLUGIN_ROOT}"
        self.set_up_project(**{"loc/VERSION": "3\n", "loc/inbox/001-deferred-a.md": f"# 001 — {said}\n\n**Type:** deferred\n"})
        self.play({"TEXT-RUN": [task("orchestrator", "loc/inbox/007-plan-x.md"), "ok"]}, "TEXT-RUN")
        system = text_of(self.conversation("TEXT-RUN")[0])
        self.assertEqual(system.count(said), 1)
        ours = system.replace(said, "") + self.answers("TEXT-RUN")[0]
        for word in ("/masterskills:", "AskUserQuestion", "${CLAUDE_PLUGIN_ROOT}"):
            self.assertNotIn(word, ours)
        self.assertIn("/loc-init", system)
        self.assertIn("/loc-init", self.answers("TEXT-RUN")[0])

    def test_off_covers_the_command_only_skill_and_spares_the_projects_own(self):
        (self.project / ".masterskills-off").write_text("", encoding="utf-8")
        for run in (("--command", "loc-eval", "http://127.0.0.1/x.git"), ("/loc-eval http://127.0.0.1/x.git",),
                    ("--command", "loc-journal", "x")):
            self.assertIn("is not available in this directory", self.refused(*run), run)
        self.assertEqual({p.name for p in self.project.iterdir()}, {".git", ".masterskills-off"})
        own = self.project / ".opencode/commands/mine.md"
        own.parent.mkdir(parents=True)
        own.write_text("---\ndescription: mine\n---\nOWN-COMMAND $ARGUMENTS\n", encoding="utf-8")
        self.play({"OWN-COMMAND": ["ok"]}, "x", "--command", "mine")
        self.assertIn("OWN-COMMAND x", first_user(self.conversation("OWN-COMMAND")))


class OpenCodeGuardTest(OpenCodeCase):
    """035 B-22: the write guard sees what the shell and the patch really do, and code-review knows its deepest level."""

    USERS = "# App\n\n## Commands\n- Tests: x\n\n## Mine\n> **READ-ONLY FOR AI.**\n- six rounds\n\n## Limits\n- a\n"

    def setUp(self):
        super().setUp()
        self.outside = E2E / "outside.txt"
        self.outside.unlink(missing_ok=True)
        self.addCleanup(self.outside.unlink, missing_ok=True)

    @unittest.skipUnless(os.name == "nt", "PowerShell is OpenCode's own shell only on Windows")
    def test_powershell_writers_stay_inside_the_project(self):
        out = self.outside.as_posix()
        commands = [f"'x' | sc {out}", f"'x' | ac -Path {out}", f"ni {out}", f"Set-Content -Path '{out}' -Value x", f"'x' > {out}"]
        self.play({"PS-RUN": [*map(bash, commands), bash("'x' | sc inside.txt"), "ok"]}, "PS-RUN",
                  env=self.shells["the system's own"])
        answers = self.answers("PS-RUN")
        for command, answer in zip(commands, answers):
            self.assertIn("files are written only inside the project", answer, command)
        self.assertFalse(self.outside.exists())
        self.assertTrue((self.project / "inside.txt").exists(), answers)

    def test_a_patch_is_judged_by_what_it_changes(self):
        users = self.project / "CLAUDE.md"
        users.write_bytes(self.USERS.replace("\n", "\r\n").encode())
        (self.project / "AGENTS.md").write_text(self.USERS, encoding="utf-8")

        def patch(*lines):
            return "apply_patch", {"patchText": "\n".join(("*** Begin Patch", *lines, "*** End Patch"))}
        refused = [patch("*** Update File: CLAUDE.md", "@@ ## Mine", " > **READ-ONLY FOR AI.**", "-- six rounds", "+- three rounds"),
                   patch("*** Update File: AGENTS.md", "@@", "-  - six rounds  ", "+- three rounds"),
                   patch("*** Delete File: AGENTS.md"),
                   patch("*** Update File: AGENTS.md", "*** Move to: OLD.md", "@@", " - Tests: x"),
                   patch("*** Add File: AGENTS.md", "+# App")]
        outside = [patch(f"*** Add File: {self.outside.as_posix()}", "+x"),
                   patch("*** Update File: AGENTS.md", f"*** Move to: {self.outside.as_posix()}", "@@", " - Tests: x")]
        safe = patch("*** Update File: CLAUDE.md", "@@ ## Commands", "-- Tests: x", "+- Tests: y", "*** Add File: new.txt", "+x")
        before = users.read_bytes()

        def safe_now(_):
            self.assertEqual(users.read_bytes(), before)
            return safe
        self.play({"PATCH-RUN": [*refused, *outside, safe_now, "ok"]}, "PATCH-RUN", "--model", "fake/gpt-5-fake")
        answers = self.answers("PATCH-RUN")
        for answer in answers[:5]:
            self.assertIn("READ-ONLY FOR AI", answer)
        for answer in answers[5:7]:
            self.assertRegex(answer, "only inside the project|READ-ONLY FOR AI")
        self.assertIn("only inside the project", answers[5])
        self.assertFalse(self.outside.exists())
        self.assertFalse((self.project / "OLD.md").exists())
        self.assertEqual((self.project / "AGENTS.md").read_text(encoding="utf-8"), self.USERS)
        self.assertEqual(users.read_text(encoding="utf-8"), self.USERS.replace("Tests: x", "Tests: y"), answers[7])
        self.assertTrue((self.project / "new.txt").exists())

    def test_an_edit_that_only_nearly_matches_does_not_slip_by(self):
        users = self.project / "CLAUDE.md"
        users.write_text(self.USERS, encoding="utf-8")
        path = users.as_posix()
        self.play({"EDIT-RUN": [("read", {"filePath": path}),
                                ("edit", {"filePath": path, "oldString": "  - six rounds", "newString": "  - three"}),
                                ("edit", {"filePath": path, "oldString": "- Tests: x", "newString": "- Tests: y"}), "ok"]}, "EDIT-RUN")
        self.assertIn("READ-ONLY FOR AI", self.answers("EDIT-RUN")[1])
        self.assertEqual(users.read_text(encoding="utf-8"), self.USERS.replace("Tests: x", "Tests: y"))

    def test_code_review_works_at_max(self):
        path = self.project / "app.py"
        path.write_text("def half(n):\n    return n / 0  # REVIEW-ME\n", encoding="utf-8")
        report = "Findings: 1\n## Findings\n1. `app.py:2` — high — divides by zero — Fix: / 2\nEnd of report."
        self.play({"REVIEW-RUN": [task("code-review", f"{path.as_posix()} max"), "ok"],
                   f"{path.as_posix()} max": [("read", {"filePath": path.as_posix()}), report]}, "REVIEW-RUN")
        review = self.conversation(f"{path.as_posix()} max")
        self.assertRegex(text_of(review[0]), r"- `max`: .+")
        self.assertIn("REVIEW-ME", last_answer(review))
        self.assertIn("Findings: 1", self.answers("REVIEW-RUN")[0])
        self.assertIn("End of report.", self.answers("REVIEW-RUN")[0])


if __name__ == "__main__":
    unittest.main()
