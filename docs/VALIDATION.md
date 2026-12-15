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

Run `python experiments/check_parity.py /path/to/private/archives` to repeat the private checks. The archives are not redistributed here. `validation.json` is an aggregate execution record; the detailed report is private. CI is configured for Python 3.10–3.12, but those versions and GitHub Actions have not been executed here. Provider and agent-platform live integration have not been tested. Software parity is not a new independent scientific evaluation.
