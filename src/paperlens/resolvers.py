"""Metadata resolvers for PaperLens inputs."""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Callable


UrlOpen = Callable[[str], object]


@dataclass(frozen=True)
class ResolvedPaper:
    source: str
    title: str = ""
    arxiv_id: str = ""
    doi: str = ""
    url: str = ""
    pdf_url: str = ""
    abstract: str = ""
    authors: list[str] = field(default_factory=list)
    venue: str = ""
    year: str = ""
    publisher: str = ""
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "title": self.title,
            "arxiv_id": self.arxiv_id,
            "doi": self.doi,
            "url": self.url,
            "pdf_url": self.pdf_url,
            "abstract": self.abstract,
            "authors": list(self.authors),
            "venue": self.venue,
            "year": self.year,
            "publisher": self.publisher,
            "warnings": list(self.warnings),
        }


def resolve_input(value: str, *, urlopen: UrlOpen | None = None) -> ResolvedPaper:
    value = value.strip()
    if not value:
        raise ValueError("input is required")
    doi = normalize_doi(value)
    if doi:
        try:
            return resolve_crossref_doi(doi, urlopen=urlopen)
        except (OSError, ValueError) as exc:
            return ResolvedPaper(
                source="doi",
                doi=doi,
                url=f"https://doi.org/{doi}",
                warnings=[f"Crossref lookup failed: {exc}"],
            )
    arxiv_id = normalize_arxiv_id(value)
    if arxiv_id:
        return resolve_arxiv(arxiv_id, urlopen=urlopen)
    try:
        return resolve_crossref_title(value, urlopen=urlopen)
    except (OSError, ValueError) as exc:
        return ResolvedPaper(
            source="title",
            title=value,
            warnings=[f"Crossref title lookup failed: {exc}"],
        )


def normalize_arxiv_id(value: str) -> str:
    value = value.strip().rstrip("/")
    id_pattern = r"\d{4}\.\d{4,5}(?:v\d+)?"
    url_match = re.match(r"^(?:https?://)?(?:www\.)?arxiv\.org/(?:abs|pdf)/([^?#/]+)", value, re.I)
    if url_match:
        candidate = url_match.group(1).removesuffix(".pdf")
        return candidate if re.fullmatch(id_pattern, candidate, re.I) else ""
    if value.lower().startswith("arxiv:"):
        candidate = value.split(":", 1)[1].strip()
        return candidate if re.fullmatch(id_pattern, candidate, re.I) else ""
    return value if re.fullmatch(id_pattern, value, re.I) else ""


def normalize_doi(value: str) -> str:
    value = value.strip()
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", value, flags=re.I)
    value = re.sub(r"^doi:\s*", "", value, flags=re.I)
    match = re.search(r"(10\.\d{4,9}/\S+)", value, re.I)
    if not match:
        return ""
    return match.group(1).rstrip(".,;")


def resolve_arxiv(arxiv_id: str, *, urlopen: UrlOpen | None = None) -> ResolvedPaper:
    opener = urlopen or _default_urlopen
    query = urllib.parse.urlencode({"id_list": arxiv_id})
    url = f"https://export.arxiv.org/api/query?{query}"
    with opener(url) as response:
        raw = response.read()
    return _parse_arxiv_atom(raw, arxiv_id=arxiv_id)


def resolve_crossref_doi(doi: str, *, urlopen: UrlOpen | None = None) -> ResolvedPaper:
    doi = normalize_doi(doi)
    if not doi:
        raise ValueError("DOI is required")
    opener = urlopen or _default_urlopen
    url = _crossref_url(f"/works/{urllib.parse.quote(doi, safe='')}")
    with opener(url) as response:
        raw = response.read()
    payload = json.loads(raw.decode("utf-8"))
    message = payload.get("message", {})
    if not message:
        raise ValueError(f"Crossref DOI not found: {doi}")
    return _parse_crossref_work(message)


def resolve_crossref_title(title: str, *, urlopen: UrlOpen | None = None) -> ResolvedPaper:
    title = " ".join(title.split())
    if not title:
        raise ValueError("title is required")
    opener = urlopen or _default_urlopen
    query = urllib.parse.urlencode({"query.title": title, "rows": "1"})
    url = _crossref_url(f"/works?{query}")
    with opener(url) as response:
        raw = response.read()
    payload = json.loads(raw.decode("utf-8"))
    items = payload.get("message", {}).get("items", [])
    if not items:
        raise ValueError(f"Crossref title not found: {title}")
    paper = _parse_crossref_work(items[0])
    if _title_match_score(title, paper.title) < 0.6:
        raise ValueError(f"Crossref title match is too weak: {paper.title}")
    return paper


def _parse_arxiv_atom(raw: bytes, *, arxiv_id: str) -> ResolvedPaper:
    root = ET.fromstring(raw)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }
    entry = root.find("atom:entry", ns)
    if entry is None:
        raise ValueError(f"arXiv ID not found: {arxiv_id}")

    title = _text(entry.find("atom:title", ns))
    abstract = _text(entry.find("atom:summary", ns))
    authors = [_text(author.find("atom:name", ns)) for author in entry.findall("atom:author", ns)]
    doi = _text(entry.find("arxiv:doi", ns))
    abs_url = f"https://arxiv.org/abs/{arxiv_id}"
    pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"
    for link in entry.findall("atom:link", ns):
        if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
            pdf_url = link.attrib.get("href", pdf_url)
        elif link.attrib.get("rel") == "alternate":
            abs_url = link.attrib.get("href", abs_url)
    return ResolvedPaper(
        source="arxiv",
        title=" ".join(title.split()),
        arxiv_id=arxiv_id,
        doi=doi,
        url=abs_url,
        pdf_url=pdf_url,
        abstract=" ".join(abstract.split()),
        authors=[author for author in authors if author],
    )


def _parse_crossref_work(work: dict) -> ResolvedPaper:
    doi = normalize_doi(str(work.get("DOI", "")))
    title = _first(work.get("title", []))
    venue = _first(work.get("container-title", []))
    abstract = _strip_markup(str(work.get("abstract", "")))
    pdf_url = _crossref_pdf_url(work)
    return ResolvedPaper(
        source="crossref",
        title=" ".join(title.split()),
        doi=doi,
        url=str(work.get("URL", f"https://doi.org/{doi}" if doi else "")),
        pdf_url=pdf_url,
        abstract=" ".join(abstract.split()),
        authors=_crossref_authors(work.get("author", [])),
        venue=venue,
        year=_crossref_year(work),
        publisher=str(work.get("publisher", "")),
    )


def _crossref_url(path: str) -> str:
    base = "https://api.crossref.org"
    mailto = os.environ.get("PAPERLENS_CROSSREF_MAILTO", "").strip()
    if not mailto:
        return f"{base}{path}"
    separator = "&" if "?" in path else "?"
    return f"{base}{path}{separator}{urllib.parse.urlencode({'mailto': mailto})}"


def _crossref_pdf_url(work: dict) -> str:
    for link in work.get("link", []) or []:
        url = str(link.get("URL", ""))
        content_type = str(link.get("content-type", "")).lower()
        if url and ("pdf" in content_type or url.lower().split("?", 1)[0].endswith(".pdf")):
            return url
    return ""


def _crossref_authors(authors: list[dict]) -> list[str]:
    names = []
    for author in authors or []:
        name = " ".join(
            part
            for part in [
                str(author.get("given", "")).strip(),
                str(author.get("family", "")).strip(),
            ]
            if part
        )
        if not name:
            name = str(author.get("name", "")).strip()
        if name:
            names.append(name)
    return names


def _crossref_year(work: dict) -> str:
    for key in ("published-print", "published-online", "published", "issued"):
        date_parts = work.get(key, {}).get("date-parts", [])
        if date_parts and date_parts[0]:
            return str(date_parts[0][0])
    return ""


def _first(value: object) -> str:
    if isinstance(value, list) and value:
        return str(value[0])
    return str(value or "")


def _strip_markup(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value)
    value = value.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return " ".join(value.split())


def _title_match_score(query: str, candidate: str) -> float:
    query_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    candidate_terms = set(re.findall(r"[a-z0-9]+", candidate.lower()))
    if not query_terms or not candidate_terms:
        return 0.0
    if query_terms == candidate_terms:
        return 1.0
    intersection = len(query_terms & candidate_terms)
    union = len(query_terms | candidate_terms)
    return intersection / union


def _text(node: ET.Element | None) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.strip()


def _default_urlopen(url: str):
    return urllib.request.urlopen(url, timeout=30)


def dumps_resolved(paper: ResolvedPaper) -> str:
    return json.dumps(paper.to_dict(), ensure_ascii=False, indent=2) + "\n"
