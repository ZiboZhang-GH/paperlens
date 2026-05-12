"""Metadata resolvers for PaperLens inputs."""

from __future__ import annotations

import json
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
        }


def resolve_input(value: str, *, urlopen: UrlOpen | None = None) -> ResolvedPaper:
    value = value.strip()
    if not value:
        raise ValueError("input is required")
    doi = normalize_doi(value)
    if doi:
        return ResolvedPaper(source="doi", doi=doi, url=f"https://doi.org/{doi}")
    arxiv_id = normalize_arxiv_id(value)
    if arxiv_id:
        return resolve_arxiv(arxiv_id, urlopen=urlopen)
    return ResolvedPaper(source="title", title=value)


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


def _text(node: ET.Element | None) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.strip()


def _default_urlopen(url: str):
    return urllib.request.urlopen(url, timeout=30)


def dumps_resolved(paper: ResolvedPaper) -> str:
    return json.dumps(paper.to_dict(), ensure_ascii=False, indent=2) + "\n"
