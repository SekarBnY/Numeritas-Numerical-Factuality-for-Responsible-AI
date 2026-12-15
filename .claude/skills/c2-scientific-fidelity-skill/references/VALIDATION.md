# Package validation

The package was refactored from the final V3 and Colab reproduction code. Action/cell signatures were checked against the actual private experiment archives, not hardcoded metric totals.

| Check | Result |
|---|---|
| Guarded-recovery action/cell parity | 312/312 runs |
| V3 action/cell parity against complete saved baseline predictions | 218/218 runs |
| Unit tests | 18/18 |
| Wheel build and clean Python 3.13 environment install | Pass |
| Installed CLI example | Pass |
| Additional paid API calls | 0 |

The 94 DeepSeek runs have no separately archived full V3 prediction list in the parity script's comparison input; they are included in the 312 treatment parity checks but excluded from the 218 direct baseline checks. The comparison covers action and physical cell per claim, not exact equality of every metadata field. Invalid cached extraction envelopes are treated as empty in the parity runner only, preserving the archived no-decision behavior. The public API rejects malformed envelopes.

Run `python experiments/check_parity.py /path/to/private/archives` to repeat the private checks. The archives are not redistributed here. `validation.json` is an aggregate execution record; the detailed report is private. CI is configured for Python 3.10–3.12, but those versions and GitHub Actions have not been executed here. At the time of the original package validation, provider and agent-platform live integration had not been tested. Software parity is not a new independent scientific evaluation.

## Skill 0.2.0-dev

The original 11 core files are byte-identical to the v0.1.0 bundle. The adapter is copied from the generalized normalization add-on unchanged. See `skill-validation.txt` for local self-test results. No independent benchmark or hosted integration of the updated Skill has been performed.

## Skill 0.3.0-dev

Local regression: 65/65 tests passed (55 previous tests, including updated version assertion, plus 10 schema tests). All 11 original core files are byte-identical to the supplied 0.2.0-dev archive. The normalization adapter alone changes within the vendor package. The literal Table 3 replay with the frozen extraction and source-reviewed span metadata produced 31 preserve and 2 unassessed. This is a development replay on a previously inspected table, not independent research evaluation. The archived transcription and stated spans were used without independently checking the PDF. Hosted Claude execution of this version and a new unseen-paper evaluation remain outstanding. See the separate audit bundle for inputs and outputs.

## Skill 0.3.0-dev — three output modes (final scope)

Local Python self-test: 73/73 passed (65 prior tests and 8 summary-check tests). The latter exercise real original and normalized engine reports, repair-to-preserve transitions, changed source relations, omitted or duplicated facts, withheld/rejected proposals, profile mismatch, and CLI status/input immutability. All 12 vendored Python files (11 core and one adapter) and the existing engine manifest remain byte-identical to the supplied v0.3.0-dev ZIP. The only code changes are the skill CLI and its new report comparison helper. No additional API calls or new research evaluation. The agent-facing modes are instruction-driven, not three independently implemented LLM engines. The helper compares reports, not free prose or extraction completeness. Hosted Claude mode selection, final narrative extraction/reconstruction, and automatic routing must still be tested; a failed reconstruction has a deterministic ledger fallback. See OUTPUT_MODES.md.
