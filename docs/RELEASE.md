# Release Checklist

PaperLens is intended to be usable as a general open-source core. Private
workspace adapters should live outside this repository.

## Required Checks

```bash
.venv/bin/python -m compileall src tests scripts
PYTHONPATH=src .venv/bin/python scripts/acceptance_smoke.py
.venv/bin/python -m pytest
```

## Privacy Boundary

- Do not commit private PDFs, paper notes, reviewer manuscripts, prompts with
  private context, or generated personal libraries.
- Do not add private workspace paths or project-specific wiki/shared writes to core
  package code.
- Keep external adapters optional and explicit.

## Optional Dependencies

- Core install has no runtime package dependencies.
- `parse-pymupdf` adds PyMuPDF for fast local PDF text extraction.
- `parse-docling` adds Docling and its transitive dependencies. It is heavier
  and may initialize OCR/model assets on first use.
- LLM-backed reading uses an OpenAI-compatible endpoint only when configured.
  Offline reading remains available without a model or API key.

## Currently Deferred

- Accepted six-call LLM report generation requires an active local or remote
  OpenAI-compatible model endpoint.
- Embedding search is not implemented; current search is lightweight keyword
  matching.
- Rubric network refresh and official guideline diffing are not implemented.
- External writes to project `research-wiki/` or shared knowledge stores belong
  in adapters, not this core repo.

## GitHub Preflight

- Confirm `git status --short` is clean.
- Confirm `.venv`, caches, local libraries, PDFs, and generated private reports
  are ignored or absent.
- Confirm GitHub Actions passes on supported Python versions.
- Review README, usage, acceptance, and release docs for private paths.
- Tag only after tests pass from a fresh checkout or clean virtual environment.
