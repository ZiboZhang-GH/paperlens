"""Fetch remote paper PDFs into a local PaperLens library."""

from __future__ import annotations

import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from paperlens.library import PaperRecord, ingest_pdf
from paperlens.resolvers import ResolvedPaper, resolve_input


UrlOpen = Callable[[str], object]


@dataclass(frozen=True)
class FetchResult:
    record: PaperRecord
    created: bool
    resolved: ResolvedPaper
    pdf_url: str


def fetch_paper(
    library: Path,
    value: str,
    *,
    title: str = "",
    tags: list[str] | None = None,
    urlopen: UrlOpen | None = None,
) -> FetchResult:
    value = value.strip()
    if not value:
        raise ValueError("input is required")

    direct_pdf_url = _direct_pdf_url(value)
    if direct_pdf_url:
        resolved = ResolvedPaper(source="pdf-url", title=title or _title_from_url(value), url=value, pdf_url=value)
    else:
        resolved = resolve_input(value, urlopen=urlopen)

    pdf_url = direct_pdf_url or resolved.pdf_url
    if not pdf_url:
        raise ValueError("no downloadable PDF URL found for input")

    with tempfile.TemporaryDirectory(prefix="paperlens-fetch-") as tmp:
        downloaded = Path(tmp) / "paper.pdf"
        download_pdf(pdf_url, downloaded, urlopen=urlopen)
        record, created = ingest_pdf(
            library,
            pdf=downloaded,
            title=title or resolved.title or _title_from_url(pdf_url),
            arxiv_id=resolved.arxiv_id,
            doi=resolved.doi,
            url=resolved.url or value,
            pdf_url=pdf_url,
            abstract=resolved.abstract,
            authors=resolved.authors,
            venue=resolved.venue,
            year=resolved.year,
            publisher=resolved.publisher,
            tags=tags,
            copy_pdf=True,
        )
    return FetchResult(record=record, created=created, resolved=resolved, pdf_url=pdf_url)


def download_pdf(url: str, output: Path, *, urlopen: UrlOpen | None = None) -> None:
    opener = urlopen or _default_urlopen
    with opener(url) as response:
        data = response.read()
        headers = getattr(response, "headers", {})
    content_type = ""
    if hasattr(headers, "get"):
        content_type = str(headers.get("Content-Type", "")).lower()
    if not data.lstrip().startswith(b"%PDF") and "pdf" not in content_type:
        raise ValueError(f"downloaded content is not a PDF: {url}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def _direct_pdf_url(value: str) -> str:
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme not in {"http", "https"}:
        return ""
    path = parsed.path.lower()
    if parsed.netloc.lower().endswith("arxiv.org") and path.startswith("/pdf/"):
        return value
    if path.endswith(".pdf"):
        return value
    return ""


def _title_from_url(url: str) -> str:
    path = urllib.parse.urlparse(url).path.rstrip("/")
    stem = Path(path).stem or "downloaded-paper"
    return stem.replace("_", " ").replace("-", " ")


def _default_urlopen(url: str):
    return urllib.request.urlopen(url, timeout=60)
