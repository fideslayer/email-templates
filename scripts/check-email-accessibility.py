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

Contrast (1.4.3) is verified separately against the rendered screenshot
evidence, and anything needing human judgement stays a manual review.

Usage: python3 scripts/check-email-accessibility.py
"""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "passwordless-email.html"

# Bold text below this size is body copy or a label, not a heading candidate.
# Above it, the single most prominent run of text is treated as the document's
# heading: a brand wordmark set slightly larger than body copy is identity
# rather than structure, but the largest bold text in the message is what a
# sighted reader reads as its heading, so it has to be marked up as one.
HEADING_FONT_SIZE_PX = 20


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
        self._open_heading: str | None = None
        self._pending_cell: dict[str, str] | None = None
        self._heading_font_size = 0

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
            role = values.get("role", "")
            # A table used for layout must be exposed as presentational so it is
            # not announced as a data table with rows and columns.
            if role != "presentation" and "summary" not in values:
                self.failures.append(
                    "1.3.1 layout <table> is missing role=\"presentation\""
                )
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading_count += 1
            self._open_heading = tag
            size = re.search(r"font-size:\s*(\d+)px", style)
            self._heading_font_size = int(size.group(1)) if size else HEADING_FONT_SIZE_PX
        elif tag == "td":
            self._pending_cell = {"style": style}

        if values.get("tabindex", "").lstrip("+").isdigit():
            if int(values["tabindex"]) > 0:
                self.failures.append(
                    f"2.4.3 <{tag}> uses a positive tabindex, which overrides document order"
                )

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._open_heading = None
        elif tag == "td":
            self._pending_cell = None

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if not text:
            return
        if self._in_title:
            self.has_title = True
            return
        if self._open_heading is not None:
            self.prominent.append((self._heading_font_size, text, True))
            return
        # Bold text sitting directly in a cell rather than inside a heading
        # element conveys structure through styling alone.
        if self._pending_cell is not None:
            style = self._pending_cell["style"]
            size = re.search(r"font-size:\s*(\d+)px", style)
            weight = re.search(r"font-weight:\s*(\d+)", style)
            if (
                size
                and int(size.group(1)) >= HEADING_FONT_SIZE_PX
                and weight
                and int(weight.group(1)) >= 700
            ):
                self.prominent.append((int(size.group(1)), text, False))


def main() -> int:
    markup = TEMPLATE.read_text(encoding="utf-8")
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

    if failures:
        print(f"{TEMPLATE.relative_to(ROOT)} has accessibility failures:")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    print(
        f"{TEMPLATE.relative_to(ROOT)} passed WCAG A/AA markup checks "
        f"(lang={parser.language}, headings={parser.heading_count})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
