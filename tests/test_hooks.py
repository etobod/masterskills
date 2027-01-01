"""Tests for the plugin's hooks: each hook runs as Claude Code runs it, JSON on stdin."""

import hashlib
import json
import os
import subprocess
import shutil
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from migrate import FORMAT  # noqa: E402  the current loc/ format
# Scratch projects stay inside the repository (nothing is written outside it), in an ignored directory.
sys.path.insert(0, str(ROOT / "tests"))
from test_scripts import SCRATCH, needs_shell, scratch_dir  # noqa: E402
PY_SH = f'sh "{ROOT.as_posix()}/scripts/py.sh"'


def run_hook(name: str, data: dict, env: dict = None) -> dict:
    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / "hooks" / name)],
        input=json.dumps(data), capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, **(env or {})}, check=True,
    )
    return json.loads(result.stdout) if result.stdout.strip() else {}


def decision(output: dict) -> str:
    return output.get("hookSpecificOutput", {}).get("permissionDecision", "")


class PluginCommandsTest(unittest.TestCase):
    def check(self, command: str) -> str:
        return decision(run_hook("plugin_commands.py", {"tool_name": "Bash", "tool_input": {"command": command}}))

    def test_allows_the_skills_commands(self):
        for command in (
            f"{PY_SH} scripts/next_number.py --type question --slug \"a b\" --title \"T\" --source \"x\"",
            f"{PY_SH} scripts/mutate.py backup app.py",
            f"{PY_SH} scripts/director_work.py status --item \"plan 084\"",
            f"{PY_SH} scripts/director_work.py wait --quick 075",
            f"{PY_SH} scripts/director_work.py file-only --question 090 --item \"plan 084\"",
            f"{PY_SH} scripts/quick_debug.py block --quick 075 --question 090",
            f"{PY_SH} scripts/mutate.py restore",
            f"{PY_SH} scripts/test_baseline.py --plan 007",
            f"{PY_SH} scripts/ad_hoc_commit.py --message \"feat(export): add it\"",
            f"{PY_SH} scripts/leftover.py --plan loc/inbox/007-plan-x.md --part look --text \"the shadow\"",
            f"{PY_SH} scripts/diagram_keep.py --project . --slug save-entry --topic \"saving an entry\"",
            'date "+%Y-%m-%d %H:%M"',
            "mv loc/inbox/001-question-a.md loc/inbox/done/",
            "mv loc/inbox/001-question-a.md loc/inbox/done/001-question-a.md",
            "gh run list --branch main --limit 20 --json databaseId,workflowName,status,conclusion,url",
            "gh run list --branch feature/ci-check --limit 20 --json databaseId,workflowName,status,conclusion,url",
            "gh run view 24123456789 --log-failed",
            f"{PY_SH} scripts/leftover.py --ci-run 24123456789",
            "rm loc/state/plan-014.md",
            "rm loc/state/plan-csv-export.md",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.check(command), "allow")

    def test_leaves_everything_else_to_the_permission_rules(self):
        for command in (
            "mv inbox/001-question-a.md inbox/done/",
            "mv loc/inbox/001-a.md loc/inbox/done/ ; rm x",
            f"{PY_SH} scripts/next_number.py && rm x",
            f"{PY_SH} scripts/ad_hoc_commit.py --message \"feat: x\" && git push",
            'git commit -m "feat: x"',
            f"{PY_SH} scripts/next_number.py > out.txt",
            f"{PY_SH} scripts/$(whoami).py",
            f"{PY_SH} scripts/missing.py",
            "mv loc/inbox/../CLAUDE.md loc/inbox/done/",
            "mv loc/diagrams/tmp/save-entry.md loc/diagrams/",
            f"{PY_SH} scripts/diagram_keep.py --slug save-entry --topic \"x\" ; rm x",
            "mv loc/inbox/*.md loc/inbox/done/",
            "cd x && date +%Y",
            "sh other/py.sh scripts/next_number.py",
            "gh run list --branch main --limit 20 --json databaseId,workflowName,status,conclusion,url ; rm x",
            "gh run list --branch main --limit 20 --json databaseId,workflowName,status,conclusion,url,logs",
            "gh run list --branch -R --limit 20 --json databaseId,workflowName,status,conclusion,url",
            "gh run list --branch main --limit 20 --json workflowName,status,conclusion,url",
            "gh run rerun 123",
            "gh run view 123",
            "gh run view 123 --log",
            "gh run view main --log-failed",
            "gh run view 123 --log-failed --repo other/app",
            "gh run view 123 --log-failed ; rm x",
            "rm loc/state/016.json",
            "rm -rf loc/state/plan-014.md",
            "rm loc/state/plan-014.md loc/PRD.md",
            "rm loc/state/plan-../../x.md",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.check(command), "")

    def read(self, path: str) -> str:
        return decision(run_hook("plugin_commands.py", {"tool_name": "Read", "tool_input": {"file_path": path}}))

    def test_allows_reading_the_plugins_own_files(self):
        reference = ROOT / "skills" / "loc-planning" / "references" / "prd.md"
        for path in (str(reference), reference.as_posix(), "/" + reference.as_posix().replace(":", "", 1)):
            with self.subTest(path=path):
                self.assertEqual(self.read(path), "allow")

    def test_leaves_reads_outside_the_plugin_to_the_permission_rules(self):
        outside = Path(sys.executable).resolve()  # an existing file outside the plugin, nothing written
        paths = [str(outside), f"{ROOT.as_posix()}/skills/missing.md", str(ROOT.parent)]
        try:
            paths.append(f"{ROOT.as_posix()}/skills/{os.path.relpath(outside, ROOT / 'skills')}")
        except ValueError:  # another drive: no `..` path reaches it
            pass
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.read(path), "")

    def search(self, tool: str, tool_input: dict) -> str:
        return decision(run_hook("plugin_commands.py", {"tool_name": tool, "tool_input": tool_input}))

    def test_allows_listing_and_searching_inside_the_plugin(self):
        self.assertEqual(self.search("Glob", {"pattern": "templates/loc/*", "path": str(ROOT)}), "allow")
        self.assertEqual(self.search("Grep", {"pattern": "Criteria", "path": str(ROOT / "skills"),
                                              "glob": "*.md"}), "allow")

    def test_leaves_searches_that_leave_the_plugin_to_the_permission_rules(self):
        for tool, tool_input in (
            ("Glob", {"pattern": "*"}),
            ("Glob", {"pattern": "*", "path": str(ROOT.parent)}),
            ("Glob", {"pattern": "../*", "path": str(ROOT)}),
            ("Glob", {"pattern": "C:/Users/*", "path": str(ROOT)}),
            ("Grep", {"pattern": "x", "path": str(ROOT), "glob": "../**"}),
            ("Grep", {"pattern": "x", "path": f"{ROOT.as_posix()}/.."}),
        ):
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assertEqual(self.search(tool, tool_input), "")

    def test_allows_the_commands_opencode_is_given(self):  # 035 B-21
        root = ROOT.as_posix()

        def check(command, tool="PowerShell", python="python"):
            return decision(run_hook("plugin_commands.py", {"tool_name": tool, "tool_input": {"command": command}},
                                     {"MASTERSKILLS_PYTHON": python}))
        script = f'python -B "{root}/scripts/next_number.py"'
        for tool in ("Bash", "PowerShell"):
            for command in (f'{script} --type question --title "a b"', f"{script} --title 'it; is & (fine)'",
                            """python -c "import time; print(time.strftime('%Y-%m-%d %H:%M'))\"""",
                            "mv loc/inbox/001-question-a.md loc/inbox/done/"):
                with self.subTest(tool=tool, command=command):
                    self.assertEqual(check(command, tool), "allow")
            for command in ("python -B own.py", f"{script}; rm x", f"{script} > out.txt", f"{script} $(whoami)",
                            f'python -B "{root}/scripts/missing.py"', f'python -B "{root}/hooks/../../x/scripts/next_number.py"',
                            f'python -B "{ROOT.parent.as_posix()}/scripts/next_number.py"', f'python "{root}/scripts/next_number.py"',
                            f'python3 -B "{root}/scripts/next_number.py"', f'python -B -c "x" "{root}/scripts/next_number.py"',
                            """python -c "import time; print(time.strftime('%Y')); import os\"""",
                            f"{script} `whoami`", f'{script} "$env:X"'):
                with self.subTest(tool=tool, command=command):
                    self.assertEqual(check(command, tool), "")
        # In PowerShell a backslash hides nothing, and a curly quote ends a string.
        for command in (f"{script} \\; rm x", f'{script} "a\\"; rm x; "b"', f"{script} 'a\u2019; rm x; 'b'"):
            with self.subTest(command=command):
                self.assertEqual(check(command), "")
        self.assertEqual(check(f"{script} --title x", python=""), "", "Claude Code runs its scripts another way")

    def test_ignores_other_tools(self):
        out = run_hook("plugin_commands.py", {"tool_name": "PowerShell", "tool_input": {"command": "date +%Y"}})
        self.assertEqual(out, {})


class SharedHelpersTest(unittest.TestCase):
    """One command builder and one drive-path conversion: the copies had drifted apart."""

    def test_one_copy_of_each(self):
        for name in ("def script_command", "def command(", "def drive_path", r're.match(r"^/'):
            holders = [p.name for p in (ROOT / "hooks").glob("*.py") if name in p.read_text(encoding="utf-8")]
            self.assertLessEqual(len(holders), 1, (name, holders))

    @unittest.skipUnless(os.name == "nt", "drive paths exist only on Windows")
    def test_drive_path(self):
        sys.path.insert(0, str(ROOT / "hooks"))
        from plugin_commands import drive_path
        self.assertEqual(drive_path("/c/Users/x"), "c:/Users/x")
        self.assertEqual(drive_path("/c"), "c:/")
        self.assertEqual(drive_path("/cd/x"), "/cd/x")


@needs_shell("sh")
class PyShTest(unittest.TestCase):
    def test_leaves_no_bytecode_in_the_plugin(self):
        plugin = scratch_dir(self)
        (plugin / "scripts").mkdir()
        shutil.copy(ROOT / "scripts" / "py.sh", plugin / "scripts" / "py.sh")
        (plugin / "scripts" / "helper.py").write_text("VALUE = 'ok'\n", encoding="utf-8")
        (plugin / "scripts" / "main.py").write_text(
            "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).parent))\n"
            "from helper import VALUE\nprint(VALUE)\n", encoding="utf-8")
        result = subprocess.run(["sh", str(plugin / "scripts" / "py.sh"), "scripts/main.py"],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), "ok")
        self.assertEqual(list(plugin.rglob("__pycache__")), [])

    def candidate(self, folder: Path, name: str, works: bool) -> None:
        """A `name` on the PATH that writes down each start; one that works runs this Python."""
        folder.mkdir(parents=True, exist_ok=True)
        run = f'exec "{Path(sys.executable).as_posix()}" "$@"' if works else "exit 9"
        (folder / name).write_text(f'#!/bin/sh\necho {name} >> "{folder.as_posix()}/started"\n{run}\n', encoding="utf-8", newline="\n")
        (folder / name).chmod(0o755)

    def start(self, *folders: Path) -> subprocess.CompletedProcess:
        script = scratch_dir(self) / "main.py"
        script.write_text("print('ran')\n", encoding="utf-8")
        path = os.pathsep.join([str(folder) for folder in folders] + [str(Path(shutil.which("dirname")).parent)])
        return subprocess.run([shutil.which("sh"), str(ROOT / "scripts" / "py.sh"), script.as_posix()],
                              env={**os.environ, "PATH": path}, capture_output=True, text=True)

    def test_the_store_python_is_started_only_when_there_is_no_other(self):
        """The Microsoft Store stub can take most of a minute to answer, longer than a hook may run."""
        folder = scratch_dir(self)
        store, real = folder / "Microsoft" / "WindowsApps", folder / "real"
        self.candidate(store, "python3", works=False)
        self.candidate(real, "python", works=True)
        result = self.start(store, real)
        self.assertEqual(result.stdout.strip(), "ran", result.stderr)
        self.assertFalse((store / "started").exists(), "the stub was started")
        # A Python installed from the Store lives in the same place, and may be the only one.
        self.candidate(store, "python3", works=True)
        result = self.start(store)
        self.assertEqual(result.stdout.strip(), "ran", result.stderr)


class AfterPushTest(unittest.TestCase):
    def project(self, workflow: bool, state: bool = False) -> Path:
        project = scratch_dir(self)
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=project, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
                        "-m", "init"], cwd=project, check=True)
        if workflow:
            (project / ".github" / "workflows").mkdir(parents=True)
            (project / ".github" / "workflows" / "ci.yml").write_text("on: push\n", encoding="utf-8")
        if state:
            (project / "loc" / "state").mkdir(parents=True)
            (project / "loc" / "inbox").mkdir()
        return project

    def sha(self, project: Path) -> str:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=project, capture_output=True, text=True,
                              check=True).stdout.strip()

    def context(self, project: Path, command: str, tool: str = "Bash") -> str:
        out = run_hook("after_push.py", {"tool_name": tool, "tool_input": {"command": command},
                                         "cwd": str(project)}, {"CLAUDE_PROJECT_DIR": str(project)})
        return out.get("hookSpecificOutput", {}).get("additionalContext", "")

    def test_push_asks_for_one_ci_check_of_the_pushed_commit(self):
        # 029 #9: the branch alone could take an older run for this push.
        project = self.project(True)
        text = self.context(project, "git push origin main")
        self.assertIn(f"gh run list --branch main --commit {self.sha(project)} --limit 20 "
                      "--json databaseId,workflowName,status,conclusion,url", text)
        # PRD 2.8: the log is compared first; a failure an open file already has makes no `stuck` file.
        self.assertIn('scripts/leftover.py --ci-run <databaseId>`', text)
        self.assertNotIn("--type stuck", text)
        self.assertIn("`file` is null: every failure is already known", text)
        self.assertFalse((project / "loc").exists(), "no loc/state/: no file is made")

    def test_a_push_from_powershell_is_checked_too(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PostToolUse"]
        matcher = next(entry["matcher"] for entry in hooks
                       if any("after_push.py" in hook["command"] for hook in entry["hooks"]))
        self.assertIn("PowerShell", matcher.split("|"))
        self.assertIn("gh run list", self.context(self.project(True), "git push", "PowerShell"))

    def test_the_check_is_recorded_until_a_final_result(self):
        project = self.project(True, state=True)
        text = self.context(project, "git push")
        recorded = json.loads((project / "loc" / "state" / "ci-check.json").read_text(encoding="utf-8"))
        self.assertEqual(recorded, {"branch": "main", "sha": self.sha(project)})
        self.assertIn("rm loc/state/ci-check.json", text)
        out = run_hook("session_start.py", {"cwd": str(project)}, {"CLAUDE_PROJECT_DIR": str(project)})
        start = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn(f"--commit {self.sha(project)}", start)
        self.assertNotIn("ci-check.json`", start.split("## CI after push")[0], "not a plan's state")
        queue = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "plan_queue.py"), "--project",
                                str(project)], capture_output=True, text=True)
        self.assertNotIn("ci-check", queue.stdout + queue.stderr)
        # A push that never gets a run is not asked about for ever.
        check = project / "loc" / "state" / "ci-check.json"
        os.utime(check, (time.time() - 25 * 3600,) * 2)
        out = run_hook("session_start.py", {"cwd": str(project)}, {"CLAUDE_PROJECT_DIR": str(project)})
        self.assertNotIn("## CI after push", out["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(check.exists())

    def test_every_workflow_of_the_commit_counts(self):
        text = self.context(self.project(True, state=True), "git push")
        self.assertIn("one run per workflow; read them all", text)
        self.assertIn("`failure`, `timed_out` or `startup_failure`", text)
        self.assertIn("Every run `completed`, whatever its conclusion", text)

    def test_the_check_commands_run_without_a_prompt(self):
        project = self.project(True, state=True)
        for line in self.context(project, "git push").splitlines():
            if line.startswith("gh run list"):
                command = line
        self.assertEqual(decision(run_hook("plugin_commands.py", {"tool_name": "Bash", "tool_input": {
            "command": command}})), "allow")
        self.assertEqual(decision(run_hook("plugin_commands.py", {"tool_name": "Bash", "tool_input": {
            "command": "rm loc/state/ci-check.json"}})), "allow")

    def test_push_without_workflows_adds_nothing(self):
        self.assertEqual(self.context(self.project(False), "git push"), "")

    def test_other_commands_add_nothing(self):
        project = self.project(True)
        for command in ("git status", "git push && rm x", "echo git push"):
            with self.subTest(command=command):
                self.assertEqual(self.context(project, command), "")
        self.assertEqual(self.context(project, "git push", "Write"), "")


VALID_STATE = {
    "plan": "loc/inbox/007-plan-x.md", "mode": "subagent", "milestone": 1, "phase": "implement",
    "milestones": [{"id": "M1", "status": "in_progress", "start": "abc1234", "end": None}],
    "gates": {}, "deviations": [], "next_action": "Implement M1.", "updated": "2026-10-17 12:00",
}


class SkillGateTest(unittest.TestCase):
    """024 B-12: before a new project is set up (no loc/PRD.md) only loc-init and loc-brainstorm run."""

    def gate(self, data: dict, prd: bool = False) -> dict:
        project = scratch_dir(self)
        if prd:
            (project / "loc").mkdir()
            (project / "loc" / "PRD.md").write_text("# PRD\n", encoding="utf-8")
        return run_hook("skill_gate.py", {"cwd": str(project), **data}, {"CLAUDE_PROJECT_DIR": str(project)})

    def skill(self, name: str, prd: bool = False) -> dict:
        return self.gate({"hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": name}}, prd)

    def test_a_new_project_runs_only_init_and_brainstorm(self):
        out = self.skill("masterskills:loc-planning")
        self.assertEqual(decision(out), "deny")
        self.assertIn("loc-brainstorm", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertEqual(decision(self.skill("loc-orchestrate")), "deny")
        for name in ("masterskills:loc-init", "masterskills:loc-brainstorm", "masterskills:loc-eval", "other:loc-planning", "code-review"):
            with self.subTest(name=name):
                self.assertEqual(self.skill(name), {})

    def test_the_refusal_names_the_directory_and_a_project_inside(self):
        project = scratch_dir(self)
        data = {"cwd": str(project), "hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": "loc-planning"}}

        def reason() -> str:
            out = run_hook("skill_gate.py", data, {"CLAUDE_PROJECT_DIR": str(project)})
            self.assertEqual(decision(out), "deny")
            return out["hookSpecificOutput"]["permissionDecisionReason"]

        self.assertIn(project.as_posix(), reason())
        self.assertIn("loc/PRD.md", reason())
        self.assertNotIn("subdirectory", reason())
        (project / "app" / "loc").mkdir(parents=True)
        (project / "app" / "loc" / "PRD.md").write_text("# PRD\n", encoding="utf-8")
        self.assertIn("subdirectory `app`", reason())

    def test_a_set_up_project_runs_every_skill(self):
        self.assertEqual(self.skill("masterskills:loc-planning", prd=True), {})

    def test_a_typed_command_is_blocked_too(self):
        out = self.gate({"hook_event_name": "UserPromptSubmit", "prompt": "/masterskills:loc-qa 003"})
        self.assertEqual(out.get("decision"), "block")
        self.assertEqual(self.gate({"hook_event_name": "UserPromptSubmit", "prompt": "/loc-init a diary app"}), {})
        self.assertEqual(self.gate({"hook_event_name": "UserPromptSubmit", "prompt": "what does loc-qa do?"}), {})


class StateCheckTest(unittest.TestCase):
    def context(self, rel: str, text: str, tool: str = "Write") -> str:
        project = scratch_dir(self)
        path = project / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        out = run_hook("state_check.py", {"tool_name": tool, "tool_input": {"file_path": str(path)},
                                          "cwd": str(project)}, {"CLAUDE_PROJECT_DIR": str(project)})
        return out.get("hookSpecificOutput", {}).get("additionalContext", "")

    def test_broken_json_is_reported(self):
        text = self.context("loc/state/007.json", json.dumps(VALID_STATE) + ',\n  "deviations": []\n}')
        self.assertIn("loc/state/007.json", text)
        self.assertIn("not valid JSON", text)
        self.assertIn("Fix the file", text)

    def test_valid_state_adds_nothing(self):
        self.assertEqual(self.context("loc/state/007.json", json.dumps(VALID_STATE), "Edit"), "")

    def test_problems_are_listed(self):
        text = self.context("loc/state/007.json", json.dumps({**VALID_STATE, "phase": "coding"}))
        self.assertIn("phase: expected one of", text)
        self.assertIn("Fix the file", text)

    def test_other_files_add_nothing(self):
        for rel in ("loc/state/notes.md", "src/007.json", "loc/state/007/state.json"):
            with self.subTest(rel=rel):
                self.assertEqual(self.context(rel, "{"), "")

    def test_hook_is_registered(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        groups = [g for g in hooks["PostToolUse"] if any("state_check.py" in h["command"] for h in g["hooks"])]
        self.assertEqual([g["matcher"] for g in groups], ["Write|Edit"])
        state = (ROOT / "skills" / "loc-orchestrate" / "references" / "state.md").read_text(encoding="utf-8")
        self.assertNotIn("then validate", state)
        self.assertIn("A hook checks it after every write", state)


class WriteGuardTest(unittest.TestCase):
    def setUp(self):
        self.project = str(scratch_dir(self))

    def check(self, tool: str, tool_input: dict) -> dict:
        return run_hook("write_guard.py", {"tool_name": tool, "tool_input": tool_input, "cwd": self.project},
                        {"CLAUDE_PROJECT_DIR": self.project})

    def test_denies_writes_outside_the_project_and_points_to_loc(self):
        out = self.check("Write", {"file_path": str(Path.home() / ".claude" / "plans" / "a.md")})
        self.assertEqual(decision(out), "deny")
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("loc/PATTERNS.md", reason)
        self.assertIn("loc/tmp/", reason)

    def test_powershell_aliases_of_writers_are_checked(self):
        outside = (Path.home() / "notes.txt").as_posix()
        for command in (f"'x' | sc {outside}", f"'x' | ac -Path {outside}", f"ni {outside}"):
            self.assertEqual(decision(self.check("PowerShell", {"command": command})), "deny", command)
        inside = (Path(self.project) / "loc" / "tmp" / "a.txt").as_posix()
        self.assertEqual(self.check("PowerShell", {"command": f"'x' | sc {inside}"}), {})

    def test_a_read_only_section_of_the_user_is_never_changed(self):
        path = Path(self.project) / "CLAUDE.md"
        text = "# App\n\n## Commands\n- Tests: x\n\n## Mine\n> **READ-ONLY FOR AI.**\n### Rounds\n```sh\n# six\n```\n- six\n\n## Limits\n- a\n"
        path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))

        def edit(old, new, **more):
            return decision(self.check("Edit", {"file_path": str(path), "old_string": old, "new_string": new, **more}))
        out = self.check("Edit", {"file_path": str(path), "old_string": "- six", "new_string": "- three"})
        self.assertEqual(decision(out), "deny")
        self.assertIn("## Mine", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertEqual(edit("six", "three", replace_all=True), "deny")
        self.assertEqual(edit("> **READ-ONLY FOR AI.**\n", ""), "deny")
        self.assertFalse(edit("- Tests: x", "- Tests: y"))
        self.assertFalse(edit("- a\n", "- a\n- b\n"))

        def write(content):
            return decision(self.check("Write", {"file_path": str(path), "content": content}))
        self.assertEqual(write(text.replace("- six", "- six rounds")), "deny")
        self.assertEqual(write("# App\n"), "deny")
        self.assertFalse(write(text.replace("- a", "- b")))

    def test_allows_writes_inside_the_project(self):
        self.assertEqual(self.check("Write", {"file_path": str(Path(self.project) / "loc" / "tmp" / "a.txt")}), {})

    def test_every_way_a_shell_writes_outside_is_seen(self):  # PRD 2.4
        for command in ("echo x | tee -a ../notes.txt", 'echo x > "$HOME/notes.txt"', "echo x >> ../notes.txt"):
            with self.subTest(command=command):
                self.assertEqual(decision(self.check("Bash", {"command": command})), "deny")
        self.assertEqual(decision(self.check("Write", {"file_path": "../notes.txt"})), "deny")
        for command in ("echo x | tee -a notes.txt", "echo x > loc/tmp/notes.txt",
                        "cat > notes.md <<'EOF'\nrun `x > ../notes.txt`\nEOF\necho done"):  # a heredoc's text writes nothing
            with self.subTest(command=command):
                self.assertEqual(self.check("Bash", {"command": command}), {})

    def settings(self, name: str, text: str) -> None:
        path = Path(self.project) / ".claude" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_additional_directories_are_outside_the_project(self):  # PRD 2.4
        data = scratch_dir(self)
        self.settings("settings.json", json.dumps({"permissions": {"additionalDirectories": [str(data / "reports")]}}))
        self.settings("settings.local.json", json.dumps({"permissions": {"additionalDirectories": ["../shared"]}}))
        for tool, args in (("Write", {"file_path": str(data / "reports" / "r.md")}),
                           ("Edit", {"file_path": str(Path(self.project).parent / "shared" / "a.md")}),
                           ("Bash", {"command": f'echo x > "{(data / "reports" / "b.md").as_posix()}"'}),
                           ("PowerShell", {"command": f'Set-Content -Path "{data / "reports" / "c.md"}" -Value x'})):
            with self.subTest(tool=tool):
                self.assertEqual(decision(self.check(tool, args)), "deny")
        self.assertEqual(self.check("Write", {"file_path": str(Path(self.project) / "a.md")}), {})

    def test_bad_settings_give_no_exceptions(self):
        data = scratch_dir(self)
        for text in ("{not json", json.dumps({"permissions": {"additionalDirectories": str(data)}})):
            self.settings("settings.json", text)
            self.assertEqual(decision(self.check("Write", {"file_path": str(data / "r.md")})), "deny", text)


class CommitGuardTest(unittest.TestCase):
    def check(self, command: str, tool: str = "Bash", cwd: str = "") -> str:
        return decision(run_hook("commit_guard.py", {"tool_name": tool, "tool_input": {"command": command}, "cwd": cwd}))

    def test_denies_attribution_markers(self):
        self.assertEqual(self.check('git commit -m "x\n\nCo-authored-by: Claude <noreply@anthropic.com>"'), "deny")
        self.assertEqual(self.check('git commit -m "x\n\nhttps://claude.ai/code/session_1"'), "deny")

    def test_denies_any_mention_of_ai_in_the_message(self):  # PRD 1.4.5
        for command in (
            'git commit -m "feat: add Claude API client"',
            "git add -A && git commit -am 'fix: AI generated fix'",
            'git -C sub commit --message="docs: written by an LLM"',
            'git commit -m "fix: x" -m "Co-authored-by: Ann <ann@example.com>"',
            'git commit -m "fix: x" --trailer "Co-authored-by: Ann <ann@example.com>"',
            'git commit -m "fix: x" --author "Claude <a@b>"',
            "git commit -m \"$(cat <<'EOF'\nfeat: x\n\nMade with ChatGPT.\nEOF\n)\"",
            "git commit -F - <<'EOF'\nfeat: it's from Anthropic\nEOF",
            "bash -c 'git commit -m \"feat: Claude did it\"'",
            'git commit -m"Fix by Claude"',
        ):
            with self.subTest(command=command):
                self.assertEqual(self.check(command), "deny")
        for command in ('git commit -m "feat: add Claude API client"',
                        "git commit -m @'\nfeat: it's x\n\nWritten by Claude\n'@"):
            with self.subTest(command=command):
                self.assertEqual(self.check(command, "PowerShell"), "deny")

    def test_denies_a_mention_in_the_message_file(self):
        folder = scratch_dir(self)
        (folder / "msg.txt").write_text("feat: x\n\nHelped by an AI model.\n", encoding="utf-8")
        (folder / "good.txt").write_text("feat: x\n\nKeeps the rows.\n", encoding="utf-8")
        for tool in ("Bash", "PowerShell"):
            for option in ("-F msg.txt", "--file=msg.txt", "--file msg.txt"):
                with self.subTest(tool=tool, option=option):
                    self.assertEqual(self.check(f"git commit {option}", tool, str(folder)), "deny")
            self.assertEqual(self.check("git commit -F good.txt", tool, str(folder)), "")

    def test_only_the_message_counts(self):
        for command in (
            'git commit -m "feat: add the export"',
            'git commit -m "feat: maintain the chain, email and detail"',
            'git add CLAUDE.md && git commit -m "docs: update CLAUDE.md"',
            'cd /c/work/claude && git commit -m "fix: x" && git log --grep AI',
            'git commit -m "chore: ignore .claude/settings.local.json"',
            "git commit -m \"$(cat <<'EOF'\nfeat: x\nEOF\n)\"",
            'git log --grep "commit by Claude"',
            'echo "never mention Claude in a git commit"',
            # A file being written is no commit, whatever it holds.
            "cat > notes.md <<'EOF'\ngit commit -m \"feat: written by Claude\"\nEOF",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.check(command), "")


class SessionStartTest(unittest.TestCase):
    def context(self, project: Path) -> str:
        out = run_hook("session_start.py", {"cwd": str(project)}, {"CLAUDE_PROJECT_DIR": str(project)})
        return out["hookSpecificOutput"]["additionalContext"]

    def test_lists_open_loc_inbox_files_and_commands(self):
        project = scratch_dir(self)
        (project / "loc" / "inbox" / "done").mkdir(parents=True)
        (project / "loc" / "inbox" / "001-question-a.md").write_text("# 001 — Pytanie A\n\n**Type:** question\n",
                                                                     encoding="utf-8")
        text = self.context(project)
        self.assertIn("loc/inbox/001-question-a.md", text)
        self.assertIn("mv loc/inbox/<file> loc/inbox/done/", text)

    def test_answered_question_and_user_files_are_work_for_a_consumer(self):
        project = scratch_dir(self)
        inbox = project / "loc" / "inbox"
        (inbox / "done").mkdir(parents=True)
        for number, kind in (("001", "question"), ("002", "user")):
            (inbox / f"{number}-{kind}-answered.md").write_text(
                f"# {number} — Answered\n\n## Resolution\nYes (2026-12-31)\n", encoding="utf-8")
        (inbox / "003-U-question-waiting.md").write_text(
            "# 003 — Waiting\n\n## Resolution\n<empty until answered>\n", encoding="utf-8")
        text = self.context(project)
        for name in ("001-question-answered.md", "002-user-answered.md"):
            line = next(line for line in text.splitlines() if name in line)
            self.assertIn("answered, work for a consumer", line)
            self.assertNotIn("waits for you", line)
        waiting = next(line for line in text.splitlines() if "003-U-question-waiting.md" in line)
        self.assertIn("waits for you", waiting)
        ownership = next(line for line in text.splitlines() if "inbox_owner.py" in line)
        self.assertIn("brainstorm/question/user", ownership)
        self.assertIn("--director", ownership)

    def test_an_unfinished_quick_and_its_answer_name_loc_debug(self):  # PRD 4.6.1, 4.6.6
        project = scratch_dir(self)
        inbox = project / "loc" / "inbox"
        (inbox / "done").mkdir(parents=True)
        (inbox / "031-quick-x.md").write_text("# 031 — X\n\n**Status:** open\n", encoding="utf-8")
        (inbox / "032-question-y.md").write_text("# 032 — Y\n\n**Source:** quick 031\n\n## Resolution\nYes\n", encoding="utf-8")
        lines = self.context(project).splitlines()
        for number in ("031-quick", "032-question"):
            line = next(line for line in lines if number in line)
            self.assertIn("/masterskills:loc-debug", line)
        self.assertIn("unfinished", next(line for line in lines if "031-quick" in line))

    def test_runs_on_a_resumed_session(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        matchers = [g["matcher"] for g in hooks["SessionStart"]
                    if any("session_start.py" in h["command"] for h in g["hooks"])]
        self.assertEqual(len(matchers), 1)
        self.assertEqual(set(matchers[0].split("|")), {"startup", "resume", "clear", "compact"})

    def test_names_the_installed_version_so_an_older_skill_text_is_replaced(self):
        project = scratch_dir(self)
        (project / "loc" / "inbox" / "done").mkdir(parents=True)
        version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        env = {"CLAUDE_PROJECT_DIR": str(project), "CLAUDE_PLUGIN_ROOT": "C:/cc/masterskills/9.9.9"}
        text = run_hook("session_start.py", {"cwd": str(project)}, env)["hookSpecificOutput"]["additionalContext"]
        self.assertIn(f"Installed: masterskills {version}, `C:/cc/masterskills/9.9.9`", text)
        self.assertIn("read `C:/cc/masterskills/9.9.9/skills/<name>/SKILL.md` and follow it instead", text)
        out = run_hook("session_start.py", {"cwd": str(project)}, {**env, "MASTERSKILLS_PYTHON": "python"})
        self.assertNotIn("## Plugin version", out["hookSpecificOutput"]["additionalContext"])

    def test_inbox_command_follows_the_python_of_opencode(self):
        project = scratch_dir(self)
        (project / "loc" / "inbox" / "done").mkdir(parents=True)
        env = {"CLAUDE_PROJECT_DIR": str(project), "CLAUDE_PLUGIN_ROOT": "C:/oc/masterskills"}
        out = run_hook("session_start.py", {"cwd": str(project)}, {**env, "MASTERSKILLS_PYTHON": "python"})
        self.assertIn('`python -B "C:/oc/masterskills/scripts/next_number.py" --type',
                      out["hookSpecificOutput"]["additionalContext"])
        out = run_hook("session_start.py", {"cwd": str(project)}, {**env, "MASTERSKILLS_PYTHON": ""})
        self.assertIn('`sh "C:/oc/masterskills/scripts/py.sh" scripts/next_number.py --type',
                      out["hookSpecificOutput"]["additionalContext"])

    def test_session_start_puts_a_missing_frame_first(self):
        project = scratch_dir(self)
        (project / "loc" / "inbox").mkdir(parents=True)
        (project / "loc" / "inbox" / "001-question-a.md").write_text("# 001 — A\n\n**Type:** question\n",
                                                                     encoding="utf-8")
        (project / "loc" / "PRD.md").write_text("# PRD\n\n## Goal\n", encoding="utf-8")
        text = self.context(project)
        self.assertIn("## Project frame missing\n`loc/PRD.md ## Goal`", text)
        self.assertIn("frame.md", text)
        self.assertLess(text.index("## Project frame missing"), text.index("## Inbox"))
        (project / "loc" / "PRD.md").write_text("# PRD\n\n## Goal\nGreet.\n\n## Core idea\n- Fast.\n\n"
                                                "## Scenarios\n1. A visitor is greeted.\n", encoding="utf-8")
        (project / "CLAUDE.md").write_text("## Commands\n- Tests: `npm test`\n- Fast tests: none yet\n\n## Invariants\n- none\n\n"
                                           "## Limits\n- none\n\n## User language\nEnglish\n", encoding="utf-8")
        (project / "loc" / "VERSION").write_text(f"{FORMAT}\n", encoding="utf-8")
        self.assertNotIn("frame missing", self.context(project))
        bare = scratch_dir(self)
        self.assertNotIn("frame missing", self.context(bare))

    def test_a_new_project_is_sent_to_its_brainstorm(self):
        # PRD 1.1.3: loc/PRD.md comes from the brainstorm; asking for the frame here would skip it.
        project = scratch_dir(self)
        subprocess.run(["git", "init", "-q"], cwd=project, check=True)
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "init_project.py"), "--project", str(project)],
                       capture_output=True, check=True)
        self.assertTrue(list((project / "loc" / "inbox").glob("*-U-brainstorm-project.md")))
        out = run_hook("session_start.py", {"cwd": str(project)}, {"CLAUDE_PROJECT_DIR": str(project)})
        text = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("## New project\n", text)
        self.assertNotIn("frame missing", text)
        self.assertNotIn("## Old loc/ format", text)
        self.assertNotIn("systemMessage", out)

    def test_session_start_lists_plans_to_rework(self):
        # The format 6 migration marks old plans; nothing runs them until loc-planning reworks them (022 B-47).
        project = scratch_dir(self)
        (project / "loc" / "inbox").mkdir(parents=True)
        (project / "loc" / "inbox" / "012-plan-1-easy-x.md").write_text(
            "# 012 — X\n\n**Type:** plan\n**Status:** needs rework (format 6)\n", encoding="utf-8")
        text = self.context(project)
        self.assertIn("## Plans to rework\n012:", text)
        self.assertIn("/masterskills:loc-planning <NNN>", text)

    def test_session_start_asks_for_migration(self):
        project = scratch_dir(self)
        (project / "loc" / "inbox").mkdir(parents=True)
        (project / "loc" / "PRD.md").write_text("# PRD\n", encoding="utf-8")
        self.assertIn(f"/masterskills:loc-init without asking; it migrates loc/ to format {FORMAT}", self.context(project))
        (project / "loc" / "VERSION").write_text(f"{FORMAT}\n", encoding="utf-8")
        self.assertNotIn("migrate", self.context(project))

    def test_session_start_never_asks_for_a_diagram(self):
        # 024 B-52: loc-diagram runs only on the user's request.
        project = scratch_dir(self)
        (project / "loc" / "inbox").mkdir(parents=True)
        self.assertNotIn("loc-diagram", self.context(project))
        self.assertNotIn("## Project overview", self.context(project))

    def test_empty_template_is_marked(self):
        project = scratch_dir(self)
        inbox = project / "loc" / "inbox"
        inbox.mkdir(parents=True)
        template = (ROOT / "templates" / "loc" / "inbox" / "deferred.md").read_text(encoding="utf-8")
        (inbox / "009-deferred-empty.md").write_text(template.replace("{NNN}", "009").replace("{TITLE}", "Empty"),
                                                     encoding="utf-8")
        filled = template.replace("<the work to do, precise enough to take it up without this conversation>",
                                  "Open the page and toggle the overlay.")
        (inbox / "010-deferred-filled.md").write_text(filled.replace("{NNN}", "010").replace("{TITLE}", "Filled"),
                                                      encoding="utf-8")
        text = self.context(project)
        empty = next(line for line in text.splitlines() if "009-deferred-empty" in line)
        full = next(line for line in text.splitlines() if "010-deferred-filled" in line)
        self.assertIn("still the empty template", empty)
        self.assertNotIn("template", full)

    def test_filled_brainstorm_keeps_its_comment_and_is_not_marked(self):
        # The brainstorm template starts with an HTML comment line; it stays in every filled file.
        project = scratch_dir(self)
        inbox = project / "loc" / "inbox"
        inbox.mkdir(parents=True)
        template = (ROOT / "templates" / "loc" / "inbox" / "brainstorm.md").read_text(encoding="utf-8")
        self.assertIn("\n<!--", template)
        (inbox / "011-U-brainstorm-empty.md").write_text(
            template.replace("{NNN}", "011").replace("{TITLE}", "Empty"), encoding="utf-8")
        filled = template.replace("<what the conversation is about, in one paragraph>", "Renaming the export.")
        (inbox / "012-U-brainstorm-filled.md").write_text(
            filled.replace("{NNN}", "012").replace("{TITLE}", "Filled"), encoding="utf-8")
        text = self.context(project)
        empty = next(line for line in text.splitlines() if "011-U-brainstorm-empty" in line)
        full = next(line for line in text.splitlines() if "012-U-brainstorm-filled" in line)
        self.assertIn("still the empty template", empty)
        self.assertNotIn("template", full)

    def test_session_start_tells_the_user_about_migration(self):
        """The model may skip the request in its context; the user sees systemMessage in the terminal."""
        project = scratch_dir(self)
        (project / "loc" / "inbox").mkdir(parents=True)
        (project / "loc" / "PRD.md").write_text("# PRD\n", encoding="utf-8")
        out = run_hook("session_start.py", {"cwd": str(project)}, {"CLAUDE_PROJECT_DIR": str(project)})
        self.assertIn("/masterskills:loc-init", out.get("systemMessage", ""))
        (project / "loc" / "VERSION").write_text(f"{FORMAT}\n", encoding="utf-8")
        out = run_hook("session_start.py", {"cwd": str(project)}, {"CLAUDE_PROJECT_DIR": str(project)})
        self.assertNotIn("systemMessage", out)

    def test_project_without_loc(self):
        text = self.context(scratch_dir(self))
        self.assertIn("no `loc/inbox/` yet", text)
        self.assertIn("`Run loc-init first` (recommended) or `Do nothing`", text)
        self.assertIn("the skill does not run", text)

    def test_restores_a_file_left_mutated(self):
        project = scratch_dir(self)
        app = project / "app.py"
        app.write_text("good\n", encoding="utf-8")
        original = hashlib.sha256(app.read_bytes()).hexdigest()
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "mutate.py"), "backup", "app.py"], cwd=project,
                       capture_output=True, check=True)
        app.write_text("mutated\n", encoding="utf-8")
        text = self.context(project)
        self.assertIn("Restored `app.py`", text)
        self.assertEqual(hashlib.sha256(app.read_bytes()).hexdigest(), original)
        self.assertFalse((project / "loc" / "state" / "mutation.json").exists())
        self.assertNotIn("Interrupted mutation", self.context(project))


class UserTestRuleTest(unittest.TestCase):
    def test_core_rules_lead_user_tests_step_by_step(self):
        text = (ROOT / "rules" / "core.md").read_text(encoding="utf-8")
        self.assertIn("**Tests with the user.**", text)
        self.assertIn("`Step 1/N`", text)
        self.assertIn("paste the reply", text)


if __name__ == "__main__":
    unittest.main()
