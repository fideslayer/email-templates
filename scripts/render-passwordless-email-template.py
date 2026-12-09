#!/usr/bin/env python3
"""Render the managed Auth0 passwordless-email template into reviewable evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "passwordless-email.html"
DEFAULT_SCREENSHOT = ROOT / "evidence/passwordless-email.png"
DEFAULT_METADATA = ROOT / "evidence/passwordless-email.json"
CHROMIUM_CANDIDATES = (
    "CHROMIUM_BIN",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "chromium",
    "chromium-browser",
    "google-chrome",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chromium() -> str:
    for candidate in CHROMIUM_CANDIDATES:
        if candidate == "CHROMIUM_BIN":
            configured = __import__("os").environ.get(candidate)
            if configured:
                return configured
            continue
        found = shutil.which(candidate) if "/" not in candidate else candidate
        if found and Path(found).is_file():
            return found
    raise RuntimeError("Chromium is required; set CHROMIUM_BIN or install Chromium/Google Chrome.")


def render(screenshot: Path, metadata: Path) -> None:
    source = TEMPLATE.read_text(encoding="utf-8")
    # Render the code branch of each `send` conditional; the link branch shares the layout.
    source = re.sub(
        r'{% if send == "link" %}.*?{% else %}(.*?){% endif %}', r"\1", source, flags=re.S
    )
    rendered = (
        source.replace("{{ application.name }}", "FidesLayer")
        .replace("{{ code }}", "123456")
    )
    screenshot.parent.mkdir(parents=True, exist_ok=True)
    metadata.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fideslayer-email-") as temporary:
        rendered_path = Path(temporary) / "passwordless-email.preview.html"
        rendered_path.write_text(rendered, encoding="utf-8")
        subprocess.run(
            [
                chromium(),
                "--headless",
                "--disable-gpu",
                "--hide-scrollbars",
                "--screenshot=" + str(screenshot),
                "--window-size=720,650",
                rendered_path.as_uri(),
            ],
            check=True,
        )
    metadata.write_text(
        json.dumps(
            {
                "template": str(TEMPLATE.relative_to(ROOT)),
                "template_sha256": sha256(TEMPLATE),
                "screenshot": str(screenshot.relative_to(ROOT)),
                "screenshot_sha256": sha256(screenshot),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def verify(screenshot: Path, metadata: Path) -> None:
    if not screenshot.is_file() or not metadata.is_file():
        raise RuntimeError("Missing screenshot evidence; run scripts/render-passwordless-email-template.py.")
    recorded = json.loads(metadata.read_text(encoding="utf-8"))
    expected = {
        "template": str(TEMPLATE.relative_to(ROOT)),
        "template_sha256": sha256(TEMPLATE),
        "screenshot": str(screenshot.relative_to(ROOT)),
        "screenshot_sha256": sha256(screenshot),
    }
    if recorded != expected:
        raise RuntimeError("Stale screenshot evidence; run scripts/render-passwordless-email-template.py and commit both evidence files.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--output", type=Path, default=DEFAULT_SCREENSHOT)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA)
    args = parser.parse_args()
    if args.verify:
        verify(args.output, args.metadata)
    else:
        render(args.output, args.metadata)


if __name__ == "__main__":
    main()
