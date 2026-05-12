# PaperLens Design Notes

PaperLens is split into a general core and optional external adapters.

The core owns:

- input resolution,
- parser adapters,
- stable artifacts,
- reading modes,
- analysis profiles,
- local library indexing,
- exports.

Adapters own workspace-specific writes, such as project wiki updates or shared
knowledge promotion.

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

