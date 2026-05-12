from __future__ import annotations

from paperlens.fetchers import fetch_paper
from paperlens.library import add_paper, paper_directory


ARXIV_ATOM = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/1706.03762v7</id>
    <title>Attention Is All You Need</title>
    <summary>We propose the Transformer.</summary>
    <author><name>Ashish Vaswani</name></author>
    <link href="http://arxiv.org/abs/1706.03762v7" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/1706.03762v7" rel="related" type="application/pdf"/>
  </entry>
</feed>
"""

PDF_BYTES = b"%PDF-1.4\n(Synthetic fetched paper.)\n"


class FakeResponse:
    headers = {"Content-Type": "application/pdf"}

    def __init__(self, body: bytes):
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return self._body


def fake_urlopen(url: str):
    if "export.arxiv.org/api/query" in url:
        response = FakeResponse(ARXIV_ATOM)
        response.headers = {"Content-Type": "application/atom+xml"}
        return response
    if "arxiv.org/pdf/" in url or url == "https://example.org/open.pdf":
        return FakeResponse(PDF_BYTES)
    raise OSError(f"unexpected URL: {url}")


def test_fetch_arxiv_pdf_into_library(tmp_path):
    library = tmp_path / "library"

    result = fetch_paper(library, "1706.03762", urlopen=fake_urlopen)

    paper_dir = paper_directory(library, result.record)
    assert result.created is True
    assert result.record.title == "Attention Is All You Need"
    assert result.record.arxiv_id == "1706.03762"
    assert result.record.source_pdf == "source/paper.pdf"
    assert (paper_dir / "source" / "paper.pdf").exists()
    assert (paper_dir / "source" / "source_manifest.json").exists()


def test_fetch_direct_pdf_url(tmp_path):
    library = tmp_path / "library"

    result = fetch_paper(
        library,
        "https://example.org/open.pdf",
        title="Open PDF Paper",
        urlopen=fake_urlopen,
    )

    assert result.record.title == "Open PDF Paper"
    assert result.record.pdf_url == "https://example.org/open.pdf"
    assert (paper_directory(library, result.record) / "source" / "paper.pdf").exists()


def test_fetch_updates_metadata_only_duplicate_with_pdf(tmp_path):
    library = tmp_path / "library"
    metadata_record, created = add_paper(
        library,
        title="Attention Is All You Need",
        arxiv_id="1706.03762",
    )
    assert created is True

    result = fetch_paper(library, "1706.03762", urlopen=fake_urlopen)

    assert result.created is False
    assert result.record.paper_id == metadata_record.paper_id
    assert result.record.source_hash
    assert (paper_directory(library, result.record) / "source" / "paper.pdf").exists()
