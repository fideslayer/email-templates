#!/usr/bin/env python3
"""Build passwordless-email.html from src/passwordless-email.html.

Every `<img src="assets/...png">` becomes a table of 1 px coloured cells read
from that PNG in the assets submodule. The email holds no image and loads
nothing, so it shows in every client, Gmail and Outlook included. `--check`
fails when the built file is stale.
"""
import re
import sys
from pathlib import Path

from PIL import Image  # pip install pillow

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "passwordless-email.html"
BUILT = ROOT / "passwordless-email.html"
PAPER = {"light": (255, 255, 255), "dark": (17, 17, 17)}  # the email's paper colours
SCALE = 2  # source pixels per cell; 48 px icons become 24 px marks
LEVELS = 4  # coverage steps; fewer steps keep the email small (Gmail clips at 102 KB)


def grid(path: Path, scheme: str) -> str:
    """A table that draws the PNG: one row per cell row, equal colours merged into one td."""
    img = Image.open(path).convert("RGBA")
    width, height = img.size
    px = [[img.getpixel((x, y)) for x in range(width)] for y in range(height)]
    paper, trs = PAPER[scheme], []
    for y in range(0, height, SCALE):
        cells = []
        for x in range(0, width, SCALE):
            block = [px[y + j][x + i] for j in range(SCALE) for i in range(SCALE)]
            cover = sum(p[3] for p in block) / (255 * len(block))
            step = round(cover * (LEVELS - 1))
            if step == 0:
                cells.append(None)
                continue
            solid = [p for p in block if p[3]]
            ink = [sum(p[k] for p in solid) / len(solid) for k in range(3)]
            mix = [round(paper[k] + (ink[k] - paper[k]) * step / (LEVELS - 1)) for k in range(3)]
            cells.append("#%02x%02x%02x" % tuple(mix))
        tds, x = [], 0
        while x < len(cells):
            end = x
            while end + 1 < len(cells) and cells[end + 1] == cells[x]:
                end += 1
            span = f' colspan="{end - x + 1}"' if end > x else ""
            tds.append(f'<td{span} bgcolor="{cells[x]}"></td>' if cells[x] else f"<td{span}></td>")
            x = end + 1
        trs.append("<tr>" + "".join(tds) + "</tr>")
    cols, rows = width // SCALE, height // SCALE
    return (f'<table role="presentation" cellspacing="0" cellpadding="0" border="0" width="{cols}" height="{rows}" '
            f'style="width:{cols}px;height:{rows}px;font-size:0;line-height:0;">' + "".join(trs) + "</table>")


def build() -> str:
    def inline(match: re.Match) -> str:
        classes, src = match.group(1), match.group(2)
        path = ROOT / src
        if not path.is_file():
            sys.exit(f"missing {path}; run `git submodule update --init`")
        scheme = "dark" if "reversed" in src else "light"
        table = grid(path, scheme)
        # The dark mark starts hidden; the dark-mode rules show it.
        if "fl-dark-img" in classes:
            table = table.replace('<table ', '<table class="fl-dark-img" ', 1).replace('style="', 'style="display:none;', 1)
        else:
            table = table.replace('<table ', '<table class="fl-light-img" ', 1)
        return table

    return re.sub(r'<img class="([^"]+)" src="(assets/[^"]+\.png)"[^>]*>', inline, SOURCE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    built = build()
    if "--check" in sys.argv:
        sys.exit(0 if BUILT.read_text(encoding="utf-8") == built else "passwordless-email.html is stale; run scripts/build-passwordless-email.py")
    BUILT.write_text(built, encoding="utf-8")
