"""A local stand-in for a model behind an OpenAI-compatible API, for OpenCode tests.

Each request to /v1/chat/completions is recorded in `requests`. The first request
of a conversation (no tool result yet) answers with the scripted tool call; any
later request answers with the text "done". `chain` scripts several conversations
at once: the call of the marker found in the conversation's user messages. `script`
gives a conversation several answers in a row: the marker in its first user message
-> a list of steps, one per answer already given, also when a later `task` call goes
on with the same session. A step is a (tool name, arguments dict), a text, or a
function of the messages that returns one of these. `log` holds each scripted answer
as (marker, step number, answer). Answers are streamed (SSE), as OpenCode asks for them.
Below it: what a script's steps are written with.
"""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeModel:
    def __init__(self):
        self.requests = []
        self.tool_call = None  # (tool name, arguments dict) for the next conversation
        self.chain = {}  # marker in the user messages -> (tool name, arguments dict)
        self.script = {}  # marker in the first user message -> [step, ...]
        self.log = []  # (marker, step number, the answer given)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self.handler())
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def scripted(self, messages: list, tools: set):
        """The scripted answer of this conversation, or None when no marker names it."""
        first = json.dumps(next((m.get("content") for m in messages if m.get("role") == "user"), ""), ensure_ascii=False)
        marker = next((marker for marker in self.script if marker in first), None)
        if marker is None or not tools:  # OpenCode asks for a session's title without tools
            return None
        steps = self.script[marker]
        given = sum(m.get("role") == "assistant" for m in messages)
        step = steps[given] if given < len(steps) else "done"
        try:
            answer = step(messages) if callable(step) else step
        except Exception as error:  # shown in the log of a failing test instead of a hung request
            answer = f"the script failed: {error!r}"
        self.log.append((marker, given, answer))
        return answer

    def close(self):
        self.server.shutdown()

    def handler(self):
        model = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):  # model list
                self.reply_json({"object": "list", "data": [{"id": "fake", "object": "model"}]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                model.requests.append(body)
                messages = body.get("messages", [])
                answered = any(m.get("role") == "tool" for m in messages)
                tools = {t.get("function", {}).get("name") for t in body.get("tools", [])}
                asked = json.dumps([m.get("content") for m in messages if m.get("role") == "user"])
                call = next((c for marker, c in model.chain.items() if marker in asked), model.tool_call)
                step = model.scripted(messages, tools)
                if isinstance(step, tuple):
                    call, answered = step, step[0] not in tools
                if isinstance(step, str):
                    delta, finish = {"role": "assistant", "content": step}, "stop"
                elif call and not answered and call[0] in tools:
                    name, arguments = call
                    delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{len(messages)}", "type": "function",
                             "function": {"name": name, "arguments": json.dumps(arguments)}}]}
                    finish = "tool_calls"
                else:
                    delta, finish = {"role": "assistant", "content": "done"}, "stop"
                if not body.get("stream"):
                    message = {k: v for k, v in delta.items()}
                    self.reply_json({"id": "x", "object": "chat.completion", "model": "fake",
                                     "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                                     "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for chunk in ({"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                              {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
                               "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}):
                    chunk.update(id="x", object="chat.completion.chunk", model="fake")
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")

            def reply_json(self, data):
                raw = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        return Handler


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


def built_command(text: str, holds: str, **values: str) -> str:
    """The command of a built text that holds these words, its placeholders filled."""
    command = next(c for c in re.findall(r"`([^`\n]+)`|^(\S+ -B .+)$", text, re.M) for c in c if holds in c)
    for name, value in values.items():
        command = command.replace(f"<{name}>", value)
    return command
