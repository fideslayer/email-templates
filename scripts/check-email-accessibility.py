#!/usr/bin/env python3
"""Check the managed Auth0 email template against WCAG 2.1 A/AA criteria.

This template is user-facing markup, and it is
sent to every person who signs in. The checks here cover the criteria that
static markup can settle:

  1.1.1 Non-text Content        - images carry a text alternative
  1.3.1 Info and Relationships  - visual headings use heading markup, and
                                  layout tables are marked presentational
  2.4.2 Page Titled             - the document has a title
  3.1.1 Language of Page        - the document declares its language

Contrast (1.4.3) is not checked here. Check it by hand against the template
colours. The screenshot evidence only proves that the render did not change.
Anything else needing human judgement stays a manual review.

Usage: python3 scripts/check-email-accessibility.py
"""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = [ROOT / "passwordless-email.html", ROOT / "workspace-invite.html"]

# Bold text below this size is body copy or a label, not a heading candidate.
# Above it, the single most prominent run of text is treated as the document's
# heading: a brand wordmark set slightly larger than body copy is identity
# rather than structure, but the largest bold text in the message is what a
# sighted reader reads as its heading, so it has to be marked up as one.
PROMINENT_FONT_SIZE_PX = 20
BOLD_WEIGHT = 700
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
# Elements that never get a closing tag, so they never open a scope.
VOID_ELEMENTS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def declared(open_elements: list[tuple[str, str]], pattern: str) -> int | None:
    """Return the nearest declared value, as CSS inheritance resolves it."""
    for _, style in reversed(open_elements):
        match = re.search(pattern, style)
        if match:
            return int(match.group(1))
    return None


class TemplateParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.failures: list[str] = []
        self.language: str | None = None
        self.has_title = False
        self.heading_count = 0
        # Every run of prominent bold text, as (font size, text, is a heading).
        self.prominent: list[tuple[int, str, bool]] = []
        self._in_title = False
        # Open elements, innermost last, as (tag, inline style). A closing tag
        # closes its nearest matching open element, so text after a nested
        # </td> still belongs to the outer cell.
        self._open: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        values = {name: (value or "") for name, value in attributes}
        style = values.get("style", "")

        if tag == "html":
            self.language = values.get("lang")
        elif tag == "title":
            self._in_title = True
        elif tag == "img":
            if "alt" not in values:
                self.failures.append(
                    f"1.1.1 <img src={values.get('src', '?')!r} has no alt attribute"
                )
        elif tag == "table":
            # A table used for layout must be exposed as presentational so it is
            # not announced as a data table with rows and columns.
            if values.get("role", "") != "presentation":
                self.failures.append(
                    "1.3.1 layout <table> is missing role=\"presentation\""
                )
        elif tag in HEADINGS:
            self.heading_count += 1
            # A heading's size comes from its own style only: the client's
            # default applies otherwise, and the checker must not guess it.
            if not re.search(r"font-size:\s*\d+px", style):
                self.failures.append(
                    f"1.3.1 <{tag}> has no inline font-size, so its prominence cannot be checked"
                )

        if values.get("tabindex", "").lstrip("+").isdigit():
            if int(values["tabindex"]) > 0:
                self.failures.append(
                    f"2.4.3 <{tag}> uses a positive tabindex, which overrides document order"
                )

        if tag not in VOID_ELEMENTS:
            self._open.append((tag, style))

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        for index in range(len(self._open) - 1, -1, -1):
            if self._open[index][0] == tag:
                del self._open[index:]
                break

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if not text:
            return
        if self._in_title:
            self.has_title = True
            return
        heading_style = next(
            (style for tag, style in reversed(self._open) if tag in HEADINGS), None
        )
        if heading_style is not None:
            size = re.search(r"font-size:\s*(\d+)px", heading_style)
            if size:
                self.prominent.append((int(size.group(1)), text, True))
            return
        # Bold text styled as a heading, in any element, conveys structure
        # through styling alone. Size and weight are inherited from ancestors.
        size = declared(self._open, r"font-size:\s*(\d+)px")
        weight = declared(self._open, r"font-weight:\s*(\d+)")
        if (
            size is not None
            and size >= PROMINENT_FONT_SIZE_PX
            and weight is not None
            and weight >= BOLD_WEIGHT
        ):
            self.prominent.append((size, text, False))


def check_markup(markup: str) -> tuple[list[str], TemplateParser]:
    parser = TemplateParser()
    parser.feed(markup)

    failures = list(parser.failures)

    if not parser.language:
        failures.append("3.1.1 <html> is missing a lang attribute")
    if not parser.has_title:
        failures.append("2.4.2 the document has no non-empty <title>")
    if parser.heading_count == 0:
        failures.append("1.3.1 the document has no heading element")

    # The most prominent text in the message is what a sighted reader takes as
    # its heading, so that is what must carry heading markup.
    if parser.prominent:
        largest = max(size for size, _, _ in parser.prominent)
        for size, text, is_heading in parser.prominent:
            if size == largest and not is_heading:
                failures.append(
                    "1.3.1 the most prominent text is styled as a heading but is "
                    f"not marked up as one: {text!r} ({size}px)"
                )

    return failures, parser


def main() -> int:
    status = 0
    for template in TEMPLATES:
        failures, parser = check_markup(template.read_text(encoding="utf-8"))
        if failures:
            print(f"{template.relative_to(ROOT)} has accessibility failures:")
            for failure in failures:
                print(f"  - {failure}")
            status = 1
            continue
        print(
            f"{template.relative_to(ROOT)} passed WCAG A/AA markup checks "
            f"(lang={parser.language}, headings={parser.heading_count})."
        )
    return status


if __name__ == "__main__":
    sys.exit(main())
