"""Export PaperLens artifacts without writing to external systems."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from paperlens.library import PaperRecord, paper_directory


EXPORT_FORMATS = ["json", "markdown-card", "wiki-snippet", "shared-card"]


def export_paper(library: Path, record: PaperRecord, *, fmt: str) -> str:
    if fmt not in EXPORT_FORMATS:
        raise ValueError(f"unsupported export format: {fmt}")
    paper_dir = paper_directory(library, record)
    card = _read_card(paper_dir)
    metadata = _read_metadata(paper_dir, record)
    if fmt == "json":
        return json.dumps({"metadata": metadata, "paper_card": card}, ensure_ascii=False, indent=2) + "\n"
    if fmt == "markdown-card":
        return _markdown_card(metadata, card)
    if fmt == "wiki-snippet":
        return _wiki_snippet(metadata, card)
    if fmt == "shared-card":
        return _shared_card(metadata, card)
    raise AssertionError(fmt)


def _read_card(paper_dir: Path) -> dict[str, Any]:
    card_path = paper_dir / "cards" / "paper_card.json"
    if not card_path.exists():
        return {}
    return json.loads(card_path.read_text(encoding="utf-8"))


def _read_metadata(paper_dir: Path, record: PaperRecord) -> dict[str, Any]:
    metadata_path = paper_dir / "metadata.json"
    if metadata_path.exists():
        return json.loads(metadata_path.read_text(encoding="utf-8"))
    return record.to_dict()


def _markdown_card(metadata: dict[str, Any], card: dict[str, Any]) -> str:
    title = metadata.get("title", "Untitled")
    return (
        f"# {title}\n\n"
        f"- Paper ID: `{metadata.get('paper_id', 'not found')}`\n"
        f"- arXiv: `{metadata.get('arxiv_id') or 'not found'}`\n"
        f"- DOI: `{metadata.get('doi') or 'not found'}`\n\n"
        "## Summary\n\n"
        f"{card.get('summary') or 'not found'}\n"
    )


def _wiki_snippet(metadata: dict[str, Any], card: dict[str, Any]) -> str:
    title = str(metadata.get("title", "Untitled")).replace("|", "\\|")
    paper_id = metadata.get("paper_id", "not found")
    summary = str(card.get("summary") or "not found").replace("\n", " ").replace("|", "\\|")
    link = _best_link(metadata)
    return (
        "| Paper | Link | Category | Covers | Project relevance | Risk / gap | PaperLens ID |\n"
        "|---|---|---|---|---|---|---|\n"
        f"| {title} | {link} | paper | {summary} | to assess | to assess | {paper_id} |\n"
    )


def _shared_card(metadata: dict[str, Any], card: dict[str, Any]) -> str:
    title = metadata.get("title", "Untitled")
    return (
        f"# Shared Candidate: {title}\n\n"
        "Status: proposal only. Do not promote without user confirmation.\n\n"
        f"- PaperLens ID: `{metadata.get('paper_id', 'not found')}`\n"
        f"- Link: {_best_link(metadata)}\n\n"
        "## Reusable Summary\n\n"
        f"{card.get('summary') or 'not found'}\n\n"
        "## Promotion Rationale\n\n"
        "to assess\n"
    )


def _best_link(metadata: dict[str, Any]) -> str:
    if metadata.get("url"):
        return str(metadata["url"])
    if metadata.get("arxiv_id"):
        return f"https://arxiv.org/abs/{metadata['arxiv_id']}"
    if metadata.get("doi"):
        return f"https://doi.org/{metadata['doi']}"
    return "not found"

