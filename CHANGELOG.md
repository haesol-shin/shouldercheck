# Changelog

All notable changes to shouldercheck are documented here. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Project skeleton: documentation, CI, and issue and pull request templates.
- `shck check`: read-only report of dead links in a Markdown record base, with a TOML profile, frozen paths, per-path and inline ignores that should carry a reason, and text or JSON output.
- `shck check` reports links to headings that do not exist (`dead-anchor`) and resolves `[[wiki]]` links by stem, title or path; two candidates are reported as ambiguous, never guessed.
- `shck check` lists orphan files or folders, treating catalog files as link sources only; `frozen_manifests` freeze files listed by a manifest (an unreadable one exits 3); `--baseline` mutes earlier findings and `--paths` limits the listing to edited files.
- `shck check` reports missing or unexpected front matter fields (`missing-field`, with a fallback to `key: value` lines near the top and a per-folder rule) and aliases claimed by two documents (`alias-dup`).
- `shck check` flags oversized documents, over-long lines and over-budget maps (`size`), identical files (`dup-content`) and old `updated:` dates (`stale`); all three are opt-in through `[checks]`.
- Documentation for `shck check`: the profile reference, an example profile, and how agents call it.
- `shck find` ranks records by weighted fields (aliases, title, tags, summary, name, body) with Korean bigrams, exact-name order, superseded marking and linked neighbours; the order is deterministic and every printed string is masked.
- `shck find` keeps a derived index outside the record base, re-parses only files whose size or time changed, and falls back to memory when the index is locked or unusable; `--no-cache` skips it.
- `shck find` can search transcript files at a low rank through `[[find.tiers]]`: entries are split at a profile pattern, scored apart from the records, and listed after them, never above.
- `shck find` appends every call to a private query log outside the record base (`--caller`, `SHCK_CALLER`, `--session`, `--no-log`); queries are masked, snippets never logged, and day files older than 90 days are compressed in place, never deleted.
- `shck index` generates a capped root map with per-section caps and a fuller `index.md` for each section that overflows, marks every generated file, refuses to touch a hand-written one, and supports `--check`, `--diff` and a one-time `--adopt`.
- `shck eval` measures retrieval on a failure ledger and a probe set (Hit@k, MRR, abstention, lexical-overlap buckets) on live trees or git snapshots, `eval compare` applies an exact McNemar test, and `--gate` fails when a pinned case regresses.
- `shck gaps` checks facts extracted from a source against the records by string coverage (`present`, `weak`, `absent`), prints a seeded audit sample for the owner, and reports agreement with that audit.
- `shck report` counts failures per stage from the ledger, eval and gaps runs, audits and the query log, with Wilson intervals and no composite score.
- `shck pack` prints the sections named by `path#heading` selectors, or by `[resume]` in the profile, with a receipt of selector, characters and sha256; it stops with exit 2 on an unknown, ambiguous or out-of-root selector and when the text is over `max_chars`.
- `shck check` can report every line over `[size] line_chars` (`size`, off by default) with its line number and length.
- `[size] line_sections` restricts `line_chars` to named Markdown sections. `shck pack` documents the shared section and receipt contract without changing existing receipts.
- `shck pack` reports invalid file paths as selector errors without printing partial output.
- `shck check` reports a `[resume]` selector or `[size] line_sections` entry that reads no section or several (`selectors`, on at `error`), and names a `README` or `index` file by its folder when comparing aliases with file names.
- `moved.tsv` tables map old paths to the paths they moved to: `shck check` reports a link to a moved path as a `candidate` with `moved: <new path>` and an unusable row as `redirect`, and `shck find` shows the new path for an old-path query or link.
- `shck pack` applies `[resume] max_chars` only to the `[resume]` list; selectors on the command line use the built-in 50000 unless `--max-chars N` is given, so callers that relied on the profile cap for explicit selectors no longer get it.
