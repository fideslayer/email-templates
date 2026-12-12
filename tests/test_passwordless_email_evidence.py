#!/usr/bin/env python3
"""Regression tests for passwordless-email screenshot evidence freshness."""

from __future__ import annotations

import importlib.util
import json
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts/render-passwordless-email-template.py"
SPEC = importlib.util.spec_from_file_location("passwordless_email_evidence", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
EVIDENCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVIDENCE)


class PasswordlessEmailEvidenceTests(unittest.TestCase):
    def test_committed_evidence_matches_the_template_and_screenshot(self) -> None:
        EVIDENCE.verify(EVIDENCE.DEFAULT_SCREENSHOT, EVIDENCE.DEFAULT_METADATA)

    def test_verify_rejects_metadata_with_a_stale_template_hash(self) -> None:
        metadata = json.loads(EVIDENCE.DEFAULT_METADATA.read_text(encoding="utf-8"))
        metadata["template_sha256"] = "stale"
        with tempfile.TemporaryDirectory() as temporary:
            metadata_path = Path(temporary) / "passwordless-email.json"
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Stale screenshot evidence"):
                EVIDENCE.verify(EVIDENCE.DEFAULT_SCREENSHOT, metadata_path)

    def test_verify_rejects_missing_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            missing = Path(temporary) / "missing.png"
            with self.assertRaisesRegex(RuntimeError, "Missing screenshot evidence"):
                EVIDENCE.verify(missing, EVIDENCE.DEFAULT_METADATA)


class PasswordlessEmailCodeTests(unittest.TestCase):
    """The one-time code is the only digit run in the code email's visible text."""

    CODE = "123456"

    def test_the_only_digits_in_the_code_email_are_the_code(self) -> None:
        source = (ROOT / "passwordless-email.html").read_text(encoding="utf-8")
        # Same branch selection as scripts/render-passwordless-email-template.py.
        source = re.sub(r'{% if send == "link" %}.*?{% else %}(.*?){% endif %}', r"\1", source, flags=re.S)
        rendered = source.replace("{{ application.name }}", "FidesLayer").replace("{{ code }}", self.CODE)
        collector = TextCollector()
        collector.feed(rendered)
        digit_runs = re.findall(r"\d+", "".join(collector.text))
        self.assertTrue(digit_runs)
        self.assertEqual(set(digit_runs), {self.CODE})


class TextCollector(HTMLParser):
    """Collects text outside <style>, <script> and <title> elements."""

    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self._skipped = 0

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        if tag in {"style", "script", "title"}:
            self._skipped += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"style", "script", "title"} and self._skipped:
            self._skipped -= 1

    def handle_data(self, data: str) -> None:
        if not self._skipped:
            self.text.append(data)


if __name__ == "__main__":
    unittest.main()
