#!/usr/bin/env python3
"""Regression tests for passwordless-email screenshot evidence freshness."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from errors import AssetMissingError, EvidenceMissingError, EvidenceStaleError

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

BUILD_SPEC = importlib.util.spec_from_file_location("build_passwordless_email", ROOT / "scripts/build-passwordless-email.py")
assert BUILD_SPEC is not None and BUILD_SPEC.loader is not None
BUILD = importlib.util.module_from_spec(BUILD_SPEC)
BUILD_SPEC.loader.exec_module(BUILD)


INVITE_SPEC = importlib.util.spec_from_file_location("workspace_invite_evidence", ROOT / "scripts/render-workspace-invite-template.py")
assert INVITE_SPEC is not None and INVITE_SPEC.loader is not None
INVITE = importlib.util.module_from_spec(INVITE_SPEC)
INVITE_SPEC.loader.exec_module(INVITE)


class WorkspaceInviteTests(unittest.TestCase):
    def test_committed_evidence_matches_the_template(self) -> None:
        INVITE.verify(INVITE.EVIDENCE_DIR, INVITE.METADATA)

    def test_every_placeholder_is_filled_by_the_sample(self) -> None:
        for scheme in ("light", "dark"):
            self.assertNotIn("{{", INVITE.source_for(scheme))
            self.assertNotIn("{%", INVITE.source_for(scheme))

    def test_missing_invite_evidence_names_the_invite_script(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(EvidenceMissingError, "scripts/render-workspace-invite-template.py"):
                INVITE.verify(Path(temporary), INVITE.METADATA)


class PasswordlessEmailEvidenceTests(unittest.TestCase):
    def test_committed_evidence_matches_the_template_and_screenshots(self) -> None:
        EVIDENCE.verify(EVIDENCE.EVIDENCE_DIR, EVIDENCE.DEFAULT_METADATA)

    def test_matrix_covers_every_mode_scheme_and_device(self) -> None:
        self.assertEqual(len(EVIDENCE.cells()), 8)
        for cell in EVIDENCE.cells():
            self.assertTrue(EVIDENCE.screenshot_path(EVIDENCE.EVIDENCE_DIR, *cell).is_file())

    def test_verify_rejects_metadata_with_a_stale_template_hash(self) -> None:
        metadata = json.loads(EVIDENCE.DEFAULT_METADATA.read_text(encoding="utf-8"))
        metadata["template_sha256"] = "stale"
        with tempfile.TemporaryDirectory() as temporary:
            metadata_path = Path(temporary) / "passwordless-email.json"
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            with self.assertRaisesRegex(EvidenceStaleError, "Stale screenshot evidence"):
                EVIDENCE.verify(EVIDENCE.EVIDENCE_DIR, metadata_path)

    def test_verify_rejects_missing_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(EvidenceMissingError, "Missing screenshot evidence"):
                EVIDENCE.verify(Path(temporary), EVIDENCE.DEFAULT_METADATA)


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


class BuildPasswordlessEmailTests(unittest.TestCase):
    def test_grid_pads_an_image_whose_size_is_not_a_multiple_of_scale(self) -> None:
        from PIL import Image

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "odd.png"
            Image.new("RGBA", (5, 3), (0, 0, 0, 255)).save(path)
            table = BUILD.grid(path, "light")
        self.assertIn('width="3" height="2"', table)  # 5x3 px rounds up to 3x2 cells
        self.assertEqual(table.count("<tr>"), 2)

    def test_ink_colour_is_weighted_by_alpha(self) -> None:
        from PIL import Image

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "faint.png"
            # One solid black pixel and one almost transparent white pixel in a 2x2 cell.
            image = Image.new("RGBA", (2, 2), (0, 0, 0, 0))
            image.putpixel((0, 0), (0, 0, 0, 255))
            image.putpixel((1, 0), (255, 255, 255, 1))
            image.save(path)
            table = BUILD.grid(path, "light")
        self.assertIn('bgcolor="#aaaaaa"', table)  # an unweighted mean would give #d4d4d4

    def test_build_raises_asset_missing_for_an_absent_asset(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            email = Path(temporary) / "email.html"
            email.write_text("<!--logo assets/absent.png light--><!--/logo-->", encoding="utf-8")
            with self.assertRaisesRegex(AssetMissingError, "run `git submodule update --init`"):
                BUILD.build(email)

    def test_build_command_exits_with_the_asset_message_without_the_submodule(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)  # a copy of the repository without assets/
            shutil.copytree(ROOT / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            for name in ("passwordless-email.html", "workspace-invite.html"):
                shutil.copy(ROOT / name, root / name)
            result = subprocess.run(
                [sys.executable, str(root / "scripts/build-passwordless-email.py"), "--check"],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stderr, r"^missing .+/assets/\S+\.png; run `git submodule update --init`\n$")


if __name__ == "__main__":
    unittest.main()
