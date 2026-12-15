# Input and output contract

The top-level JSON accepts `table`, `summary`, `caption`, `context`, `extraction`, `grounding`. The extraction object has `claims`, `links`, `focus` arrays. Each claim has `id`, `quote`, `number_text`, `entity`, `metric`, `kind`, `condition`, `condition_quote`. Use exact original spans and do not correct them. Links use `a`, `b`, `field` (`entity` or `metric`) and verbatim `quote`; focus uses `target`, `label`, `quote`. See exact prompt in `prompts.py` / `_reference.py`. Optional grounding has `mappings` (claim ID, row, col, entity_axis), grounded only in labels. Use an empty object for deterministic-only grounding. Do not supply expected answers or corrected numbers.

The profile controls the decision path; V3 is the default. Recovery recalculates the baseline from the supplied extraction/grounding, rather than reading a previously computed baseline prediction. Output decisions are raw engine records; the separate source statement ledger is rendered from source cells. A ledger may withhold a decision if its cell is not available in the rendering schema. Rejected proposals are tracked separately and no claim-completeness guarantee is provided. Numeric qualifiers such as highest/lowest and derived comparisons are not verified. Unknown units, ranges, unsupported table layouts, missing labels and ambiguous repairs may be withheld. A source-supported repair can still be the wrong intended repair.

The library API does not accept gold arguments. The CLI rejects extra input keys. The optional live provider is not an independently evaluated adapter and has no hard budget cap. To reproduce research use original caches, not fresh calls.

## Experimental normalized route

Use `verify-normalized` with a separate source-reviewed schema config. See [TABLE_NORMALIZATION.md](TABLE_NORMALIZATION.md). The wrapper report is authoritative for this route; raw engine output is diagnostic. The original literal request and raw source-cell provenance are retained.

## Final narrative check (Summary / Verification)

`check-summary initial_report.json final_report.json [-o summary_check.json]` compares emitted source facts after the agent independently re-extracts and reruns the reconstructed narrative on the same source/config/profile. For normalized runs use the authoritative normalized reports only. Exit 0: matching nonempty ledger and all final decisions preserve; exit 1: comparison failure; exit 2: invalid input/execution error. This does not check prose directly, guarantee extraction completeness, or prove that the two reports use the same source. See [OUTPUT_MODES.md](OUTPUT_MODES.md). Audit mode retains original reports and does not require this second pass.
