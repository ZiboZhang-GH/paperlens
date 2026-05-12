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


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return ARXIV_ATOM


def fake_urlopen(url: str):
    assert "export.arxiv.org/api/query" in url
    return FakeResponse()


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
    doi = resolve_input("https://doi.org/10.1145/1234567.1234568")
    title = resolve_input("A Plain Paper Title")

    assert doi.source == "doi"
    assert doi.url == "https://doi.org/10.1145/1234567.1234568"
    assert title.source == "title"
    assert title.title == "A Plain Paper Title"
