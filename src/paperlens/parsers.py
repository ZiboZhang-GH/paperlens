"""Parser adapter MVP for PaperLens.

This module intentionally uses only the Python standard library. It provides a
low-fidelity fallback so ingest/parse/report pipelines can be tested before
GROBID, Docling, or other real parser backends are connected.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from paperlens.library import PaperRecord, paper_directory


@dataclass(frozen=True)
class ParseResult:
    status: str
    backend: str
    text: str
    warnings: list[str]


def parse_paper(library: Path, record: PaperRecord, *, backend: str = "auto") -> ParseResult:
    if backend not in {"auto", "basic", "pymupdf", "docling", "docling-ocr"}:
        raise ValueError(f"unsupported parser backend: {backend}")
    paper_dir = paper_directory(library, record)
    source_manifest = paper_dir / "source" / "source_manifest.json"
    if not source_manifest.exists():
        result = ParseResult(
            status="error",
            backend="none",
            text="",
            warnings=["source_manifest.json not found; ingest a PDF before parsing"],
        )
        _write_parse_outputs(paper_dir, record, result)
        return result

    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    source_path = _resolve_source_path(paper_dir, manifest)
    if not source_path.exists():
        result = ParseResult(
            status="error",
            backend="none",
            text="",
            warnings=[f"source file not found: {source_path}"],
        )
        _write_parse_outputs(paper_dir, record, result)
        return result

    if source_path.suffix.lower() == ".txt":
        text = source_path.read_text(encoding="utf-8", errors="replace")
        result = ParseResult(status="ok", backend="plain-text", text=text, warnings=[])
    elif source_path.suffix.lower() == ".pdf":
        result = _parse_pdf(source_path, backend=backend)
    else:
        result = ParseResult(
            status="error",
            backend="none",
            text="",
            warnings=[f"unsupported source extension: {source_path.suffix}"],
        )

    _write_parse_outputs(paper_dir, record, result)
    return result


def _parse_pdf(path: Path, *, backend: str) -> ParseResult:
    fallback_warnings: list[str] = []
    if backend in {"auto", "docling", "docling-ocr"}:
        docling_result = _try_docling(path, ocr=backend == "docling-ocr")
        if docling_result is not None:
            if backend == "auto" and docling_result.status == "error":
                fallback_warnings.extend(
                    ["docling auto backend failed; falling back"] + docling_result.warnings
                )
            else:
                return docling_result
        if backend in {"docling", "docling-ocr"}:
            return ParseResult(
                status="error",
                backend=backend,
                text="",
                warnings=["Docling is not installed; install paperlens[parse-docling]"],
            )

    if backend in {"auto", "pymupdf"}:
        pymupdf_result = _try_pymupdf(path)
        if pymupdf_result is not None:
            if backend == "auto" and pymupdf_result.status == "error":
                fallback_warnings.extend(
                    ["pymupdf auto backend failed; falling back"] + pymupdf_result.warnings
                )
            else:
                return pymupdf_result
        if backend == "pymupdf":
            return ParseResult(
                status="error",
                backend="pymupdf",
                text="",
                warnings=["PyMuPDF is not installed; install paperlens[parse-pymupdf]"],
            )

    text = _extract_printable_pdf_text(path)
    warnings = [
        "basic-pdf-fallback is low fidelity; install a real parser backend for reliable output",
    ]
    warnings = fallback_warnings + warnings
    status = "partial" if text else "error"
    if not text:
        warnings.append("no printable text could be extracted from PDF bytes")
    return ParseResult(status=status, backend="basic-pdf-fallback", text=text, warnings=warnings)


def _try_docling(path: Path, *, ocr: bool) -> ParseResult | None:
    try:
        from docling.datamodel.base_models import InputFormat  # type: ignore[import-not-found]
        from docling.datamodel.pipeline_options import PdfPipelineOptions  # type: ignore[import-not-found]
        from docling.document_converter import DocumentConverter, PdfFormatOption  # type: ignore[import-not-found]
    except ImportError:
        return None

    try:
        pipeline_options = PdfPipelineOptions()
        pipeline_options.do_ocr = ocr
        pipeline_options.document_timeout = 120
        converter = DocumentConverter(
            allowed_formats=[InputFormat.PDF],
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
            },
        )
        result = converter.convert(path)
        document = result.document
        if hasattr(document, "export_to_text"):
            text = document.export_to_text()
        else:
            text = document.export_to_markdown()
    except Exception as exc:
        return ParseResult(
            status="error",
            backend="docling-ocr" if ocr else "docling",
            text="",
            warnings=[f"Docling parse failed: {exc}"],
        )
    text = str(text).strip()
    if not text:
        return ParseResult(
            status="error",
            backend="docling-ocr" if ocr else "docling",
            text="",
            warnings=["Docling extracted no text"],
        )
    return ParseResult(status="ok", backend="docling-ocr" if ocr else "docling", text=text, warnings=[])


def _try_pymupdf(path: Path) -> ParseResult | None:
    try:
        import fitz  # type: ignore[import-not-found]
    except ImportError:
        return None

    text_parts = []
    warnings = []
    try:
        with fitz.open(str(path)) as doc:
            for page in doc:
                text_parts.append(page.get_text("text"))
    except Exception as exc:
        return ParseResult(
            status="error",
            backend="pymupdf",
            text="",
            warnings=[f"PyMuPDF parse failed: {exc}"],
        )
    text = "\n".join(part.strip() for part in text_parts if part.strip())
    if not text:
        warnings.append("PyMuPDF extracted no text")
        return ParseResult(status="error", backend="pymupdf", text="", warnings=warnings)
    return ParseResult(status="ok", backend="pymupdf", text=text, warnings=warnings)


def _resolve_source_path(paper_dir: Path, manifest: dict[str, Any]) -> Path:
    stored = Path(str(manifest.get("stored_path", "")))
    if stored and not stored.is_absolute():
        candidate = paper_dir / stored
        if candidate.exists():
            return candidate
    if stored.is_absolute():
        return stored
    return Path(str(manifest.get("original_path", "")))


def _extract_printable_pdf_text(path: Path) -> str:
    data = path.read_bytes()
    decoded = data.decode("latin-1", errors="ignore")
    paren_strings = re.findall(r"\(([^()]{3,})\)", decoded)
    chunks = paren_strings or re.findall(r"[A-Za-z0-9][A-Za-z0-9 .,;:!?_\\-/]{20,}", decoded)
    cleaned = []
    for chunk in chunks:
        text = re.sub(r"\\[nrt()\\]", " ", chunk)
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            cleaned.append(text)
    return "\n".join(cleaned[:200])


def _write_parse_outputs(paper_dir: Path, record: PaperRecord, result: ParseResult) -> None:
    parsed_dir = paper_dir / "parsed"
    parsed_dir.mkdir(parents=True, exist_ok=True)
    parsed_at = _now()
    document = {
        "schema_version": "0.1",
        "paper_id": record.paper_id,
        "parser": {
            "backend": result.backend,
            "version": "0.1",
            "status": result.status,
            "parsed_at": parsed_at,
        },
        "text": result.text,
        "blocks": [
            {
                "block_id": "B0001",
                "type": "text",
                "text": result.text,
            }
        ]
        if result.text
        else [],
        "warnings": result.warnings,
    }
    quality = {
        "schema_version": "0.1",
        "paper_id": record.paper_id,
        "status": result.status,
        "parser_backend": result.backend,
        "parsed_at": parsed_at,
        "text_chars": len(result.text),
        "warnings": result.warnings,
    }
    (parsed_dir / "document.json").write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (paper_dir / "quality_report.json").write_text(
        json.dumps(quality, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (paper_dir / "QUALITY_REPORT.md").write_text(_quality_markdown(quality), encoding="utf-8")


def _quality_markdown(quality: dict[str, Any]) -> str:
    warnings = quality.get("warnings", [])
    warning_block = "\n".join(f"- {warning}" for warning in warnings) if warnings else "- none"
    return (
        "# Quality Report\n\n"
        f"- Paper ID: `{quality['paper_id']}`\n"
        f"- Status: `{quality['status']}`\n"
        f"- Parser backend: `{quality['parser_backend']}`\n"
        f"- Parsed at: `{quality['parsed_at']}`\n"
        f"- Extracted text chars: `{quality['text_chars']}`\n\n"
        "## Warnings\n\n"
        f"{warning_block}\n"
    )


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
