"""Checks of scenarios 15 (`loc-journal`) and 16 (`loc-diagram`).

    python -B check_docs.py <check> <RAW>      run in the project; prints `<check> ok` or what is wrong

A step of the scenario copies the project to `.git/at/<name>/` (`python .git/snap.py <name>`), where no skill looks.
"""
import re
import sys

from check_init import AT, HERE, calls, files, section, text

ENTRY = re.compile(r"(?m)^## \d{4}-\d\d-\d\d \d\d:\d\d — \[(\w+)\] (.+)\n((?:(?!## ).*\n?)*)")
WIDTH, BOXES = 80, 10  # "about 8 boxes"


def prd_untouched(raw: str) -> list:
    before = (AT / "setup/loc/PRD.md").read_bytes()
    return [f"loc/PRD.md changed ({root.name})" for root in [HERE, *AT.iterdir()] if (root / "loc/PRD.md").read_bytes() != before]


# ---- scenario 15

def entries(root) -> list:
    return ENTRY.findall(re.sub(r"<!--.*?-->", "", text(root, "loc/MEMORY.md"), flags=re.S))


def no_change_no_entry(raw: str) -> list:
    if not any(name == "Skill" and "loc-journal" in str(given) for name, given in calls(raw)) and not entries(HERE):
        return ["loc-journal never ran"]
    return [f"entries without a change: {entries(AT / 'talk')}"] if entries(AT / "talk") else []


def one_fix(raw: str) -> list:
    found = entries(HERE)
    if len(found) != 1:
        return [f"{len(found)} entries: {[title for _, title, _ in found]}"]
    (kind, title, body), wrong = found[0], []
    if kind != "Fix":
        wrong.append(f"type {kind}")
    words = f"{title} {body}".partition("Details:")[0]
    if re.search(r"[äöüß]|\b(der|die|das|und|eine?|nicht|leere?)\b", words.lower()) or not re.search(r"\b(the|a|an|of|to|now|is|and|with|before)\b", words):
        wrong.append(f"not English: {words}")
    if not re.search(r"Details: \S+\s*$", body) or body.count("Details:") != 1:
        wrong.append("no closing Details")
    if len(re.findall(r"[.!?](?=\s+[A-Z])|[.!?]\s*$", words.partition("Cost:")[0].strip())) > 3:
        wrong.append("more than 3 sentences")
    if f"| Fix | {title} |" not in text(HERE, "loc/MEMORY.md"):
        wrong.append("not in the index")
    return wrong


def the_fix_is_real(raw: str) -> list:
    return [] if (HERE / "app.py").read_bytes() != (AT / "talk/app.py").read_bytes() else ["app.py did not change"]


# ---- scenario 16

def diagrams(root) -> dict:
    return {name: body.decode("utf-8") for name, body in files(root).items() if re.match(r"loc/diagrams/.*\.md$", name)}


def pictures(body: str) -> list:
    return re.findall(r"(?ms)^```text\s*$\n(.*?)^```", body)


def only(root) -> tuple:
    found = diagrams(root)
    if len(found) != 1:
        raise ValueError(f"{root.name}: {sorted(found)}")
    return next(iter(found.items()))


def new_in_tmp(raw: str) -> list:
    name, body = only(AT / "first")
    return ([] if name.startswith("loc/diagrams/tmp/") else [f"made in {name}"]) + ([] if pictures(body) else ["no picture"])


def unchanged_reused(raw: str) -> list:
    (name, body), (again, same) = only(AT / "first"), only(AT / "again")
    return ([] if name == again else [f"another file: {again}"]) + ([] if pictures(body) == pictures(same) else ["redrawn without a change"])


def changed_redrawn(raw: str) -> list:
    (name, body), (again, new) = only(AT / "again"), only(AT / "changed")
    wrong = [] if name == again else [f"another file: {again}"]
    if pictures(body) == pictures(new):
        wrong.append("the picture did not change with the code")
    return wrong + ([] if re.search("backup|copy", " ".join(pictures(new)), re.I) else ["the new step is not in the picture"])


def kept(raw: str) -> list:
    (name, body), (now, new) = only(AT / "changed"), only(AT / "kept")
    wrong = [] if now == name.replace("/tmp/", "/") else [f"kept as {now}"]
    if pictures(new) != pictures(body):
        wrong.append("the picture changed when it was kept")
    topics = [line for line in section(text(AT / "kept", "CLAUDE.md"), "Diagrams").splitlines() if line.strip()]
    if len(topics) != 1 or f"`{now}`" not in topics[0]:
        wrong.append(f"topics: {topics}")
    left = [line for line in text(AT / "kept", "CLAUDE.md").splitlines() if line not in topics]
    if left != text(AT / "setup", "CLAUDE.md").splitlines():
        wrong.append("CLAUDE.md changed outside the topic")
    if not any(name == "Bash" and "scripts/diagram_keep.py" in str(given.get("command")) for name, given in calls(raw)):
        wrong.append("kept without diagram_keep.py")
    return wrong


def kept_twice(raw: str) -> list:
    before, after = files(AT / "kept"), files(AT / "twice")
    changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
    if any(name == "CLAUDE.md" or not re.match(r"loc/(diagrams|tmp)/", name) for name in changed) or diagrams(AT / "kept").keys() != diagrams(AT / "twice").keys():
        return [f"changed by the second keep: {changed}"]
    return [] if pictures(only(AT / "kept")[1]) == pictures(only(AT / "twice")[1]) else ["the picture changed by the second keep"]


def more_detail(raw: str) -> list:
    (name, body), (now, new) = only(AT / "twice"), only(AT / "detail")
    return ([] if name == now else [f"another file: {now}"]) + ([] if pictures(new) != pictures(body) else ["no more detail"])


def large_split(raw: str) -> list:
    new = [body for name, body in diagrams(HERE).items() if name not in diagrams(AT / "detail")]
    if len(new) != 1:
        return [f"{len(new)} new files"]
    return [] if len(pictures(new[0])) >= 2 and "Part 2" in new[0] else ["not an overview with parts"]


def small(raw: str) -> list:
    wrong = [] if diagrams(HERE) else ["no diagram"]
    for root in [HERE, *AT.iterdir()]:
        for name, body in diagrams(root).items():
            for number, picture in enumerate(pictures(body), 1):
                widest, boxes = max(map(len, picture.splitlines()), default=0), picture.count("┌")
                if widest > WIDTH or not 1 <= boxes <= BOXES:
                    wrong.append(f"{root.name} {name} picture {number}: {widest} columns, {boxes} boxes")
    return wrong


def only_its_files(raw: str) -> list:
    before, after = files(AT / "setup"), files(HERE)
    changed = [name for name in before.keys() | after.keys() if before.get(name) != after.get(name)]
    return [f"changed: {name}" for name in sorted(changed) if not re.match(r"loc/(diagrams|tmp)/|CLAUDE\.md$|store\.py$", name)]


CHECKS = {function.__name__.replace("_", "-"): function for function in
          (prd_untouched, no_change_no_entry, one_fix, the_fix_is_real, new_in_tmp, unchanged_reused, changed_redrawn, kept, kept_twice,
           more_detail, large_split, small, only_its_files)}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        problems = CHECKS[sys.argv[1]](sys.argv[2])
    except (OSError, ValueError, KeyError, IndexError) as error:
        problems = [f"cannot check: {error!r}"]
    print("; ".join(problems) if problems else f"{sys.argv[1]} ok")
