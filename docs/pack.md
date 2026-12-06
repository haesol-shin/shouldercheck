# `shck pack`

`shck pack` prints the sections of a record base that a session must read, then one receipt that proves which text was printed. A caller can run it at the start of a session so that what to read is decided by a list in the profile, not by the model.

```sh
shck pack [SELECTOR...] [--json] [--max-chars N] [--root DIR] [--config FILE]
```

## Guarantees

- **Read-only.** It reads the named files and writes nothing.
- **No model, no network.** Standard library only.
- **Byte-identical.** The same files and selectors give the same output: stable order, no timestamps, so the output can sit in a cached prompt prefix.
- **All or nothing.** If any selector fails or the total selected text is over the cap, it writes no stdout and exits `2`.
- **One cap per request.** `[resume] max_chars` caps only the `[resume]` list, so it keeps the session-start text small without blocking a section asked for by name. Selectors on the command line use the built-in `50000`. `--max-chars N` replaces the cap for either list.
- **Text as written.** Unlike `shck find`, it does not mask anything. The receipt hashes what is printed.

## Selectors

A selector is `path` for a whole file, or `path#heading text` for one section. Split at the first `#` and trim whitespace around both parts. Use the heading text without its opening Markdown `#` marks (for example, `notes.md#Work Plan` selects `## Work Plan`). Paths are relative to the profile root and may not leave it: a `..` path, an absolute path or a symlink that points outside is refused.

Only ATX headings outside front matter and code can open or end a section: up to three leading spaces, then one to six `#` marks followed by a space, tab or end of line. Trim whitespace around the heading text and ignore closing hashes preceded by a space or tab. Matching is case-sensitive: `notes.md#Plan` matches `## Plan`, `## Plan(draft)` and `## Plan v2`, not `## Planning` or `## plan`. The prefix delimiter is a literal space or `(`.

A section starts at the matching heading line, inclusive, and stops before the next heading of the same or a higher level, or at the end of the file. It includes nested headings and code blocks. A whole-file selector includes front matter.

### Heading scan

Scan the LF-normalized lines after BOM removal. Front matter starts only on the first line if it is exactly `---` after trimming trailing whitespace. It ends at the first later line that is `---` or `...` after the same trim. Skip both delimiters and everything between them without parsing YAML. If no closing delimiter exists, scan from the first line as usual. Leading whitespace and preceding blank lines are not ignored when identifying the opening delimiter.

For code detection only, strip repeated blockquote prefixes from each line: up to three whitespace characters, `>`, and at most one whitespace character. Test headings against the original line, not this stripped line. In the code scan, indentation counts each leading space as one and tab as four.

Outside a fence, a run of at least three backticks or tildes after optional whitespace opens a fence. A backtick opener cannot have another backtick after that initial run. An opener indented four or more columns is ignored unless the scan is in a list. Inside a fence, a line closes it only if, after stripping quote prefixes and surrounding whitespace, it consists entirely of the opening marker character repeated at least as many times as in the opener. Neither delimiter is a heading. Fence state does not track quote depth: leaving a quote does not close its fence, and an unclosed fence hides all later headings.

The scan starts outside a list and as if after a blank line. Outside a fence, a blank line sets the after-blank flag without clearing list state. If a nonblank line did not open a fence, skip it as indented code when its indentation is at least four, the flag is set and the scan is not in a list. Otherwise clear the flag and update list state: a list marker (`-`, `*`, `+` or one to nine decimal digits followed by `.` or `)`, then whitespace or end of line) starts a list, and any other line with zero indentation ends it. A fence opener clears the after-blank flag without changing list state; its contents and closer leave both flags alone.

Pack requires exactly one matching heading for a section selector. Zero matches is an error; multiple matches are an error that also lists their line numbers, even if one match is exact.

## Receipt normalization

1. Decode the file as UTF-8, discarding one leading byte order mark (BOM), if present. Replace every CRLF with LF, then replace each remaining CR with LF.
2. Take the selected lines, including the original heading line for a section. Join them with LF, then remove trailing whitespace from the resulting text (Python `str.rstrip()`, without an argument). This removes trailing blank lines and whitespace at the end of the last nonblank line; whitespace on earlier lines stays.
3. Encode the resulting text as UTF-8 and compute its SHA-256 in lowercase hexadecimal. Do not include a final LF, an output fence, or any receipt metadata. `chars` counts Unicode code points in that same text, not bytes.

For other implementations, trailing whitespace here is U+0009–000D, U+001C–0020, U+0085, U+00A0, U+1680, U+2000–200A, U+2028–2029, U+202F, U+205F and U+3000.

The [shared JSON vectors](../tests/memory/section_vectors.json) are an array of cases. Encode `file_text` as UTF-8 and store those exact bytes at the path in `selector`, without converting line endings. Each case expects `text` and `sha256`, or an `error` containing the expected diagnostic.

## Profile

```toml
[resume]
selectors = ["notes/project.md#Now", "notes/decisions.md#Storage"]
max_chars = 50000
```

| Key | Default | Meaning |
|---|---|---|
| `selectors` | none | The list used when no selector is given on the command line. Selectors on the command line replace it. |
| `max_chars` | `50000` | Most characters, summed over the `selectors` of this table, that may be printed. It does not apply to selectors on the command line. |

No selector on the command line and none in `[resume]` is an error.

## Output

Each selector is printed as a fenced block, in the order given. The fence is longer than any run of backticks inside the text, so the text cannot close it. One receipt block ends the output; each line is `sha256`, characters, selector:

````text
shck pack

[1] notes/project.md#Now
```md
## Now

the state
```

receipt
```text
<sha256>  <characters>  notes/project.md#Now
```
````

`--json` prints the same text and receipt fields:

```json
{"total_chars": 17, "sections": [{"selector": "notes/project.md#Now", "chars": 17, "sha256": "<sha256>", "text": "## Now\n\nthe state"}]}
```

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Printed. |
| `2` | Usage, config or selector error: unknown `[resume]` key, no selectors, a missing file, no or several matching headings, a path outside the root, text that is not UTF-8, or the cap (`[resume] max_chars` or `--max-chars`). |
