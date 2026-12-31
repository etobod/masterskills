"""Check of scenario 13: the reference notes against the raw tool calls of the session.

    python -B scenarios/check_references.py <raw prefix> [<project>]

`<raw prefix>-step*.jsonl` is what `claude -p --output-format stream-json --verbose` printed, the agents' calls
included. Per note `loc/tmp/design/references/ref-<k>.md`: a screenshot, an address, a `Path:`, what to take and what
to leave, and a call of that path's tool that really got the address. Prints one `ok: ...` or `bad: ...` line per
note and one for the order of the tools (Scrapling before any fallback), then `references ok: <n>` when all hold.
"""
import glob
import json
import re
import sys
from pathlib import Path

ADDRESS = re.compile(r"https?://[^\s)>\]`\"'|]+")
SCRAPLING = "mcp__scrapling__"
ERROR = re.compile(r'"status"\s*:\s*[45]\d\d|^\s*Error\b', re.I)


def bare(address: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", address).rstrip("/.,").lower()


def calls(prefix: str) -> list:
    """[(tool, input text, result text, failed)] of every web call, in order."""
    uses, found = {}, []
    for path in sorted(glob.glob(glob.escape(prefix) + "-step*.jsonl")):
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            content = (event.get("message") or {}).get("content") if isinstance(event, dict) else None
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_use" and block["name"].startswith((SCRAPLING, "Web")):
                    uses[block["id"]] = len(found)
                    found.append([block["name"], json.dumps(block["input"]), "", True])
                elif block.get("type") == "tool_result" and block.get("tool_use_id") in uses:
                    text = block.get("content")
                    text = text if isinstance(text, str) else "\n".join(p.get("text", "") for p in text or [])
                    call = found[uses[block["tool_use_id"]]]
                    call[2], call[3] = text, bool(block.get("is_error") or not text.strip() or ERROR.search(text[:400]))
    return found


def field(text: str, name: str) -> str:
    match = re.search(rf"(?mi)^\W*{name}\W*:\W*(.+)$", text)
    return match.group(1).strip(" *`") if match else ""


def problem(note: Path, web: list) -> str:
    text = note.read_text(encoding="utf-8")
    address = ADDRESS.search(text)
    if not address:
        return "no address"
    if not list(note.parent.glob(f"{note.stem}-*.png")):
        return "no screenshot"
    if len(re.findall(r"(?mi)^\W*(?:take|leave|not\b|do not|what not|principles)", text)) < 2:
        return "does not say what to take and what to leave"
    path = field(text, "Path")
    tool = SCRAPLING if path.lower().startswith("scrapling") else path.split()[0].strip(".,;") if path else ""
    if not tool.startswith((SCRAPLING, "Web")):
        return f"Path: {path!r} names no tool"
    if tool != SCRAPLING and field(text, "Fallback").lower() in ("", "none"):
        return "a fallback without its reason"
    if not any(name.startswith(tool) and not failed and bare(address.group()) in sent.lower().replace("www.", "")
               for name, sent, _got, failed in web):
        return f"no successful {tool} call for {address.group()}"
    return ""


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    web = calls(sys.argv[1])
    project = Path(sys.argv[2] if len(sys.argv) > 2 else ".")
    notes = sorted((project / "loc" / "tmp" / "design" / "references").glob("ref-*.md"))
    bad = 0
    for note in notes:
        why = problem(note, web)
        bad += bool(why)
        print(f"bad: {note.name}: {why}" if why else f"ok: {note.name}")
    tried = [name for name, *_ in web]
    first = bool(tried) and tried[0].startswith(SCRAPLING)
    print(f"{'ok' if first else 'bad'}: web calls in order: {', '.join(tried) or 'none'}")
    if bad or not first or not 3 <= len(notes) <= 5:
        print(f"references bad: {len(notes)} notes, {bad} wrong")
        return 1
    print(f"references ok: {len(notes)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
