# PaperLens Usage

This guide shows the current local workflow. Commands assume a source checkout.

## Install

```bash
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

Optional parser backends:

```bash
.venv/bin/python -m pip install -e ".[parse-pymupdf]"
.venv/bin/python -m pip install -e ".[parse-docling]"
```

## Create A Library

```bash
.venv/bin/paperlens init --library ~/paperlens-library
```

## Add Papers

Metadata-only:

```bash
.venv/bin/paperlens add --library ~/paperlens-library --resolve 1706.03762
.venv/bin/paperlens add --library ~/paperlens-library --resolve "Attention Is All You Need"
.venv/bin/paperlens add --library ~/paperlens-library \
  --resolve https://doi.org/10.1145/1234567.1234568
```

DOI and title resolution use Crossref when available. Set
`PAPERLENS_CROSSREF_MAILTO` to join Crossref's polite API pool:

```bash
export PAPERLENS_CROSSREF_MAILTO="you@example.org"
```

Title lookup is best-effort. PaperLens rejects weak Crossref title matches and
falls back to the title you supplied.

Local PDF:

```bash
.venv/bin/paperlens ingest --library ~/paperlens-library \
  --pdf /path/to/paper.pdf \
  --title "Paper Title"
```

Remote PDF:

```bash
.venv/bin/paperlens fetch --library ~/paperlens-library 1706.03762
.venv/bin/paperlens fetch --library ~/paperlens-library \
  https://example.org/open-paper.pdf \
  --title "Known Open Paper"

.venv/bin/paperlens fetch --library ~/paperlens-library \
  1706.03762 \
  --parse \
  --read \
  --mode standard
```

## Parse And Read

```bash
.venv/bin/paperlens parse --library ~/paperlens-library \
  --paper PL-2026-0001 \
  --backend auto

.venv/bin/paperlens read --library ~/paperlens-library \
  --paper PL-2026-0001 \
  --mode standard
```

Reviewer mode:

```bash
.venv/bin/paperlens read --library ~/paperlens-library \
  --paper PL-2026-0001 \
  --mode deep \
  --profile reviewer \
  --venue ieee \
  --confidential
```

## Search And Export

```bash
.venv/bin/paperlens query --library ~/paperlens-library "attention mechanisms"

.venv/bin/paperlens export --library ~/paperlens-library \
  --paper PL-2026-0001 \
  --format wiki-snippet
```

Exports are content only. PaperLens core does not write into project wikis,
shared knowledge folders, Zotero, Obsidian, or private workspaces.

## Local Acceptance

```bash
PYTHONPATH=src .venv/bin/python scripts/acceptance_smoke.py
.venv/bin/python -m pytest
```
