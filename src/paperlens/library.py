"""Local PaperLens library management."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MANIFEST_NAME = "paperlens-library.json"
INDEX_NAME = "papers.json"


@dataclass(frozen=True)
class PaperRecord:
    paper_id: str
    title: str
    slug: str
    arxiv_id: str = ""
    doi: str = ""
    url: str = ""
    pdf_url: str = ""
    abstract: str = ""
    authors: list[str] = field(default_factory=list)
    source_pdf: str = ""
    source_hash: str = ""
    created_at: str = ""
    updated_at: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "0.1",
            "paper_id": self.paper_id,
            "title": self.title,
            "slug": self.slug,
            "arxiv_id": self.arxiv_id,
            "doi": self.doi,
            "url": self.url,
            "pdf_url": self.pdf_url,
            "abstract": self.abstract,
            "authors": list(self.authors),
            "source_pdf": self.source_pdf,
            "source_hash": self.source_hash,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PaperRecord":
        return cls(
            paper_id=str(data["paper_id"]),
            title=str(data.get("title", "")),
            slug=str(data.get("slug", "")),
            arxiv_id=str(data.get("arxiv_id", "")),
            doi=str(data.get("doi", "")),
            url=str(data.get("url", "")),
            pdf_url=str(data.get("pdf_url", "")),
            abstract=str(data.get("abstract", "")),
            authors=list(data.get("authors", [])),
            source_pdf=str(data.get("source_pdf", "")),
            source_hash=str(data.get("source_hash", "")),
            created_at=str(data.get("created_at", "")),
            updated_at=str(data.get("updated_at", "")),
            tags=list(data.get("tags", [])),
        )


def init_library(library: Path) -> None:
    library.mkdir(parents=True, exist_ok=True)
    for child in ("papers", "index", "exports", "logs", "rubrics"):
        (library / child).mkdir(parents=True, exist_ok=True)

    manifest = library / MANIFEST_NAME
    if not manifest.exists():
        _write_json(
            manifest,
            {
                "schema_version": "0.1",
                "tool": "paperlens",
                "library": str(library),
                "created_at": _now(),
            },
        )

    index = _index_path(library)
    if not index.exists():
        _write_json(index, {"schema_version": "0.1", "papers": []})


def add_paper(
    library: Path,
    *,
    title: str,
    arxiv_id: str = "",
    doi: str = "",
    url: str = "",
    pdf_url: str = "",
    abstract: str = "",
    authors: list[str] | None = None,
    tags: list[str] | None = None,
    source_pdf: str = "",
    source_hash: str = "",
) -> tuple[PaperRecord, bool]:
    init_library(library)
    title = title.strip()
    if not title:
        raise ValueError("title is required")

    records = list_papers(library)
    duplicate = _find_duplicate(
        records,
        title=title,
        arxiv_id=arxiv_id,
        doi=doi,
        source_hash=source_hash,
    )
    if duplicate is not None:
        return duplicate, False

    now = _now()
    paper_id = _next_paper_id(records, now)
    slug = slugify(title)
    record = PaperRecord(
        paper_id=paper_id,
        title=title,
        slug=slug,
        arxiv_id=arxiv_id.strip(),
        doi=doi.strip(),
        url=url.strip(),
        pdf_url=pdf_url.strip(),
        abstract=abstract.strip(),
        authors=authors or [],
        source_pdf=source_pdf,
        source_hash=source_hash,
        created_at=now,
        updated_at=now,
        tags=tags or [],
    )

    paper_dir = paper_directory(library, record)
    for child in ("source", "parsed", "report", "cards", "exports", "logs"):
        (paper_dir / child).mkdir(parents=True, exist_ok=True)
    _write_json(paper_dir / "metadata.json", record.to_dict())

    records.append(record)
    _save_index(library, records)
    return record, True


def ingest_pdf(
    library: Path,
    *,
    pdf: Path,
    title: str | None = None,
    arxiv_id: str = "",
    doi: str = "",
    url: str = "",
    pdf_url: str = "",
    abstract: str = "",
    authors: list[str] | None = None,
    copy_pdf: bool = True,
    tags: list[str] | None = None,
) -> tuple[PaperRecord, bool]:
    if not pdf.exists():
        raise FileNotFoundError(f"PDF not found: {pdf}")
    if not pdf.is_file():
        raise ValueError(f"PDF path is not a file: {pdf}")
    if pdf.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a .pdf file: {pdf}")

    digest = sha256_file(pdf)
    inferred_title = title.strip() if title else pdf.stem.replace("_", " ").replace("-", " ")
    record, created = add_paper(
        library,
        title=inferred_title,
        arxiv_id=arxiv_id,
        doi=doi,
        url=url,
        pdf_url=pdf_url,
        abstract=abstract,
        authors=authors,
        tags=tags,
        source_pdf=str(pdf),
        source_hash=digest,
    )

    paper_dir = paper_directory(library, record)
    source_dir = paper_dir / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    source_name = "paper.pdf"
    stored_path = source_dir / source_name
    if copy_pdf and created:
        shutil.copy2(pdf, stored_path)
        stored_value = str(stored_path.relative_to(paper_dir))
    elif stored_path.exists():
        stored_value = str(stored_path.relative_to(paper_dir))
    else:
        stored_value = str(pdf)

    stat = pdf.stat()
    _write_json(
        source_dir / "source_manifest.json",
        {
            "schema_version": "0.1",
            "paper_id": record.paper_id,
            "source_type": "pdf",
            "original_path": str(pdf),
            "stored_path": stored_value,
            "sha256": digest,
            "size_bytes": stat.st_size,
            "ingested_at": _now(),
            "copied": bool(copy_pdf and created),
        },
    )
    return record, created


def list_papers(library: Path) -> list[PaperRecord]:
    index = _index_path(library)
    if not index.exists():
        return []
    data = json.loads(index.read_text(encoding="utf-8"))
    return [PaperRecord.from_dict(item) for item in data.get("papers", [])]


def get_paper(library: Path, paper_id: str) -> PaperRecord:
    for record in list_papers(library):
        if record.paper_id == paper_id:
            return record
    raise KeyError(f"Paper not found: {paper_id}")


def paper_directory(library: Path, record: PaperRecord) -> Path:
    return library / "papers" / f"{record.paper_id}_{record.slug}"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    slug = re.sub(r"-+", "-", slug)
    return slug[:80] or "untitled"


def _index_path(library: Path) -> Path:
    return library / "index" / INDEX_NAME


def _save_index(library: Path, records: list[PaperRecord]) -> None:
    records = sorted(records, key=lambda r: r.paper_id)
    _write_json(
        _index_path(library),
        {
            "schema_version": "0.1",
            "papers": [record.to_dict() for record in records],
        },
    )


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _next_paper_id(records: list[PaperRecord], now: str) -> str:
    year = now[:4]
    prefix = f"PL-{year}-"
    max_seen = 0
    for record in records:
        if record.paper_id.startswith(prefix):
            try:
                max_seen = max(max_seen, int(record.paper_id.removeprefix(prefix)))
            except ValueError:
                continue
    return f"{prefix}{max_seen + 1:04d}"


def _find_duplicate(
    records: list[PaperRecord],
    *,
    title: str,
    arxiv_id: str,
    doi: str,
    source_hash: str,
) -> PaperRecord | None:
    normalized_title = _normalize_title(title)
    normalized_arxiv = arxiv_id.strip().lower()
    normalized_doi = doi.strip().lower()
    normalized_hash = source_hash.strip().lower()
    for record in records:
        if normalized_doi and record.doi.lower() == normalized_doi:
            return record
        if normalized_arxiv and record.arxiv_id.lower() == normalized_arxiv:
            return record
        if normalized_hash and record.source_hash.lower() == normalized_hash:
            return record
        if normalized_title and _normalize_title(record.title) == normalized_title:
            return record
    return None


def _normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9]+", " ", title.lower())).strip()


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
