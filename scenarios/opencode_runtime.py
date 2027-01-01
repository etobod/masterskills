"""A scenario with `Runtime: opencode` in its Setup: the steps run in a real OpenCode, its model a local stand-in.

The plugin under test is built by `opencode/build.py` into a configuration of this scenario's own, in
`../tmp/masterskills/opencode/scenarios/<NN>/` beside this repository; the user's own OpenCode is never read or written.
`scenarios/model_<NN>.py` plays the model (tests/fake_model.py): `script(project, config)` gives each conversation's
answers, `MODELS` the model of a step that needs another one. What the script says proves nothing: a check reads what
OpenCode and the plugin did with it, on disk and in `raw-step<n>-model.json` (every request the model got, so every tool's
answer, and the log of the script). `raw-step<n>.jsonl` holds OpenCode's own events.

What keeps it from running (no `opencode`, a failed build, an exit code, an error event, a script that failed) is a
ScenarioError: that says nothing about the plugin.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tests"))
from fake_model import FakeModel  # noqa: E402

HOMES = REPO.parent / "tmp" / "masterskills" / "opencode" / "scenarios"
STEP_TIMEOUT = 600
BUILD_TIMEOUT = 300


class ScenarioError(Exception):
    pass


def environment(home: Path, base: dict) -> dict:
    """The user's environment with every directory of OpenCode in `home`, and the system's own shell."""
    env = {name: value for name, value in base.items() if name not in ("SHELL", "MSYSTEM") and not name.startswith("OPENCODE")}
    for kind in ("config", "data", "cache", "state"):
        env[f"XDG_{kind.upper()}_HOME"] = str(home / kind)
    # CLAUDE.md is read by the plugin; the project's skills in .claude/skills/ stay on, as a user has them.
    return {**env, "OPENCODE_DISABLE_CLAUDE_CODE_PROMPT": "1"}


def configuration(port: int) -> dict:
    """Only the stand-in on this machine. A model called `gpt-…` gets the tool `apply_patch` in place of `write` and `edit`."""
    provider = {"npm": "@ai-sdk/openai-compatible", "name": "fake",
                "options": {"baseURL": f"http://127.0.0.1:{port}/v1", "apiKey": "none"},
                "models": {name: {"name": name, "tool_call": True} for name in ("fake", "gpt-5-fake")}}
    return {"model": "fake/fake", "autoupdate": False, "share": "disabled", "provider": {"fake": provider}}


def player(number: str):
    """The module that plays this scenario's model."""
    path = Path(__file__).resolve().parent / f"model_{number}.py"
    if not path.is_file():
        raise ScenarioError(f"no {path.name} to play the model")
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(plugin: Path, home: Path, port: int, env: dict) -> Path:
    """The plugin installed into the scenario's own configuration."""
    config = home / "config" / "opencode"
    shutil.rmtree(config, ignore_errors=True)
    config.mkdir(parents=True, exist_ok=True)
    (config / "opencode.json").write_text(json.dumps(configuration(port)), encoding="utf-8")
    out = subprocess.run([sys.executable, "-B", str(plugin / "opencode" / "build.py"), "--install"], env=env,
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=BUILD_TIMEOUT)
    if out.returncode:
        raise ScenarioError(f"the OpenCode build failed ({out.returncode}): {(out.stderr or out.stdout).strip()[-400:]}")
    return config


class OpenCode:
    """One scenario's OpenCode, for `run.act`: what to start for a step, and whether the step finished."""
    timeout = STEP_TIMEOUT

    def __init__(self, scenario: dict, project: Path, plugin: Path, env: dict):
        self.program = shutil.which("opencode")
        if not self.program:
            raise ScenarioError("opencode not found on PATH")
        number = scenario["name"][:2]
        self.project, home = project.resolve(), HOMES / number
        self.env = environment(home, env)
        played = player(number)
        self.models = getattr(played, "MODELS", {})
        self.model = FakeModel()
        try:
            self.config = build(plugin, home, self.model.port, self.env)
            self.model.script = played.script(self.project, self.config)
        except BaseException:
            self.close()
            raise

    def start(self, number: int, text: str) -> tuple:
        """(command, environment, what goes to its input) of a step."""
        self.model.requests.clear()
        self.model.log.clear()
        more = ["--continue"] if number > 1 else []
        more += ["--model", self.models[number]] if number in self.models else []
        return [self.program, "run", text, *more, "--format", "json", "--auto", "--dir", str(self.project)], self.env, ""

    def keep(self, number: int, raw: Path) -> None:
        """What the model got and answered in this step, also of a step that failed."""
        kept = {"requests": self.model.requests, "log": self.model.log}
        Path(f"{raw}-step{number}-model.json").write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")

    def result(self, out: subprocess.CompletedProcess) -> dict:
        if out.returncode:
            raise ScenarioError(f"opencode failed (exit {out.returncode}): {(out.stderr or out.stdout).strip()[-300:]}")
        events = []
        for line in out.stdout.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                raise ScenarioError(f"no JSON event from opencode: {line[:200]}")
        wrong = [event for event in events if event.get("type") == "error"]
        if wrong or not events:
            raise ScenarioError(f"opencode reported: {json.dumps(wrong)[:300]}" if wrong else "no event from opencode")
        if not self.model.requests:
            raise ScenarioError("the model was never asked")
        failed = [str(answer) for _, _, answer in self.model.log if str(answer).startswith("the script failed")]
        if failed:
            raise ScenarioError(f"model script: {failed[0][:300]}")
        return {"session_id": events[0].get("sessionID")}

    def close(self) -> None:
        self.model.close()
