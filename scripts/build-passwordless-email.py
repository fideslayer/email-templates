#!/usr/bin/env python3
"""Fill the logo marks in passwordless-email.html and workspace-invite.html, the single sources of the emails.

Each `<!--logo assets/...png CLASS--><!--/logo-->` pair gets a table of 1 px
coloured cells drawn from that PNG in the assets submodule. The email holds no
image and loads nothing, so it shows in every client, Gmail and Outlook
included. Edit everything else in the file by hand. `--check` fails when the
cells are stale.
"""
import re
import sys
from pathlib import Path

from PIL import Image  # pip install pillow

sys.path.insert(0, str(Path(__file__).resolve().parent))
from errors import AssetMissingError, EmailTemplateError, LogoCellsStaleError

ROOT = Path(__file__).resolve().parent.parent
EMAILS = [ROOT / "passwordless-email.html", ROOT / "workspace-invite.html"]
PAPER = {"light": (255, 255, 255), "dark": (17, 17, 17)}  # the email's paper colours
SCALE = 2  # source pixels per cell; 48 px icons become 24 px marks
LEVELS = 4  # coverage steps; fewer steps keep the email small (Gmail clips at 102 KB)


def grid(path: Path, scheme: str) -> str:
    """A table that draws the PNG: one row per cell row, equal colours merged into one td."""
    img = Image.open(path).convert("RGBA")
    width, height = img.size
    cols, rows = -(-width // SCALE), -(-height // SCALE)  # round up; the edge pads with transparent pixels
    px = [[img.getpixel((x, y)) if x < width and y < height else (0, 0, 0, 0) for x in range(cols * SCALE)]
          for y in range(rows * SCALE)]
    paper, trs = PAPER[scheme], []
    for y in range(0, rows * SCALE, SCALE):
        cells = []
        for x in range(0, cols * SCALE, SCALE):
            block = [px[y + j][x + i] for j in range(SCALE) for i in range(SCALE)]
            cover = sum(p[3] for p in block) / (255 * len(block))
            step = round(cover * (LEVELS - 1))
            if step == 0:
                cells.append(None)
                continue
            alpha = sum(p[3] for p in block)  # step > 0 means alpha > 0
            ink = [sum(p[k] * p[3] for p in block) / alpha for k in range(3)]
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
    return (f'<table role="presentation" cellspacing="0" cellpadding="0" border="0" width="{cols}" height="{rows}" '
            f'style="width:{cols}px;height:{rows}px;font-size:0;line-height:0;">' + "".join(trs) + "</table>")


def build(email: Path) -> str:
    def fill(match: re.Match) -> str:
        attrs = match.group(1)  # the src and the classes, in either order
        src = re.search(r"assets/\S+\.png", attrs).group(0)
        classes = " ".join(word for word in attrs.split() if word != src)
        path = ROOT / src
        if not path.is_file():
            raise AssetMissingError(path)
        table = grid(path, "dark" if "fl-dark-img" in classes else "light")
        # The dark mark starts hidden; the dark-mode rules show it.
        table = table.replace("<table ", f'<table class="{classes}" ', 1)
        if "fl-dark-img" in classes:
            table = table.replace('style="', 'style="display:none;', 1)
        return f"<!--logo {attrs}-->{table}<!--/logo-->"

    return re.sub(r"<!--logo ([^>]*?assets/\S+\.png[^>]*?)-->.*?<!--/logo-->", fill, email.read_text(encoding="utf-8"), flags=re.S)


if __name__ == "__main__":
    try:
        for email in EMAILS:
            built = build(email)
            if "--check" in sys.argv:
                if email.read_text(encoding="utf-8") != built:
                    raise LogoCellsStaleError(email.name)
            else:
                email.write_text(built, encoding="utf-8")
    except EmailTemplateError as error:
        sys.exit(str(error))
