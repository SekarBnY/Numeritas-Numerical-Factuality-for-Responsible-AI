# Experimental schema-configured table normalization

Numeritas Skill 0.3.0-dev. The original engine is unchanged; the adapter is opt-in.

```sh
python <skill-dir>/scripts/c2_skill.py verify-normalized request.json --config config.json --out normalized_run
```

Use a new output directory. The default profile for this command is guarded-recovery. The original `verify` still defaults to v3.

## Input contract

Use the original Verifier request format with an explicit cached extraction. Tables must be rectangular string matrices with one header row, unique header names, and a designated entity column (first column by default). Specify actual header strings in the config:

- `entity_column`: optional exact source header for the entity; defaults to the first header. The engine copy places this column first, keeping other columns in their original relative order.
- `merged_cells`: optional array of explicit vertical condition-column spans, e.g. `[{"column":"Split","start_row":2,"end_row":3}]`. Source rows are zero-based with header row 0; bounds are inclusive. Each span must cover at least two data rows, begin at a nonempty anchor, have exactly empty-string continuation cells, and not overlap another span in that column. Only configured condition columns are eligible. The agent must verify the actual visual merge and record its source evidence; the adapter validates structural consistency, not the PDF itself. Do not infer a span from empty cells.
- `condition_columns`: columns forming the experimental condition (may be empty).
- `metric_columns`: eligible metric columns, nonempty.
- `metric_aliases`: optional mapping from extracted metric label to source header, e.g. `{"Accuracy":"Accuracy (%)"}`. Aliases do not change units. Review against source.
- `condition_aliases`: optional mapping from extracted condition to an AND of literal source header/value pairs, e.g. `{"fast on A":{"Mode":"fast","Dataset":"A"}}`. These are explicit, source-reviewed assumptions, not automatically proven semantics. No numeric measurement values are used by the resolver. Experimental setup labels may contain numbers.
- `numeric_markers`: optional suffix markers with verbatim caption evidence, e.g. `{"†":"† = statistically significant"}`. Only a narrowly recognized scalar followed by documented markers is stripped. This does not verify the footnote's assertion or statistical significance.

Exact entity labels are required. Matching is case/whitespace normalized; there is no fuzzy entity resolution. Existing mappings are replaced by adapter mappings. No claim-number matching, non-N/A inference, arbitrary marker stripping, numeric scale conversion, derived arithmetic, hierarchical headers, horizontal merges, implicit vertical merge inference or automatic PDF reading are implemented. Unsupported layouts may be rejected or withheld. Only configure columns and aliases justified by the actual source; incorrect configuration can still yield misleading results.

## Output

- `original_request.json`: untouched original request.
- `adapted_input.json`: copied table with composite labels, numeric metadata excluded, documented scalar suffixes separated. Unresolved claims are marked non-direct in this engine-only copy, and links/focus referencing them are excluded so they do not become numeric anchors. Original summary and quotes are unchanged.
- `provenance_ledger.json`: every physical cell, raw/normalized strings, marker evidence, row metadata, claim resolution and config.
- `engine_verification.json`: raw original engine report on the adapted request; diagnostic only.
- `normalized_verification.json`: authoritative report for this adapter run. Keeps all original claim IDs, withholds alignment disagreements, excludes repairs that change experimental-condition fields, and adds original raw cell provenance to emitted statements. This is a separate wrapper policy, not an alteration of the core scoring algorithm.

Authoritative report `row`/`col` and ledger `row`/`col` always identify the literal source. `engine_row`/`engine_col` identify the internal table, and `engine_to_source_columns` maps internal columns back to source columns. Condition `condition_sources` and continuation `merged_from` identify the original anchor. Raw engine output coordinates are internal. The original request is unchanged. No statement is a full-summary verification. A supported correction need not match the author's intended claim. Context/cross-claim behavior can change because the adapted labels and eligible evidence change. The wrapper has not been validated on the full archived research benchmark, independently sampled papers, or a hosted Claude/Gemini environment. Do not describe these tests as research accuracy. The original verify command remains unchanged. The new Skill runner exposes normalization as a separate command. Hosted execution of the updated skill still requires validation.

