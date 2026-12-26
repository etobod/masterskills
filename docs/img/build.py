"""Draw the README's diagrams: python -B docs/img/build.py writes flow-*.svg and golden-rule-*.svg beside this file.

The text lives here; after a change of the flow, edit it and run the script again. Light and dark differ in colours only.
"""

from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"
THEMES = {
    "light": dict(ink="#1f2328", soft="#59636e", line="#8c959f", card="#ffffff", edge="#d1d9e0",
                  you="#bc4c00", you_bg="#fff5ee", you_edge="#f0b48f", team="#0969da", team_bg="#f3f8fe",
                  team_edge="#b6d3f5"),
    "dark": dict(ink="#e6edf3", soft="#9198a1", line="#6e7681", card="#0d1117", edge="#3d444d",
                 you="#f0883e", you_bg="#21170f", you_edge="#7a431d", team="#58a6ff", team_bg="#0f1a29",
                 team_edge="#234a78"),
}


class Picture:
    def __init__(self, width, height, theme, title):
        self.c, self.size, self.title, self.out = THEMES[theme], (width, height), title, []

    def text(self, x, y, words, size=14, fill="ink", weight=400, anchor="start", font=FONT, spacing=0):
        self.out.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
                        f'letter-spacing="{spacing}" fill="{self.c[fill]}" text-anchor="{anchor}">{escape(words)}</text>')

    def box(self, x, y, w, h, fill="card", edge="edge", r=10, dash=""):
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{self.c[fill]}" '
                        f'stroke="{self.c[edge]}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def lane(self, y, h, who, label):
        self.box(0.5, y, self.size[0] - 1, h, f"{who}_bg", f"{who}_edge", 14)
        self.text(20, y + 27, label, 12, who, 700, spacing=0.8)

    def card(self, x, y, w, h, number, head, lines, who, dash="", mono=False):
        self.box(x, y, w, h, dash=dash)
        left = x + 14
        if number:
            self.out.append(f'<circle cx="{x + 24}" cy="{y + 25}" r="11" fill="{self.c[who]}"/>')
            self.text(x + 24, y + 29.5, str(number), 12.5, "card", 700, "middle")
            left = x + 43
        self.text(left, y + 30, head, 14 if mono else 15.5, "ink", 700, font=MONO if mono else FONT)
        for i, line in enumerate(lines):
            self.text(x + 14, y + 56 + i * 19, line, 13.5, "soft")

    def arrow(self, path, dash=""):
        self.out.append(f'<path d="{path}" fill="none" stroke="{self.c["line"]}" stroke-width="1.8" '
                        f'marker-end="url(#a)"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def save(self, name):
        w, h = self.size
        (HERE / name).write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">\n'
            f"<title>{escape(self.title)}</title>\n"
            '<defs><marker id="a" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">'
            f'<path d="M0 0L8 4L0 8z" fill="{self.c["line"]}"/></marker></defs>\n'
            + "\n".join(self.out) + "\n</svg>\n", encoding="utf-8", newline="\n")


def flow(theme):
    p = Picture(880, 576, theme, "The flow: you talk, the team builds, you get one commit")
    p.lane(0.5, 164, "you", "YOU AND CLAUDE TALK")
    for i, (head, lines) in enumerate((
            ("loc-init", ("A new project says what it is", "for, then gets its setup.", "Once per project.")),
            ("loc-brainstorm", ("Ideas go into one file.", "Contradictions wait until", "you say “go”.")),
            ("loc-planning", ("One round of questions.", "You accept what “done”", "means.")))):
        x = 20 + i * 288
        p.card(x, 42, 264, 108, i + 1, head, lines, "you", mono=True)
        if i:
            p.arrow(f"M{x - 23} 94H{x - 2}")
    p.arrow("M728 165V181Q728 191 718 191H104Q94 191 94 201V219")
    p.lane(221, 166, "team", "THE TEAM WORKS ALONE")
    for i, (head, lines) in enumerate((
            ("Plan", ("Milestones, then", "a critic checks", "the plan.")),
            ("Build", ("All milestones,", "one after another.", "No checks yet.")),
            ("Review", ("Critics look once,", "the judge decides", "what gets fixed.")),
            ("Test", ("Tests, then fixes", "on what fails, the", "whole set once.")),
            ("Record", ("One entry in the", "project’s journal.")))):
        x = 20 + i * 173
        p.card(x, 264, 148, 108, i + 4, head, lines, "team")
        if i:
            p.arrow(f"M{x - 24} 316H{x - 2}")
    p.text(860, 248, "4 in loc-planning · 5–8 in loc-orchestrate", 12.5, "soft", anchor="end")
    p.arrow("M786 388V402Q786 412 776 412H240Q230 412 230 422V439")
    p.arrow("M658 412V439", "4 4")
    p.lane(441, 134, "you", "YOU GET")
    p.card(20, 483, 420, 76, "", "One commit", ("Reviewed and tested, with a short report.",), "you")
    p.card(456, 483, 404, 76, "", "One file, only if something is left", ("Errors · things to look at · questions",), "you",
           dash="5 4")
    p.save(f"flow-{theme}.svg")


def golden(theme):
    p = Picture(880, 240, theme, "The golden rule: three rounds alone, three with the architect, then the work closes")
    for x, label, who, first in ((0.5, "ALONE", "team", 1), (222.5, "WITH THE ARCHITECT", "team", 4)):
        p.box(x, 62, 198, 112, f"{who}_bg", f"{who}_edge", 14)
        p.text(x + 99, 88, label, 12, who, 700, "middle", spacing=0.8)
        for i in range(3):
            cx = x + 41 + i * 58
            p.out.append(f'<circle cx="{cx}" cy="127" r="19" fill="{p.c["card"]}" stroke="{p.c[who]}" stroke-width="1.8"/>')
            p.text(cx, 132, str(first + i), 15, who, 700, "middle")
            if i:
                p.arrow(f"M{cx - 38} 127H{cx - 21}")
    p.arrow("M199 118H221")
    p.text(210, 32, "Clean in any round: the work goes on.", 14, "soft", anchor="middle")
    p.text(210, 208, "There is no round 7.", 14, "ink", 700, "middle")
    p.arrow("M421 118H436Q446 118 446 108V69Q446 59 456 59H474")
    p.arrow("M421 118H436Q446 118 446 128V187Q446 197 456 197H474")
    p.text(476, 14, "You started the work", 12.5, "soft", 600)
    p.card(476, 22, 403, 74, "", "One file for you", ("The work closes; what is left waits in the inbox.",), "you")
    p.text(476, 152, "loc-director runs the work", 12.5, "soft", 600)
    p.card(476, 160, 403, 74, "", "One more plan and build", ("What is left becomes a new plan, once.",), "you")
    p.arrow("M677 159V98", "4 4")
    p.text(687, 132, "fails again", 12.5, "soft")
    p.save(f"golden-rule-{theme}.svg")


if __name__ == "__main__":
    for name in THEMES:
        flow(name)
        golden(name)
