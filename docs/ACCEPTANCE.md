# Delivery and Acceptance Plan

This document defines how PaperLens is delivered and accepted at each stage.
Each stage must leave the repository in a runnable, reviewable state.

## Global Acceptance Rules

Every stage should deliver:

- A small, reviewable diff.
- Updated docs when behavior or commands change.
- A smoke test command that a user can run locally.
- A clear list of unsupported or deferred features.
- No hard-coded private workspace paths.
- No secrets, `.env` values, private PDFs, or private notes.

Before a stage is considered accepted, these checks should pass:

```bash
python -m compileall src tests
PYTHONPATH=src python -m paperlens --version
PYTHONPATH=src python -m paperlens modes
PYTHONPATH=src python -m paperlens schemas
PYTHONPATH=src python scripts/acceptance_smoke.py
```

If `pytest` is installed:

```bash
python -m pytest
```

If `pytest` is not installed, the stage can still be accepted if compile and
CLI smoke tests pass, but the final handoff must state that pytest was not run.

## Stage 0: Repository Scaffold

Goal: create an independent, open-source-ready PaperLens repository.

Deliverables:

- Git repository initialized outside private workspace source trees.
- Python package skeleton under `src/paperlens/`.
- CLI entry point.
- README, license, `.gitignore`, docs, schema placeholders, and tests.
- No workspace-specific paths in package code.

Acceptance:

- `paperlens modes` lists `skim`, `quick`, `standard`, and `deep`.
- `paperlens modes` lists `default`, `reviewer`, `reproduction`, `idea`, and
  `related-work`.
- `paperlens schemas` lists the planned stable artifact schemas.
- Compile check passes.

Current status: accepted.

## Stage 1: Local Library and Paper Record

Goal: create and manage a local PaperLens library without parser or LLM
dependencies.

Deliverables:

- `paperlens init` creates a library directory.
- A stable library manifest is written.
- A paper record schema exists.
- A command can add a paper record from manually supplied metadata.
- Duplicate handling is defined for DOI, arXiv ID, normalized title, and source
  hash where available.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens init --library /tmp/paperlens-demo
PYTHONPATH=src python -m paperlens add --library /tmp/paperlens-demo \
  --title "Attention Is All You Need" \
  --arxiv 1706.03762
PYTHONPATH=src python -m paperlens list --library /tmp/paperlens-demo
```

Pass criteria:

- The library directory contains `papers/`, `index/`, `exports/`, `logs/`, and
  `rubrics/`.
- The added paper has a stable `paper_id`.
- The record can be listed without requiring network, parser, or LLM access.

Current status: accepted.

## Stage 2: Local PDF Ingest

Goal: ingest a local PDF into the library and create source manifests.

Deliverables:

- `paperlens ingest --pdf ...` copies or references a local PDF.
- The paper directory contains `source/source_manifest.json`.
- PDF hash and file metadata are recorded.
- No PDF content is sent to remote services.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens ingest --library /tmp/paperlens-demo \
  --pdf /path/to/open-access-paper.pdf
PYTHONPATH=src python -m paperlens list --library /tmp/paperlens-demo
```

Pass criteria:

- A paper directory is created.
- `source_manifest.json` records source path or copied filename, hash, size, and
  ingest time.
- Missing PDF path returns a clear error.

Current status: accepted.

## Stage 2.5: Metadata Resolution

Goal: resolve common paper identifiers before reading.

Deliverables:

- `paperlens resolve` command.
- arXiv ID and URL normalization.
- DOI and DOI URL normalization.
- Title fallback without network access.
- arXiv Atom API resolver.
- Crossref DOI and title metadata resolver.
- `paperlens add --resolve ...` flow for resolved metadata.
- `paperlens fetch ...` flow for arXiv and direct open PDF URLs.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens resolve 1706.03762 --json
PYTHONPATH=src python -m paperlens resolve https://doi.org/10.1145/1234567.1234568
PYTHONPATH=src python -m paperlens resolve "Attention Is All You Need"
PYTHONPATH=src python -m paperlens add --resolve 1706.03762
PYTHONPATH=src python -m paperlens add --resolve "Attention Is All You Need"
PYTHONPATH=src python -m paperlens fetch 1706.03762 --parse --read --mode standard
PYTHONPATH=src python -m paperlens fetch https://example.org/open-paper.pdf \
  --title "Known Open Paper"
```

Pass criteria:

- DOI and title resolution work without network access.
- DOI and title resolution use Crossref when available.
- arXiv resolution returns title, authors, abstract, and PDF URL when network is
  available.
- Resolved arXiv and title inputs can be added to the library.
- DOI inputs can be added with Crossref metadata or a manually supplied title.
- Fetch downloads a PDF only when a PDF URL is available or directly supplied.
- Network failures return clear errors.

Current status: accepted.

## Stage 3: Parser Adapter MVP

Goal: extract basic text and parser quality metadata through a pluggable parser
interface.

Deliverables:

- Parser adapter protocol.
- A lightweight local fallback parser.
- `parsed/document.json` and `QUALITY_REPORT.md`.
- Parser backend name and version recorded.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens parse --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN
```

Pass criteria:

- `document.json` exists.
- `quality_report.json` or `QUALITY_REPORT.md` records parser status.
- Parser failures are captured as structured errors, not tracebacks.

Current status: implemented with low-fidelity standard-library fallback plus
optional `pymupdf`, `docling`, and `docling-ocr` parser backends. `docling`
keeps OCR disabled by default; `docling-ocr` enables OCR for scanned PDFs.
Optional backends fail with clear setup errors when not installed.

## Stage 4: Quick Mode

Goal: generate the first user-facing reading artifact.

Deliverables:

- `quick` mode command.
- `cards/paper_card.json`.
- `report/00_quick.md`.
- LLM provider configuration via environment variables or explicit config only.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens read --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN --mode quick
```

Pass criteria:

- A one-page card is produced.
- Until an LLM backend is configured, the offline generator marks output as
  `offline-extractive`.
- Missing parsed input gives a clear setup error.
- The report marks unavailable evidence as `not found` or `unclear`.

Current status: implemented with offline extractive generator. LLM-backed quick
reading has an OpenAI-compatible interface. Remote providers require
`PAPERLENS_LLM_MODEL` and `PAPERLENS_LLM_API_KEY`; local OpenAI-compatible
servers can use `PAPERLENS_LLM_PROVIDER=local-openai` without an API key.

## Stage 5: Standard Six-Section Report

Goal: implement the default detailed PaperLens reading workflow.

Deliverables:

- Six independent report sections:
  1. Research problem and motivation.
  2. Core method.
  3. Experimental design and results.
  4. Related-work comparison.
  5. Limitations and future work.
  6. Personal evaluation and research inspiration.
- `report/FULL_REPORT.md`.
- Run manifest with model, prompt version, source artifact IDs, and timestamps.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens read --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN --mode standard
```

Pass criteria:

- All six section files exist.
- Each section records evidence pointers where available.
- The run manifest records six independent calls.
- Until an LLM backend is configured, the run manifest records
  `offline-extractive` and `llm_calls: []`.
- The related-work section can run without prior library context and states that
  no context was found.

Current status: implemented as six-section offline scaffold. True six-call LLM
generation has an OpenAI-compatible interface but has not been accepted without
an active local or remote model endpoint.

## Stage 6: Local Index and Comparison

Goal: make previously read papers useful for later readings.

Deliverables:

- Local searchable index over paper cards and selected report fields.
- `paperlens query`.
- Prior-paper context injection for related-work comparison.
- Exportable comparison snippets.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens query --library /tmp/paperlens-demo \
  "attention mechanisms"
```

Pass criteria:

- Query returns stable paper IDs and short reasons.
- Standard report can include relevant prior-paper context.
- Private/confidential records are excluded unless explicitly included.

Current status: implemented with lightweight keyword search over records and
paper cards. Standard related-work reports inject matching prior-paper context
and exclude confidential cards by default. Embedding search remains deferred.

## Stage 7: Deep and Analysis Profiles

Goal: support advanced analysis beyond ordinary reading.

Deliverables:

- `deep` mode.
- `reviewer`, `reproduction`, `idea`, and `related-work` profiles.
- Claim/evidence, formula, experiment, and reproduction artifacts.
- Confidential handling for reviewer profile.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens read --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN --mode deep --profile reproduction
PYTHONPATH=src python -m paperlens read --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN --mode deep --profile reviewer --confidential
PYTHONPATH=src python -m paperlens read --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN --mode deep --profile reviewer --venue ieee
```

Pass criteria:

- Deep artifacts exist.
- Reviewer output diagnoses and recommends but does not edit source text by
  default.
- Confidential output is excluded from normal related-work context.
- Reviewer output records selected venue/rubric scaffold when `--venue` is
  supplied.

Current status: implemented as offline profile scaffolds. LLM-backed reviewer,
reproduction, idea, and related-work analysis remain deferred.

## Stage 8: Rubric Registry and Refresh

Goal: make reviewer mode venue-aware without hard-coding stale standards.

Deliverables:

- Rubric registry.
- Generic, AI/ML, IEEE, ACM, ACL, CVF, Springer, Elsevier, Nature, Science, and
  Cell family rubrics.
- Refresh modes: `offline`, `cached`, `refresh-if-stale`, `strict-latest`.
- Rubric update report.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens rubrics list
PYTHONPATH=src python -m paperlens rubrics check --venue ieee
PYTHONPATH=src python -m paperlens read --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN --mode deep --profile reviewer --venue ieee
```

Pass criteria:

- Cached rubric use works offline.
- Reviewer reports and run manifests include the selected rubric scaffold.
- Refresh does not upload manuscript text.
- Registry updates require explicit confirmation or a documented noninteractive
  flag.

Current status: implemented as offline rubric registry scaffold with reviewer
venue selection. Network refresh and official guideline diffing remain deferred.

## Stage 9: Export and Adapter Contract

Goal: let other systems consume PaperLens results without coupling to them.

Deliverables:

- `paperlens export`.
- JSON, Markdown card, wiki snippet, and shared-card formats.
- No direct writes to Obsidian, Zotero, project wikis, or other external systems
  from the core package.

Acceptance:

```bash
PYTHONPATH=src python -m paperlens export --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN --format json
PYTHONPATH=src python -m paperlens export --library /tmp/paperlens-demo \
  --paper PL-YYYY-NNNN --format wiki-snippet
```

Pass criteria:

- Export output is deterministic for unchanged inputs.
- External-system-specific writes are absent from the core package.

Current status: implemented for `json`, `markdown-card`, `wiki-snippet`, and
`shared-card`.

## Stage 10: Optional Workspace Adapter

Goal: integrate PaperLens with external research workspaces through optional
adapters.

Deliverables:

- Adapter code or scripts outside the PaperLens core.
- Local library initialization.
- Project wiki snippet proposal flow.
- Shared-knowledge promotion proposal flow.
- Confirmation gates before durable writes.

Acceptance:

- Candidate snippets can be generated from PaperLens exports.
- Project `research-wiki/` writes require confirmation.
- Shared-knowledge writes require confirmation.
- Complete reports remain in the local PaperLens library, not project wikis.

## Release Acceptance

A GitHub-ready release requires:

- Fresh clone install instructions.
- Passing compile and test checks in a clean environment.
- No private artifacts in git history.
- License and dependency license notes.
- Example using open-access or synthetic material.
- Clear statement of unsupported parser backends and optional dependencies.
