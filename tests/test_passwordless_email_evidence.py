#!/usr/bin/env python3
"""Regression tests for passwordless-email screenshot evidence freshness."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts/render-passwordless-email-template.py"
SPEC = importlib.util.spec_from_file_location("passwordless_email_evidence", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
EVIDENCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVIDENCE)

CHECKER_PATH = ROOT / "scripts/check-email-accessibility.py"
CHECKER_SPEC = importlib.util.spec_from_file_location("check_email_accessibility", CHECKER_PATH)
assert CHECKER_SPEC is not None and CHECKER_SPEC.loader is not None
CHECKER = importlib.util.module_from_spec(CHECKER_SPEC)
CHECKER_SPEC.loader.exec_module(CHECKER)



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


PRESENTATION = '<table role="presentation"><tr>{cell}</tr></table>'
HEADING = '<h1 style="font-size:16px;font-weight:700">Other</h1>'


def page(body: str) -> str:
    return f'<!doctype html><html lang="en"><head><title>Sign in</title></head><body>{body}</body></html>'


def failures_for(body: str) -> list[str]:
    failures, _ = CHECKER.check_markup(page(body))
    return failures


class CheckEmailAccessibilityTests(unittest.TestCase):
    def test_heading_with_inline_size_passes(self) -> None:
        self.assertEqual(failures_for(HEADING), [])

    def test_bold_cell_text_must_be_a_heading(self) -> None:
        body = PRESENTATION.format(cell='<td style="font-size:24px;font-weight:700">Sign in</td>') + HEADING
        self.assertTrue(any("not marked up as one: 'Sign in'" in f for f in failures_for(body)))

    def test_bold_span_inside_a_cell_is_checked(self) -> None:
        cell = '<td><span style="font-size:24px;font-weight:700">Sign in</span></td>'
        body = PRESENTATION.format(cell=cell) + HEADING
        self.assertTrue(any("not marked up as one: 'Sign in'" in f for f in failures_for(body)))

    def test_text_after_a_nested_cell_stays_in_the_outer_cell(self) -> None:
        inner = PRESENTATION.format(cell="<td>inner</td>")
        cell = f'<td style="font-size:24px;font-weight:700">{inner}Sign in</td>'
        body = PRESENTATION.format(cell=cell) + HEADING
        self.assertTrue(any("not marked up as one: 'Sign in'" in f for f in failures_for(body)))

    def test_heading_without_inline_size_fails(self) -> None:
        body = PRESENTATION.format(cell="<td>x</td>") + "<h1>Sign in</h1>"
        self.assertTrue(any("has no inline font-size" in f for f in failures_for(body)))

    def test_summary_does_not_exempt_a_layout_table(self) -> None:
        body = '<table summary="layout"><tr><td>x</td></tr></table>' + HEADING
        self.assertTrue(any("layout <table> is missing" in f for f in failures_for(body)))


if __name__ == "__main__":
    unittest.main()
