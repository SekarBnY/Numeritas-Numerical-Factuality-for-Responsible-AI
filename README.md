
# Numeritas: Numerical Factuality for Responsible AI

**Verify. Repair. Abstain.**

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Version](https://img.shields.io/badge/version-0.1.0-blue)
![Research](https://img.shields.io/badge/Research-Responsible%20AI-teal)
![Agent Skill](https://img.shields.io/badge/Agent%20Skill-Claude-orange)
![Tests](https://github.com/SekarBnY/Numeritas-Numerical-Factuality-for-Responsible-AI/actions/workflows/tests.yml/badge.svg)



Numeritas is a research-oriented Python framework and Agent Skill
for ambiguity-aware, evidence-constrained numerical verification
and selective correction in LLM-generated scientific summaries.

Rather than forcing corrections, Numeritas evaluates competing
source-supported repair candidates through contextual and
cross-claim evidence, abstaining when insufficient evidence
prevents a justified decision.

Originally developed as the research framework for
RAI Forum 2027.


## Key Features

- Evidence-constrained numerical verification.
- Explicit entity, metric, and value repair candidates.
- Contextual and cross-claim evidence fusion.
- Ambiguity-aware selective correction.
- Conservative abstention under insufficient evidence.
- Physical source-cell provenance.
- Deterministic and explainable decision-making.
- Python API and command-line interface.
- Claude Agent Skill integration.
- Offline reproducibility without external API calls
  when structured extraction is provided.



## Architecture

```mermaid
flowchart TD
    A[Scientific Source Table] --> C[Semantic Grounding]
    B[Generated Scientific Summary] --> E[Claim Extraction]
    E --> C
    C --> F[Numerical Verification]
    F --> G{Supported Claim?}
    G -->|Yes| H[Preserve]
    G -->|No| I[Repair Candidate Enumeration]
    I --> J[Contextual Evidence]
    I --> K[Cross-Claim Evidence]
    J --> L[Evidence Fusion]
    K --> L
    L --> M{Sufficient Evidence?}
    M -->|Yes| N[Repair]
    M -->|No| O[Abstain]
    C -->|Unresolved| P[Unassessed]
    H --> Q[Verification Report]
    N --> Q
    O --> Q
    P --> Q
```

## Research Status

Version: 0.1.0 — Research Preview

Numeritas supports two implementation profiles:

- `v3`: Independently evaluated research implementation.
- `guarded-recovery`: Post-hoc robustness-enhanced implementation.


## Research Results

Numeritas was developed and evaluated using scientific
tables derived from SciTaT, involving 160 unique papers
across development and evaluation stages.

| Metric | Independent V3 | Guarded Recovery |
|---|---:|---:|
| Decision Accuracy | 85.00% | 90.00% |
| Clean Preservation | 95.00% | 100.00% |
| Correction Accuracy | 90.00% | 90.00% |
| Explicit Abstention Recall | 70.00% | 80.00% |
| Safe Withholding | 100.00% | 100.00% |
| Audited Natural Coverage | 59.05% | 85.71% |
| Audited Corruption Restoration | 45.45% | 81.82% |

The V3 results represent independent paper-disjoint
evaluation. Guarded Recovery results represent post-hoc
offline robustness improvements reproduced in Google Colab.

Post-hoc results should not be interpreted as independent
generalization performance.


### Performance Visualization

![Numeritas Research Performance](docs/assets/research_results.svg)

The Guarded Recovery profile demonstrates substantial
post-hoc improvements in natural claim coverage and
corruption restoration without modifying the frozen
decision thresholds.

### Independent Baseline Comparison

![Numeritas Baseline Comparison](docs/assets/baseline_comparison.svg)

The independent controlled evaluation demonstrates
the effectiveness of evidence-constrained numerical
correction compared with direct LLM correction and
verification-only baselines.


### Software Validation

- 18 core engine unit tests.
- 26 Agent Skill self-tests, including core tests.
- 312/312 guarded-recovery prediction parity checks.
- 218/218 archived V3 prediction parity checks.
- Automated GitHub Actions testing.
- Reproducible offline evaluation.


## Limitations

Numeritas is a research preview, not a general-purpose
scientific fact-checker.

- Focuses on direct scalar numerical claims.
- Requires reliable scientific source tables.
- Natural-language extraction and semantic grounding
  may remain incomplete.
- Comparative, superlative, and complex mathematical
  reasoning are outside the evaluated scope.
- Source-supported corrections may still differ from
  the intended scientific claim.
- Guarded Recovery has not undergone a new independent
  evaluation.
- Live Claude integration is under validation.

Human review remains recommended for scientific publication.

## Install and try (no API keys)

```sh
python -m pip install .
c2fidelity examples/ambiguous.json
c2fidelity examples/context_resolved.json --profile guarded-recovery -o result.json
python -m unittest discover -s tests -v
```

Python >=3.10. No runtime dependencies. Inputs are raw rectangular or ragged string tables (first row headers, first column row labels), a summary, optional caption/context, and extracted claims plus optional label grounding. PDF/table extraction is not included. Without cached extraction, a caller must provide a provider or supply extraction through an agent. No automatic downloads or calls by default.

```python
import json
from c2fidelity import Verifier
with open("examples/context_resolved.json") as f:
    request = json.load(f)
result = Verifier(profile="v3").verify(**request)
print(result.to_dict())
```

`decisions` contains original quotes, action, physical cell `[row,column,canonical value,unit]` (zero-based including header), reasons, candidate evidence if applicable. `verified_statements` contains deterministic source statements; it is **not** a fluent rewritten summary. Rejected proposals and withheld records are separate. `unassessed` is not explicit `abstain`.

## Optional provider

Use `OpenAICompatible(api_key=..., model=..., base_url=...)` or a callable `(prompt, *, stage) -> dict`. The CLI requires `--live --model MODEL --base-url HTTPS_URL` to enable calls; keys are read from an environment variable. No retries or provider billing cap. Live adapter is not part of offline experimental parity: the package uses V3 label-only fallback, not the original shared V2/V3 comparison union. Caption/axis labels may themselves contain numbers. Do not send confidential source text without permission. See `docs/INPUT_OUTPUT.md`.

## Research evidence

| Metric | Independent V3 | Post-hoc guarded recovery |
|---|---:|---:|
| Controlled decisions (60) | 51/60 | 54/60 |
| Correct repairs (20) | 18/20 | 18/20 |
| Clean preservation (20) | 19/20 | 20/20 |
| Explicit abstention (20) | 14/20 | 16/20 |
| Safe withholding (20) | 20/20 | 20/20 |
| Natural proposal coverage (116) | 62/116 | 90/116 |
| Audited eligible coverage (105) | 62/105 | 90/105 |
| Audited corruption restoration (11) | 5/11 | 9/11 |

These are archived research outcomes, not fresh package benchmarks. Reproduction checks compare action/cell signatures; they do not establish generalization. See `docs/RESEARCH.md` and `experiments/check_parity.py`.

## Source layout

`decision.py` frozen engine; `_legacy_normalization.py` extraction validation; `_reference.py` source grounding helpers; `_frontend.py` original V3 normalization/grounding/verification; `recovery.py` isolated recovery treatment and gate; `pipeline.py` public API; `providers.py` optional provider; `cli.py` entry point. Internal modules deliberately preserve notebook function dependencies rather than redesigning the evaluated algorithm.

## Release status

This is a local repository draft, not a published GitHub or PyPI release. The author must confirm name availability, choose a code license, verify benchmark redistribution permissions and forum rules, and finalize citation metadata before public release. No private research archives, audit workbook, API credentials, or third-party papers are bundled. See `docs/RELEASE_CHECKLIST.md`.

## Validation status

312/312 guarded-recovery run signatures and 218/218 saved V3 baseline run signatures matched the research archives. All 18 unit tests passed, including after installing the wheel in a clean environment. See [validation report](docs/VALIDATION.md). No Agent Skill is shipped in this phase.
