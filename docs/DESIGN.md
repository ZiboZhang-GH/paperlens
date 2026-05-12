# PaperLens Design Notes

PaperLens is split into a general core and optional external adapters.

The core owns:

- input resolution,
- optional remote PDF fetch,
- parser adapters,
- stable artifacts,
- reading modes,
- analysis profiles,
- local library indexing,
- exports.

Adapters own workspace-specific writes, such as project wiki updates or shared
knowledge promotion.

## Parser Backends

Parser backends are optional. The core package keeps a standard-library fallback
for smoke tests and clear failure behavior.

- `basic`: low-fidelity PDF byte fallback.
- `pymupdf`: optional fast local parser.
- `docling`: optional structured document parser with OCR disabled by default.
- `docling-ocr`: optional structured document parser with OCR enabled for
  scanned or image-based PDFs.

Docling is preferred as the next high-quality backend because it provides a
general document conversion API and export methods while keeping PaperLens core
decoupled from private workspace assumptions.

## Depths and Profiles

Depths control how much reading output is generated:

- `skim`
- `quick`
- `standard`
- `deep`

Profiles control the evaluation lens:

- `default`
- `reviewer`
- `reproduction`
- `idea`
- `related-work`

## Reviewer Rubrics

Reviewer profile should use a rubric registry. The default refresh policy is:

```yaml
mode: refresh-if-stale
default_stale_after_days: 90
journal_family_stale_after_days: 180
publisher_family_stale_after_days: 180
strict_latest_on_submission_review: true
```

Rubric refresh must use official or allowlisted sources and must not upload
confidential manuscript text.

## LLM Backends

LLM-backed reading uses OpenAI-compatible chat completions.

- `openai-compatible`: remote provider mode, requires an API key.
- `local-openai`: local provider mode, does not require an API key and defaults
  to `http://localhost:11434/v1`.

Other providers should be added as adapters rather than hard-coded into report
generation.

## Metadata And Fetch

Metadata resolution uses official public services where possible:

- arXiv inputs use the arXiv API and Atom metadata.
- DOI and title inputs use Crossref when available, falling back to minimal
  local records if the network lookup fails.
- Set `PAPERLENS_CROSSREF_MAILTO` to use Crossref's polite API pool.

Remote fetch only downloads PDFs when a direct PDF URL is available from arXiv,
Crossref metadata, or the user-provided URL. It does not bypass publisher
access controls.
