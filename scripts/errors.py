"""Typed errors for the email-template scripts.

Each message keeps the text the scripts printed before, so callers and tests
match a type, not a text.
"""

from pathlib import Path


class EmailTemplateError(RuntimeError):
    """A known fault in the email-template scripts."""


class ChromiumMissingError(EmailTemplateError):
    def __init__(self) -> None:
        super().__init__("Chromium is required; set CHROMIUM_BIN or install Chromium/Google Chrome.")


class EvidenceMissingError(EmailTemplateError):
    def __init__(self, script: str) -> None:
        super().__init__(f"Missing screenshot evidence; run {script}.")


class EvidenceStaleError(EmailTemplateError):
    def __init__(self, script: str) -> None:
        super().__init__(f"Stale screenshot evidence; run {script} and commit the evidence files.")


class AssetMissingError(EmailTemplateError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"missing {path}; run `git submodule update --init`")


class LogoCellsStaleError(EmailTemplateError):
    def __init__(self, name: str) -> None:
        super().__init__(f"{name} logo cells are stale; run scripts/build-passwordless-email.py")
