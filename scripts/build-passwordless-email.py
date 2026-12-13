#!/usr/bin/env python3
"""Build passwordless-email.html from src/passwordless-email.html.

Every `assets/...` image path becomes a base64 data URI read from the assets
submodule, so the email loads nothing from the network. `--check` fails when
the built file is stale.
"""
import base64
import mimetypes
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "passwordless-email.html"
BUILT = ROOT / "passwordless-email.html"


def build() -> str:
    def inline(match: re.Match) -> str:
        path = ROOT / match.group(1)
        if not path.is_file():
            sys.exit(f"missing {path}; run `git submodule update --init`")
        mime = mimetypes.guess_type(path.name)[0]
        if not (mime and mime.startswith("image/")):
            sys.exit(f"{path} is not an image type")
        return f'src="data:{mime};base64,' + base64.b64encode(path.read_bytes()).decode() + '"'

    return re.sub(r'src="(assets/[^"]+)"', inline, SOURCE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    built = build()
    if "--check" in sys.argv:
        sys.exit(0 if BUILT.read_text(encoding="utf-8") == built else "passwordless-email.html is stale; run scripts/build-passwordless-email.py")
    BUILT.write_text(built, encoding="utf-8")
