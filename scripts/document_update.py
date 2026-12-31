#!/usr/bin/env python3
"""Write one approved set of document changes (`loc/PRD.md`, `CLAUDE.md`) whole, or leave every document as it was.

    document_update.py prepare --manifest loc/tmp/<name>.json <file> [<file>…]
        copies each file beside the manifest, `<name>.before.md` (the original) and `<name>.draft.md` (edit
        this one; again: the drafts stay), and lists the pairs in the manifest:
        {"documents": [{"path": "loc/PRD.md", "before": "<original>", "after": "<prepared replacement>"}]}
    document_update.py apply --manifest loc/tmp/<name>.json
        only after the architect's and the judge's check: every document must still be its `before`; one
        without a change is not touched. Done: the copies and the manifest go.
        --accepted <drafts file>: write nothing that file does not hold (accepted_only.py)
        --empty-only: change no section that already has content
    document_update.py restore <file> [<file>…]
        puts back the original a failed restoration left as `<file>.old`
    document_update.py first-command --command "<the exact command the QA run used>"
        adds `- Tests: `<command>`` to `CLAUDE.md` `## Commands` when it names no test command; an existing one stays

The replacements (`<file>.new`) and the originals (`<file>.old`) are on the disk before the first document changes.
When a write fails, the documents already written get their originals back; the drafts and `.new` files stay.
`changed` names what still holds the new text, `restored` what was put back, `kept` the files left to
recover from, and `recover` what to do. `ok: false` is never an applied set.

Prints JSON with `ok`; exit 0 when `ok`, 1 when refused or failed, 2 on a wrong call.
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import accepted_only  # noqa: E402
import frame  # noqa: E402
import read_only  # noqa: E402

COMMAND = 'sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/document_update.py'


class WriteFailed(OSError):
    """A set that was not applied; `result` tells the truth about every file."""

    def __init__(self, result: dict):
        super().__init__(result["problems"][0])
        self.result = result


def beside(path: Path, end: str) -> Path:
    return path.with_name(path.name + end)


def shown(path: Path, project) -> str:
    try:
        return path.relative_to(project).as_posix() if project else path.as_posix()
    except ValueError:
        return path.as_posix()


def current(path: Path):
    return path.read_bytes() if path.is_file() else None


def leftovers(paths, project=None) -> list:
    """The documents an earlier failed restoration left changed."""
    return [f"{shown(path, project)} was left changed by a write that failed; its original is "
            f"{shown(beside(path, '.old'), project)}: run `{COMMAND} restore {shown(path, project)}` first"
            for path in (Path(p).resolve() for p in paths)
            if beside(path, ".old").exists() and current(path) != current(beside(path, ".old"))]


def put_back(path: Path, original) -> None:
    if original is None:
        path.unlink(missing_ok=True)
        return
    try:
        os.replace(beside(path, ".old"), path)
    except OSError:  # held open against a rename: the same bytes, written in place
        path.write_bytes(original)
        try:
            beside(path, ".old").unlink(missing_ok=True)
        except OSError:
            pass  # the same text as the document: `leftovers` lets it be


def write_all(contents: dict, project=None) -> list:
    """Write every file or none; returns what was written, raises WriteFailed.
    A file already holding its content is not touched. A link stays a link: the file it points to is written."""
    contents = {Path(path).resolve(): content for path, content in contents.items()}
    if problems := leftovers(contents, project):
        raise WriteFailed({"ok": False, "problems": problems, "changed": [], "restored": [], "kept": [], "recover": problems[0]})
    contents = {path: content for path, content in contents.items() if current(path) != content}
    originals, swapped, unrestored = {}, [], {}
    try:
        originals.update({path: current(path) for path in contents})
        for path, content in contents.items():
            beside(path, ".new").write_bytes(content)
            if originals[path] is not None:
                beside(path, ".old").write_bytes(originals[path])
        for path in contents:
            os.replace(beside(path, ".new"), path)
            swapped.append(path)
        for path in contents:
            beside(path, ".old").unlink(missing_ok=True)
    except OSError as error:
        for path in reversed(swapped):
            try:
                beside(path, ".new").write_bytes(contents[path])
                put_back(path, originals[path])
            except OSError as again:
                unrestored[path] = str(again)
        for path in contents:
            if path not in unrestored:
                try:
                    beside(path, ".old").unlink(missing_ok=True)
                except OSError:
                    pass  # listed in `kept`; the same text as the document
        raise WriteFailed(failure(error, contents, originals, swapped, unrestored, project)) from error
    return list(contents)


def failure(error, contents, originals, swapped, unrestored, project) -> dict:
    changed = [shown(path, project) for path in swapped if path in unrestored]
    restored = [shown(path, project) for path in swapped if path not in unrestored]
    kept = [shown(beside(path, end), project) for path in contents for end in (".new", ".old") if beside(path, end).exists()]
    if not changed:
        return {"ok": False, "problems": [f"the set was not applied, every document holds its original text: {error}"],
                "changed": [], "restored": restored, "kept": kept,
                "recover": "remove the cause (a file open in another program, a missing right), then run the same command again"}
    back = [shown(path, project) for path in unrestored if originals[path] is not None]
    new = [shown(path, project) for path in unrestored if originals[path] is None]
    steps = ["remove the cause (a file open in another program, a missing right)"]
    if back:
        steps.append(f"run `{COMMAND} restore {' '.join(back)}`")
    if new:
        steps.append(f"delete {', '.join(new)}, which did not exist before")
    return {"ok": False, "problems": [f"the set was not applied and {', '.join(changed)} still holds the new text: {error}; "
                                      f"putting it back failed: {'; '.join(unrestored.values())}"],
            "changed": changed, "restored": restored, "kept": kept,
            "recover": ", then ".join([*steps, "run the same command again"])}


# ---- commands

def inside(project: Path, name) -> Path:
    path = Path(os.path.abspath(project / str(name)))
    if not path.is_relative_to(project):
        raise ValueError(f"{name} is outside the project")
    return path


def pairs_of(project: Path, manifest: Path) -> list:
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    items = data.get("documents") if isinstance(data, dict) else None
    if not items or not all(isinstance(i, dict) and {"path", "before", "after"} <= set(i) for i in items):
        raise ValueError(f"{manifest.name}: expected documents with path, before and after (`prepare` writes it)")
    return [{key: inside(project, item[key]) for key in ("path", "before", "after")} for item in items]


def prepare(project: Path, manifest: Path, files: list) -> dict:
    known = manifest.is_file()
    if not known:
        manifest.parent.mkdir(parents=True, exist_ok=True)
        documents = []
        for name in files:
            path = inside(project, name)
            pair = {"path": path, "before": manifest.with_name(f"{path.stem}.before.md"),
                    "after": manifest.with_name(f"{path.stem}.draft.md")}
            for copy in (pair["before"], pair["after"]):
                copy.write_bytes(current(path) or b"")
            documents.append({key: shown(value, project) for key, value in pair.items()})
        manifest.write_text(json.dumps({"documents": documents}, indent=1), encoding="utf-8")
    return {"ok": True, "continued": known,
            "documents": [{key: shown(value, project) for key, value in pair.items()} for pair in pairs_of(project, manifest)]}


def apply(project: Path, manifest: Path, accepted: str = "", empty_only: bool = False) -> dict:
    pairs = pairs_of(project, manifest)
    problems, contents = leftovers([pair["path"] for pair in pairs], project), {}
    for pair in pairs if not problems else []:
        name, missing = shown(pair["path"], project), [p for p in (pair["before"], pair["after"]) if not p.is_file()]
        if missing:
            problems += [f"{shown(path, project)}: no such file" for path in missing]
            continue
        before, after = pair["before"].read_bytes(), pair["after"].read_bytes()
        if (current(pair["path"]) or b"") != before:
            problems.append(f"{name} was changed meanwhile: join both in the draft, take a new `before`, have it checked again")
        problems += [f"{name} {heading}: marked READ-ONLY FOR AI, put it back word for word"
                     for heading in read_only.changed(before.decode("utf-8-sig"), after.decode("utf-8-sig"))]
        if before != after:
            contents[pair["path"]] = after
            texts = before.decode("utf-8-sig"), after.decode("utf-8-sig")
            if accepted:
                problems += [f"{name}: {one}" for one in accepted_only.problems(project, *texts, inside(project, accepted))]
            if empty_only:
                problems += [f"{name} {one}: already filled, put it back" for one in accepted_only.filled_changed(*texts)]
    if problems:
        return {"ok": False, "problems": problems}
    write_all(contents, project)
    for path in [manifest, *(pair[key] for pair in pairs for key in ("before", "after"))]:
        path.unlink(missing_ok=True)
    return {"ok": True, "written": [shown(path, project) for path in contents]}


def restore(project: Path, files: list) -> dict:
    problems, restored = [], []
    for name in files:
        path = inside(project, name).resolve()
        old = beside(path, ".old")
        try:
            put_back(path, old.read_bytes())
            restored.append(name)
        except OSError as error:
            problems.append(f"{name}: {error}")
    return {"ok": not problems, "restored": restored, **({"problems": problems} if problems else {})}


def first_command(project: Path, command: str) -> dict:
    if not command.strip() or "\n" in command or "`" in command or not frame.TEST_NAME.search(command):
        return {"ok": False, "problems": ["--command: the one-line test command the run used, exactly"]}
    if frame.has_test_command(project):
        return {"ok": False, "problems": ["CLAUDE.md ## Commands already names a test command: use it; changing it needs the user's word"]}
    path = project / "CLAUDE.md"
    raw = current(path) or b""
    text = raw.decode("utf-8")
    end = "\r\n" if raw.count(b"\r\n") * 2 > raw.count(b"\n") else "\n"
    line = f"- Tests: `{command.strip()}`"
    lines = text.replace("\r\n", "\n").rstrip("\n").split("\n")
    here = next((i for i, one in enumerate(lines) if one.rstrip() == "## Commands"), None)
    if here is None:
        lines += ["", "## Commands", line]
    else:
        at = next((i for i in range(here + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        while not lines[at - 1].strip():
            at -= 1
        lines.insert(at, line)
    new = end.join(lines) + end
    if read_only.changed(text, new):
        return {"ok": False, "problems": ["CLAUDE.md ## Commands is marked READ-ONLY FOR AI: ask the user to add the command"]}
    write_all({path: new.encode("utf-8")}, project)
    return {"ok": True, "written": ["CLAUDE.md"], "line": line}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["prepare", "apply", "restore", "first-command"])
    parser.add_argument("files", nargs="*")
    parser.add_argument("--manifest")
    parser.add_argument("--accepted", default="")
    parser.add_argument("--empty-only", action="store_true")
    parser.add_argument("--command", dest="test_command")
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    args = parser.parse_intermixed_args()
    project = args.project.resolve()
    if args.command in ("prepare", "apply") and not args.manifest:
        parser.error(f"{args.command} needs --manifest")
    if args.command in ("prepare", "restore") and not args.files:
        parser.error(f"{args.command} needs the files")
    try:
        if args.command == "first-command":
            result = first_command(project, args.test_command or "")
        elif args.command == "restore":
            result = restore(project, args.files)
        else:
            manifest = inside(project, args.manifest)
            result = prepare(project, manifest, args.files) if args.command == "prepare" \
                else apply(project, manifest, args.accepted, args.empty_only)
    except WriteFailed as error:
        result = error.result
    except (OSError, ValueError) as error:
        result = {"ok": False, "problems": [str(error)]}
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
