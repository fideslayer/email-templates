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


if __name__ == "__main__":
    unittest.main()
