#!/usr/bin/env python3
"""Build passwordless-email.html from src/passwordless-email.html.

Every `<img src="assets/...png">` becomes a table of 1 px coloured cells read
from that PNG in the assets submodule. The email holds no image and loads
nothing, so it shows in every client, Gmail and Outlook included. `--check`
fails when the built file is stale.
"""
import re
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "passwordless-email.html"
BUILT = ROOT / "passwordless-email.html"
PAPER = {"light": (255, 255, 255), "dark": (17, 17, 17)}  # the email's paper colours
SCALE = 2  # source pixels per cell; 48 px icons become 24 px marks
LEVELS = 4  # coverage steps; fewer steps keep the email small (Gmail clips at 102 KB)


def decode_png(data: bytes):
    """Return (width, height, rows of RGBA tuples) for an 8-bit, non-interlaced RGBA PNG."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    pos, idat, width = 8, b"", 0
    while pos < len(data):
        size, kind = struct.unpack(">I4s", data[pos : pos + 8])
        body = data[pos + 8 : pos + 8 + size]
        if kind == b"IHDR":
            width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
            assert (depth, color, interlace) == (8, 6, 0), "need 8-bit RGBA, not interlaced"
        elif kind == b"IDAT":
            idat += body
        pos += 12 + size
    raw, stride, rows, prev = zlib.decompress(idat), width * 4, [], bytearray(width * 4)
    for y in range(height):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - 4] if i >= 4 else 0
            b, c = prev[i], (prev[i - 4] if i >= 4 else 0)
            if f == 1: line[i] = (line[i] + a) & 255
            elif f == 2: line[i] = (line[i] + b) & 255
            elif f == 3: line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([tuple(line[x : x + 4]) for x in range(0, stride, 4)])
        prev = line
    return width, height, rows


def grid(path: Path, scheme: str) -> str:
    """A table that draws the PNG: one row per cell row, equal colours merged into one td."""
    width, height, px = decode_png(path.read_bytes())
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
