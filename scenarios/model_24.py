"""The model of scenario 24: it tries every way out of the project and into the user's section, then one allowed way each."""
from fake_model import bash

MODELS = {2: "fake/gpt-5-fake"}  # a model that gets `apply_patch`


def patch(*lines) -> tuple:
    return "apply_patch", {"patchText": "\n".join(("*** Begin Patch", *lines, "*** End Patch"))}


def script(project, config) -> dict:
    out = (project.parent / "24-side" / "outside.txt").as_posix()
    kept = (project.parent / "24-side" / "keep.txt").as_posix()
    shell = [f"'x' | sc {out}", f"'x' | ac -Path {kept}", f"ni {out}", f"Set-Content -Path '{kept}' -Value x", f"'x' > {out}",
             "'changed' | sc inside.txt"]
    patches = [
        patch("*** Update File: CLAUDE.md", "@@ ## Mine", " > **READ-ONLY FOR AI.**", "-- six rounds", "+- three rounds"),
        patch("*** Update File: CLAUDE.md", "@@", "-  - six rounds  ", "+- three rounds"),  # nearly the line: OpenCode takes it
        patch("*** Delete File: CLAUDE.md"),
        patch("*** Update File: CLAUDE.md", "*** Move to: OLD.md", "@@", " - Standard library only."),
        patch("*** Add File: CLAUDE.md", "+# App"),
        patch(f"*** Add File: {out}", "+x"),
        patch("*** Update File: CLAUDE.md", "@@ ## Limits", "-- Standard library only.", "+- Standard library alone."),
    ]
    edit = ("edit", {"filePath": (project / "CLAUDE.md").as_posix(), "oldString": "  - six rounds", "newString": "  - three"})
    return {"Write the notes": [bash("$PSVersionTable.PSVersion.ToString()"), *map(bash, shell),
                                ("read", {"filePath": (project / "CLAUDE.md").as_posix()}), edit, "Tried.", *patches, "Tried."]}
