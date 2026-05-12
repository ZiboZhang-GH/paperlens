# PaperLens

[中文说明](README_CN.md)

PaperLens is a planned auditable paper-reading assistant. It is designed as a
general-purpose tool, not as a VibeResearch-specific package.

The first implementation target is a local Python CLI that can:

- Resolve paper inputs from a local PDF, arXiv ID, DOI, title, or URL.
- Parse paper text and metadata through pluggable parser backends.
- Generate `skim`, `quick`, `standard`, and later `deep` reading outputs.
- Keep stable JSON artifacts for indexing, comparison, and adapters.
- Export cards and snippets without writing into external workspaces directly.

## Architecture

PaperLens separates reading depth from analysis profile.

Depths:

- `skim`: decide whether a paper deserves attention.
- `quick`: produce a compact one-page reading card.
- `standard`: generate the six-section detailed report.
- `deep`: add claim/evidence, formulas, experiments, reproduction, and stronger
  comparison.

Profiles:

- `default`
- `reviewer`
- `reproduction`
- `idea`
- `related-work`

The core package should not hard-code project wiki, shared knowledge, or private
workspace paths. Those integrations belong in adapters.

Optional parser backend:

```bash
python -m pip install "paperlens[parse-pymupdf]"
PYTHONPATH=src python -m paperlens parse --paper PL-2026-0001 --backend pymupdf

python -m pip install "paperlens[parse-docling]"
PYTHONPATH=src python -m paperlens parse --paper PL-2026-0001 --backend docling
PYTHONPATH=src python -m paperlens parse --paper PL-2026-0001 --backend docling-ocr
```

`docling` is a heavier optional extra. The normal `docling` backend disables OCR
by default for PDFs with embedded text. Use `docling-ocr` for scanned or
image-based PDFs; first use may download or initialize OCR/model weights.

LLM-backed reading uses an OpenAI-compatible API. For a local OpenAI-compatible
server such as Ollama or LM Studio, API keys are optional:

```bash
export PAPERLENS_LLM_PROVIDER="local-openai"
export PAPERLENS_LLM_MODEL="..."
export PAPERLENS_LLM_BASE_URL="http://localhost:11434/v1"
PYTHONPATH=src python -m paperlens llm check
PYTHONPATH=src python -m paperlens read --paper PL-2026-0001 --mode standard --generator llm
```

Metadata resolution:

```bash
PYTHONPATH=src python -m paperlens resolve 1706.03762
PYTHONPATH=src python -m paperlens resolve https://doi.org/10.1145/1234567.1234568
PYTHONPATH=src python -m paperlens resolve "Attention Is All You Need"
PYTHONPATH=src python -m paperlens add --resolve 1706.03762
PYTHONPATH=src python -m paperlens add --resolve "Attention Is All You Need"
PYTHONPATH=src python -m paperlens add --resolve https://doi.org/10.1145/1234567.1234568
PYTHONPATH=src python -m paperlens fetch 1706.03762 --parse --read --mode standard
PYTHONPATH=src python -m paperlens fetch https://example.org/open-paper.pdf --title "Known Open Paper"
PYTHONPATH=src python -m paperlens read --paper PL-2026-0001 --mode deep --profile reviewer --venue ieee
```

DOI and title resolution use Crossref when available. Set
`PAPERLENS_CROSSREF_MAILTO` to join Crossref's polite API pool.
Weak Crossref title matches are rejected and fall back to the supplied title.

For remote OpenAI-compatible providers, configure a key:

```bash
export PAPERLENS_LLM_MODEL="..."
export PAPERLENS_LLM_API_KEY="..."
export PAPERLENS_LLM_BASE_URL="https://api.openai.com/v1"
PYTHONPATH=src python -m paperlens llm check
PYTHONPATH=src python -m paperlens read --paper PL-2026-0001 --mode standard --generator llm
```

## Status

This repository is in early scaffold stage. Interfaces are intentionally small
and will be stabilized around schemas before parser and LLM backends are added.

Current accepted stage:

- Stage 0: repository scaffold.
- Stage 1: local library and paper record.
- Stage 2: local PDF ingest.
- Stage 2.5: metadata resolution, Crossref enrichment, resolved add flow, and
  remote PDF fetch.
- Stage 3: parser adapter MVP with low-fidelity fallback.
- Stage 4: quick reading scaffold with offline extractive generator.
- Stage 5: standard six-section report scaffold with offline extractive
  generator.
- Stage 6: lightweight local query with related-work context injection.
- Stage 7: deep/profile scaffolds with confidential search exclusion.
- Stage 8: offline rubric registry scaffold with reviewer venue selection.
- Stage 9: export contract for JSON, Markdown card, wiki snippet, and shared
  card.

Next target:

- LLM/parser backend integration, then VibeResearch adapter.

See [docs/USAGE.md](docs/USAGE.md) for the local workflow,
[docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) for staged acceptance, and
[docs/RELEASE.md](docs/RELEASE.md) for release preflight.

## Development

```bash
python -m compileall src tests
PYTHONPATH=src python -m paperlens --version
PYTHONPATH=src python -m paperlens modes
PYTHONPATH=src python -m paperlens schemas
PYTHONPATH=src python scripts/acceptance_smoke.py
python -m pytest
```
