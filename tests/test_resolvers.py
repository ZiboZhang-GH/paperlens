from __future__ import annotations

import json

from paperlens.resolvers import normalize_arxiv_id, normalize_doi, resolve_input


ARXIV_ATOM = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/1706.03762v7</id>
    <title>Attention Is All You Need</title>
    <summary>We propose the Transformer.</summary>
    <author><name>Ashish Vaswani</name></author>
    <author><name>Noam Shazeer</name></author>
    <arxiv:doi>10.5555/example</arxiv:doi>
    <link href="http://arxiv.org/abs/1706.03762v7" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/1706.03762v7" rel="related" type="application/pdf"/>
  </entry>
</feed>
"""

CROSSREF_DOI = json.dumps(
    {
        "status": "ok",
        "message": {
            "DOI": "10.1145/1234567.1234568",
            "title": ["Crossref DOI Paper"],
            "author": [{"given": "Ada", "family": "Lovelace"}],
            "URL": "https://doi.org/10.1145/1234567.1234568",
            "abstract": "<jats:p>A Crossref abstract.</jats:p>",
            "container-title": ["Proceedings of Tests"],
            "published-online": {"date-parts": [[2024, 1, 2]]},
            "publisher": "ACM",
            "link": [{"URL": "https://example.org/paper.pdf", "content-type": "application/pdf"}],
        },
    }
).encode()

CROSSREF_TITLE = json.dumps(
    {
        "status": "ok",
        "message": {
            "items": [
                {
                    "DOI": "10.5555/title",
                    "title": ["Crossref Title Paper"],
                    "author": [{"given": "Grace", "family": "Hopper"}],
                    "URL": "https://doi.org/10.5555/title",
                    "container-title": ["Journal of Tests"],
                    "issued": {"date-parts": [[2025]]},
                    "publisher": "Test Publisher",
                }
            ]
        },
    }
).encode()

CROSSREF_WEAK_TITLE = json.dumps(
    {
        "status": "ok",
        "message": {
            "items": [
                {
                    "DOI": "10.5555/weak",
                    "title": ["Unrelated Metadata Systems"],
                    "URL": "https://doi.org/10.5555/weak",
                }
            ]
        },
    }
).encode()


class FakeResponse:
    def __init__(self, body: bytes = ARXIV_ATOM):
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return self._body


def fake_urlopen(url: str):
    assert "export.arxiv.org/api/query" in url
    return FakeResponse()


def fake_crossref_urlopen(url: str):
    if "api.crossref.org/works/10.1145%2F1234567.1234568" in url:
        return FakeResponse(CROSSREF_DOI)
    if "api.crossref.org/works?" in url:
        return FakeResponse(CROSSREF_TITLE)
    raise OSError(f"unexpected URL: {url}")


def fake_weak_crossref_urlopen(url: str):
    assert "api.crossref.org/works?" in url
    return FakeResponse(CROSSREF_WEAK_TITLE)


def failing_urlopen(url: str):
    raise OSError(f"offline: {url}")


def test_normalize_arxiv_id():
    assert normalize_arxiv_id("https://arxiv.org/abs/1706.03762v7") == "1706.03762v7"
    assert normalize_arxiv_id("https://arxiv.org/pdf/1706.03762.pdf") == "1706.03762"
    assert normalize_arxiv_id("arXiv:1706.03762") == "1706.03762"
    assert normalize_arxiv_id("https://doi.org/10.1145/1234567.1234568") == ""
    assert normalize_arxiv_id("not an arxiv") == ""


def test_normalize_doi():
    assert normalize_doi("https://doi.org/10.1145/1234567.1234568") == "10.1145/1234567.1234568"
    assert normalize_doi("doi:10.1000/test.") == "10.1000/test"
    assert normalize_doi("plain title") == ""


def test_resolve_arxiv_with_fake_urlopen():
    paper = resolve_input("1706.03762", urlopen=fake_urlopen)

    assert paper.source == "arxiv"
    assert paper.title == "Attention Is All You Need"
    assert paper.authors == ["Ashish Vaswani", "Noam Shazeer"]
    assert paper.pdf_url.endswith("1706.03762v7")


def test_resolve_doi_and_title_without_network():
    doi = resolve_input("https://doi.org/10.1145/1234567.1234568", urlopen=failing_urlopen)
    title = resolve_input("A Plain Paper Title", urlopen=failing_urlopen)

    assert doi.source == "doi"
    assert doi.url == "https://doi.org/10.1145/1234567.1234568"
    assert doi.warnings
    assert title.source == "title"
    assert title.title == "A Plain Paper Title"
    assert title.warnings


def test_resolve_crossref_doi_with_fake_urlopen():
    paper = resolve_input("https://doi.org/10.1145/1234567.1234568", urlopen=fake_crossref_urlopen)

    assert paper.source == "crossref"
    assert paper.title == "Crossref DOI Paper"
    assert paper.authors == ["Ada Lovelace"]
    assert paper.venue == "Proceedings of Tests"
    assert paper.year == "2024"
    assert paper.publisher == "ACM"
    assert paper.pdf_url == "https://example.org/paper.pdf"


def test_resolve_crossref_title_with_fake_urlopen():
    paper = resolve_input("Crossref Title Paper", urlopen=fake_crossref_urlopen)

    assert paper.source == "crossref"
    assert paper.title == "Crossref Title Paper"
    assert paper.doi == "10.5555/title"
    assert paper.authors == ["Grace Hopper"]
    assert paper.venue == "Journal of Tests"
    assert paper.year == "2025"


def test_resolve_crossref_title_rejects_weak_match():
    paper = resolve_input("Specific Transformer Paper", urlopen=fake_weak_crossref_urlopen)

    assert paper.source == "title"
    assert paper.title == "Specific Transformer Paper"
    assert "too weak" in paper.warnings[0]
