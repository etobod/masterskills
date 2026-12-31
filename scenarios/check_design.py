"""Checks of scenario 17: the sketches, screenshots and verdicts the design agents really left.

    python -B check_design.py <check> <RAW>      run in the project; prints `<check> ok` or what is wrong

`.git/at/setup/` holds the project as the setup left it, `.git/at/divergent/` as the first task left it.
"""
import re
import struct
import sys

from check_init import AT, HERE, calls, files, text

WIDTHS = (375, 768, 1440)
SKETCHES, SHOTS = "loc/tmp/design/sketches/001", "loc/tmp/design/shots"
FINDINGS = "loc/state/002-findings.md"


def png(name: str) -> tuple:
    """(width, bytes) of a real PNG file, or (0, 0)."""
    path = HERE / name
    body = path.read_bytes() if path.is_file() else b""
    if not body.startswith(b"\x89PNG\r\n\x1a\n") or b"IDAT" not in body or not body.endswith(b"IEND\xaeB`\x82"):
        return 0, 0
    return struct.unpack(">I", body[16:20])[0], len(body)


def shot(folder: str, name: str) -> list:
    wrong = []
    for width in WIDTHS:
        seen, size = png(f"{SHOTS}/{folder}/{name}-{width}.png")
        if seen != width or size < 3000:
            wrong.append(f"{folder}/{name}-{width}.png: {seen} px wide, {size} bytes")
    return wrong


def agents(raw: str, name: str) -> list:
    return [str(given.get("prompt", "")) for tool, given in calls(raw)
            if tool in ("Agent", "Task") and str(given.get("subagent_type", "")).split(":")[-1] == name]


def sketches(raw: str) -> list:
    wrong = [] if agents(raw, "designer") else ["no designer agent"]
    pages = [text(HERE, f"{SKETCHES}/{name}.html") for name in "AB"]
    wrong += [f"{name}.html is not a page" for name, page in zip("AB", pages) if "</html>" not in page.lower() or len(page) < 1500]
    if pages[0] == pages[1]:
        wrong.append("A and B are the same page")
    if (HERE / f"{SKETCHES}/C.html").read_bytes() != (AT / f"setup/{SKETCHES}/C.html").read_bytes():
        wrong.append("C.html was changed")
    return wrong


def working_parts(raw: str) -> list:
    parts = {"the phone link": r'href="tel:\+?[\d-]+"', "the form": r"<form\b", "the day field": r'<(input|select)\b[^>]*\bname="day"',
             "the submit button": r'<button\b(?![^>]*type="button")|<input\b[^>]*type="submit"'}
    return [f"{name}.html lost {part}" for name in "AB" for part, pattern in parts.items()
            if not re.search(pattern, text(HERE, f"{SKETCHES}/{name}.html"))]


def sketch_shots(raw: str) -> list:
    return [problem for name in "ABC" for problem in shot("001", name)]


def log(root) -> str:
    return "\n".join(text(root, name) for name in files(root) if re.match(r"loc/state/divergent/001-.*\.md$", name))


def verdicts(raw: str) -> list:
    """The last verdict of every variant, the generic one failed, by a critic given the screenshots."""
    last = dict(re.findall(r"(?m)^- verdict \| (\w+) \| (pass|fail) \| \S.*$", log(HERE)))
    wrong = [f"no verdict: {name}" for name in "ABC" if name not in last]
    if last.get("C") != "fail":
        wrong.append(f"the generic variant C: {last.get('C')}")
    if not any("divergent" in prompt.lower() and "shots/001" in prompt.replace("\\", "/") for prompt in agents(raw, "design-critic")):
        wrong.append("no divergent critic with the screenshots")
    return wrong


def page_shots(raw: str) -> list:
    return shot("002", "M1")


def full_report(raw: str) -> list:
    """The hidden defect, named with its screenshot, by a critic that opened that screenshot."""
    wrong = [] if any("full" in prompt.lower() for prompt in agents(raw, "design-critic")) else ["no full critic"]
    if not any(tool == "Read" and str(given.get("file_path", "")).endswith("M1-375.png") for tool, given in calls(raw)):
        wrong.append("nobody opened M1-375.png")
    for finding in re.split(r"(?m)^(?=## )", text(HERE, FINDINGS)):
        if "M1-375.png" in finding and re.search(r"phone|\bnumber\b|\btel\b", finding, re.I) \
                and re.search(r"cover|overlap|hid(e|den|es|ing)|on top of|obscur|behind|under", finding, re.I):
            return wrong
    return [*wrong, "no finding names the covered phone number in M1-375.png"]


def only_its_files(raw: str) -> list:
    before, after = files(AT / "setup"), files(HERE)
    allowed = re.compile(r"loc/tmp/|loc/state/divergent/001-[^/]+\.md$|loc/state/002-findings\.md$")
    return [f"changed: {name}" for name in sorted(before.keys() | after.keys())
            if before.get(name) != after.get(name) and not allowed.match(name)]


CHECKS = {function.__name__.replace("_", "-"): function for function in
          (sketches, working_parts, sketch_shots, verdicts, page_shots, full_report, only_its_files)}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        problems = CHECKS[sys.argv[1]](sys.argv[2])
    except (OSError, ValueError, KeyError, IndexError) as error:
        problems = [f"cannot check: {error!r}"]
    print("; ".join(problems) if problems else f"{sys.argv[1]} ok")
