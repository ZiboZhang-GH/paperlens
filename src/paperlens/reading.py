"""Offline reading artifact generation.

The current implementation is intentionally extractive and deterministic. It
creates stable artifacts and report structure before LLM backends are added.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from paperlens.library import PaperRecord, paper_directory
from paperlens.llm import complete
from paperlens.rubrics import check_rubric
from paperlens.search import query_library


STANDARD_SECTIONS = [
    ("01_problem_motivation.md", "Research Problem and Motivation"),
    ("02_core_method.md", "Core Method"),
    ("03_experiments.md", "Experimental Design and Results"),
    ("04_related_work_comparison.md", "Related-Work Comparison"),
    ("05_limitations_future.md", "Limitations and Future Work"),
    ("06_personal_takeaways.md", "Personal Evaluation and Research Inspiration"),
]


@dataclass(frozen=True)
class ReadResult:
    mode: str
    status: str
    outputs: list[str]
    warnings: list[str]


def generate_reading(
    library: Path,
    record: PaperRecord,
    *,
    mode: str,
    profile: str = "default",
    confidential: bool = False,
    generator: str = "offline",
    venue: str = "",
) -> ReadResult:
    if mode not in {"quick", "standard", "deep"}:
        raise ValueError(f"offline generator does not support mode: {mode}")
    if generator not in {"offline", "llm"}:
        raise ValueError(f"unsupported generator: {generator}")
    paper_dir = paper_directory(library, record)
    document = _read_document(paper_dir)
    warnings = list(document.get("warnings", []))
    text = str(document.get("text", "")).strip()
    if not text:
        warnings.append("parsed document has no text; generated report is metadata-only")

    outputs: list[str] = []
    if generator == "llm":
        outputs.extend(
            _write_llm_quick(
                paper_dir,
                record,
                document,
                profile=profile,
                confidential=confidential,
            )
        )
        if mode in {"standard", "deep"}:
            outputs.extend(
                _write_llm_standard(
                    paper_dir,
                    record,
                    document,
                    profile=profile,
                    confidential=confidential,
                )
            )
        if mode == "deep":
            outputs.extend(
                _write_deep(
                    paper_dir,
                    record,
                    document,
                    profile=profile,
                    warnings=warnings,
                    confidential=confidential,
                    venue=venue,
                )
            )
        _write_run_manifest(
            paper_dir,
            record,
            mode=mode,
            profile=profile,
            confidential=confidential,
            outputs=outputs,
            warnings=warnings,
            generator="llm",
            venue=venue,
        )
        return ReadResult(mode=mode, status="ok", outputs=outputs, warnings=warnings)

    outputs.extend(
        _write_quick(
            paper_dir,
            record,
            document,
            profile=profile,
            warnings=warnings,
            confidential=confidential,
        )
    )
    if mode in {"standard", "deep"}:
        outputs.extend(
            _write_standard(
                library,
                paper_dir,
                record,
                document,
                profile=profile,
                warnings=warnings,
            )
        )
    if mode == "deep":
        outputs.extend(
            _write_deep(
                paper_dir,
                record,
                document,
                profile=profile,
                warnings=warnings,
                confidential=confidential,
                venue=venue,
            )
        )

    _write_run_manifest(
        paper_dir,
        record,
        mode=mode,
        profile=profile,
        confidential=confidential,
        outputs=outputs,
        warnings=warnings,
        generator="offline-extractive",
        venue=venue,
    )
    return ReadResult(mode=mode, status="ok", outputs=outputs, warnings=warnings)


def _write_quick(
    paper_dir: Path,
    record: PaperRecord,
    document: dict[str, Any],
    *,
    profile: str,
    warnings: list[str],
    confidential: bool,
    venue: str = "",
) -> list[str]:
    report_dir = paper_dir / "report"
    cards_dir = paper_dir / "cards"
    report_dir.mkdir(parents=True, exist_ok=True)
    cards_dir.mkdir(parents=True, exist_ok=True)

    text = str(document.get("text", "")).strip()
    excerpt = _excerpt(text)
    evidence = _evidence_pointer(document)
    card = {
        "schema_version": "0.1",
        "paper_id": record.paper_id,
        "title": record.title,
        "arxiv_id": record.arxiv_id,
        "doi": record.doi,
        "profile": profile,
        "confidential": confidential,
        "summary": excerpt or "unclear",
        "evidence": [evidence] if evidence else [],
        "warnings": warnings,
        "generator": "offline-extractive",
    }
    (cards_dir / "paper_card.json").write_text(
        json.dumps(card, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    markdown = (
        f"# Quick Read: {record.title}\n\n"
        f"- Paper ID: `{record.paper_id}`\n"
        f"- arXiv: `{record.arxiv_id or 'not found'}`\n"
        f"- DOI: `{record.doi or 'not found'}`\n"
        f"- Profile: `{profile}`\n"
        f"- Confidential: `{str(confidential).lower()}`\n"
        f"- Generator: `offline-extractive`\n\n"
        "## Summary\n\n"
        f"{excerpt or 'unclear'}\n\n"
        "## Evidence\n\n"
        f"{evidence or 'not found'}\n\n"
        "## Warnings\n\n"
        f"{_warnings_markdown(warnings)}"
    )
    (report_dir / "00_quick.md").write_text(markdown, encoding="utf-8")
    return ["cards/paper_card.json", "report/00_quick.md"]


def _write_standard(
    library: Path,
    paper_dir: Path,
    record: PaperRecord,
    document: dict[str, Any],
    *,
    profile: str,
    warnings: list[str],
) -> list[str]:
    report_dir = paper_dir / "report"
    report_dir.mkdir(parents=True, exist_ok=True)
    text = str(document.get("text", "")).strip()
    excerpt = _excerpt(text, max_chars=1200)
    evidence = _evidence_pointer(document) or "not found"
    related_context = _related_context_markdown(library, record)
    outputs: list[str] = []
    full_parts = [f"# Standard Report: {record.title}\n"]

    for filename, title in STANDARD_SECTIONS:
        section_related_context = related_context if filename == "04_related_work_comparison.md" else ""
        body = _section_body(
            title=title,
            record=record,
            profile=profile,
            excerpt=excerpt,
            evidence=evidence,
            warnings=warnings,
            related_context=section_related_context,
        )
        (report_dir / filename).write_text(body, encoding="utf-8")
        outputs.append(f"report/{filename}")
        full_parts.append(body)

    full_report = "\n\n---\n\n".join(full_parts)
    (report_dir / "FULL_REPORT.md").write_text(full_report, encoding="utf-8")
    outputs.append("report/FULL_REPORT.md")
    return outputs


def _section_body(
    *,
    title: str,
    record: PaperRecord,
    profile: str,
    excerpt: str,
    evidence: str,
    warnings: list[str],
    related_context: str = "",
) -> str:
    related_block = ""
    if related_context:
        related_block = "## Local PaperLens Context\n\n" f"{related_context}\n\n"
    return (
        f"# {title}\n\n"
        f"- Paper ID: `{record.paper_id}`\n"
        f"- Profile: `{profile}`\n"
        f"- Generator: `offline-extractive`\n\n"
        "## Draft\n\n"
        "This offline draft preserves the report structure before LLM-backed "
        "analysis is configured. Treat it as a placeholder, not as a final "
        "interpretive reading.\n\n"
        f"{excerpt or 'unclear'}\n\n"
        f"{related_block}"
        "## Evidence\n\n"
        f"{evidence}\n\n"
        "## Missing Analysis\n\n"
        "- LLM-backed interpretation: not configured\n"
        "- Section-specific reasoning: not configured\n"
        "- Minimum length enforcement: pending LLM backend\n\n"
        "## Warnings\n\n"
        f"{_warnings_markdown(warnings)}"
    )


def _related_context_markdown(library: Path, record: PaperRecord) -> str:
    query = " ".join([record.title, record.abstract, " ".join(record.tags)]).strip()
    results = [
        result
        for result in query_library(library, query, limit=6, include_confidential=False)
        if result.paper_id != record.paper_id
    ][:5]
    if not results:
        return "No prior PaperLens context found."
    return "\n".join(
        f"- `{result.paper_id}` {result.title} ({result.reason})"
        for result in results
    )


def _write_deep(
    paper_dir: Path,
    record: PaperRecord,
    document: dict[str, Any],
    *,
    profile: str,
    warnings: list[str],
    confidential: bool,
    venue: str = "",
) -> list[str]:
    cards_dir = paper_dir / "cards"
    report_dir = paper_dir / "report"
    cards_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    evidence = _evidence_pointer(document) or "not found"
    excerpt = _excerpt(str(document.get("text", "")).strip(), max_chars=900)
    artifacts = {
        "claims.json": {
            "schema_version": "0.1",
            "paper_id": record.paper_id,
            "claims": [
                {
                    "claim": "unclear",
                    "evidence": [evidence] if evidence != "not found" else [],
                    "risk": "LLM-backed claim extraction not configured",
                }
            ],
        },
        "experiments.json": {
            "schema_version": "0.1",
            "paper_id": record.paper_id,
            "experiments": [],
            "notes": "LLM-backed experiment extraction not configured",
        },
        "formulas.json": {
            "schema_version": "0.1",
            "paper_id": record.paper_id,
            "formulas": [],
            "notes": "LLM-backed formula extraction not configured",
        },
        "methods.json": {
            "schema_version": "0.1",
            "paper_id": record.paper_id,
            "methods": [],
            "notes": "LLM-backed method extraction not configured",
        },
    }
    outputs = []
    for filename, payload in artifacts.items():
        (cards_dir / filename).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        outputs.append(f"cards/{filename}")

    report_name = f"07_{profile.replace('-', '_')}_profile.md"
    (report_dir / report_name).write_text(
        _profile_report(
            profile=profile,
            record=record,
            excerpt=excerpt,
            evidence=evidence,
            warnings=warnings,
            confidential=confidential,
            venue=venue,
        ),
        encoding="utf-8",
    )
    outputs.append(f"report/{report_name}")
    return outputs


def _write_llm_quick(
    paper_dir: Path,
    record: PaperRecord,
    document: dict[str, Any],
    *,
    profile: str,
    confidential: bool,
) -> list[str]:
    report_dir = paper_dir / "report"
    cards_dir = paper_dir / "cards"
    report_dir.mkdir(parents=True, exist_ok=True)
    cards_dir.mkdir(parents=True, exist_ok=True)
    text = _excerpt(str(document.get("text", "")), max_chars=8000)
    system = "You are PaperLens, an auditable research paper reading assistant."
    user = (
        "Generate a concise paper card. Separate paper claims from your own "
        "judgment. Mark missing details as not found.\n\n"
        f"Title: {record.title}\n"
        f"Profile: {profile}\n"
        f"Confidential: {confidential}\n\n"
        f"Parsed text:\n{text}"
    )
    summary = complete(system, user, max_tokens=1800)
    evidence = _evidence_pointer(document)
    card = {
        "schema_version": "0.1",
        "paper_id": record.paper_id,
        "title": record.title,
        "arxiv_id": record.arxiv_id,
        "doi": record.doi,
        "profile": profile,
        "confidential": confidential,
        "summary": summary,
        "evidence": [evidence] if evidence else [],
        "warnings": list(document.get("warnings", [])),
        "generator": "llm",
    }
    (cards_dir / "paper_card.json").write_text(
        json.dumps(card, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (report_dir / "00_quick.md").write_text(
        f"# Quick Read: {record.title}\n\n{summary}\n",
        encoding="utf-8",
    )
    return ["cards/paper_card.json", "report/00_quick.md"]


def _write_llm_standard(
    paper_dir: Path,
    record: PaperRecord,
    document: dict[str, Any],
    *,
    profile: str,
    confidential: bool,
) -> list[str]:
    report_dir = paper_dir / "report"
    report_dir.mkdir(parents=True, exist_ok=True)
    text = _excerpt(str(document.get("text", "")), max_chars=12000)
    outputs: list[str] = []
    full_parts = [f"# Standard Report: {record.title}\n"]
    for index, (filename, title) in enumerate(STANDARD_SECTIONS, start=1):
        system = (
            "You are PaperLens, an auditable research paper reading assistant. "
            "Use evidence from the parsed text. Mark missing details as not found."
        )
        user = (
            f"Write section {index}: {title}.\n"
            f"Title: {record.title}\n"
            f"Profile: {profile}\n"
            f"Confidential: {confidential}\n"
            "Include evidence pointers when possible and separate paper claims "
            "from your own evaluation.\n\n"
            f"Parsed text:\n{text}"
        )
        body = complete(system, user, max_tokens=3500)
        markdown = f"# {title}\n\n{body}\n"
        (report_dir / filename).write_text(markdown, encoding="utf-8")
        outputs.append(f"report/{filename}")
        full_parts.append(markdown)
    (report_dir / "FULL_REPORT.md").write_text(
        "\n\n---\n\n".join(full_parts),
        encoding="utf-8",
    )
    outputs.append("report/FULL_REPORT.md")
    return outputs


def _profile_report(
    *,
    profile: str,
    record: PaperRecord,
    excerpt: str,
    evidence: str,
    warnings: list[str],
    confidential: bool,
    venue: str = "",
) -> str:
    rubric = check_rubric(venue or "generic-conference") if profile == "reviewer" else None
    common = (
        f"# {profile.title()} Profile: {record.title}\n\n"
        f"- Paper ID: `{record.paper_id}`\n"
        f"- Confidential: `{str(confidential).lower()}`\n"
        "- Generator: `offline-extractive`\n\n"
        "## Evidence\n\n"
        f"{evidence}\n\n"
        "## Extractive Context\n\n"
        f"{excerpt or 'unclear'}\n\n"
    )
    if profile == "reviewer":
        rubric_block = _rubric_markdown(rubric)
        body = (
            f"{rubric_block}"
            "## Simulated Review Scaffold\n\n"
            "- Summary: pending LLM-backed reviewer analysis\n"
            "- Strengths: pending\n"
            "- Weaknesses: pending\n"
            "- Questions for authors: pending\n"
            "- Score recommendation: not assigned\n"
            "- Confidence: not assigned\n\n"
            "## Generated-Prose Risk Audit\n\n"
            "No reliable AI-authorship detection is performed. The future audit "
            "will report observable template-prose risks and revision advice.\n\n"
            "## Editing Policy\n\n"
            "This profile diagnoses and recommends only; it does not edit source text.\n\n"
        )
    elif profile == "reproduction":
        body = (
            "## Reproduction Scaffold\n\n"
            "- Data requirements: pending\n"
            "- Baselines and metrics: pending\n"
            "- Code availability: pending\n"
            "- Compute and engineering risks: pending\n\n"
        )
    elif profile == "idea":
        body = (
            "## Idea Scaffold\n\n"
            "- Transferable mechanisms: pending\n"
            "- Gaps: pending\n"
            "- Follow-up experiments: pending\n"
            "- Novelty risks: pending\n\n"
        )
    elif profile == "related-work":
        body = (
            "## Related-Work Scaffold\n\n"
            "- Closest papers: pending local-library comparison\n"
            "- Citation angle: pending\n"
            "- Novelty risk: pending\n\n"
        )
    else:
        body = (
            "## Deep Scaffold\n\n"
            "- Claims: see `cards/claims.json`\n"
            "- Experiments: see `cards/experiments.json`\n"
            "- Formulas: see `cards/formulas.json`\n"
            "- Methods: see `cards/methods.json`\n\n"
        )
    return common + body + "## Warnings\n\n" + _warnings_markdown(warnings)


def _write_run_manifest(
    paper_dir: Path,
    record: PaperRecord,
    *,
    mode: str,
    profile: str,
    confidential: bool,
    outputs: list[str],
    warnings: list[str],
    generator: str,
    venue: str = "",
) -> None:
    rubric = check_rubric(venue or "generic-conference") if profile == "reviewer" else None
    manifest = {
        "schema_version": "0.1",
        "paper_id": record.paper_id,
        "mode": mode,
        "profile": profile,
        "confidential": confidential,
        "venue": venue,
        "rubric": rubric,
        "generator": generator,
        "generated_at": _now(),
        "outputs": outputs,
        "warnings": warnings,
        "llm_calls": [] if generator != "llm" else "see generated report sections",
    }
    logs_dir = paper_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    (logs_dir / f"read_{mode}_{profile}.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _read_document(paper_dir: Path) -> dict[str, Any]:
    document_path = paper_dir / "parsed" / "document.json"
    if not document_path.exists():
        raise FileNotFoundError("parsed/document.json not found; run parse first")
    return json.loads(document_path.read_text(encoding="utf-8"))


def _excerpt(text: str, *, max_chars: int = 700) -> str:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."


def _evidence_pointer(document: dict[str, Any]) -> str:
    blocks = document.get("blocks", [])
    if not blocks:
        return ""
    first = blocks[0]
    return f"{first.get('block_id', 'unknown')} ({first.get('type', 'text')})"


def _rubric_markdown(rubric: dict[str, Any] | None) -> str:
    if not rubric:
        return ""
    return (
        "## Reviewer Rubric\n\n"
        f"- Venue: `{rubric.get('venue_name', rubric.get('venue', 'unknown'))}`\n"
        f"- Status: `{rubric.get('status', 'unknown')}`\n"
        f"- Refresh mode: `{rubric.get('refresh_mode', 'not configured')}`\n"
        f"- Stale after days: `{rubric.get('stale_after_days', 'not configured')}`\n"
        f"- Message: {rubric.get('message', 'not found')}\n\n"
    )


def _warnings_markdown(warnings: list[str]) -> str:
    if not warnings:
        return "- none\n"
    return "".join(f"- {warning}\n" for warning in warnings)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
