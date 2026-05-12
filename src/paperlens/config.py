"""Default configuration values for PaperLens."""

from __future__ import annotations

from pathlib import Path

DEFAULT_LIBRARY_DIR = Path("library")

DEFAULT_RUBRIC_UPDATE = {
    "mode": "refresh-if-stale",
    "default_stale_after_days": 90,
    "journal_family_stale_after_days": 180,
    "publisher_family_stale_after_days": 180,
    "strict_latest_on_submission_review": True,
}

