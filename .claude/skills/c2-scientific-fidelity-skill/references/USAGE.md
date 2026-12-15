# Installation and testing

This is a private integration draft for Numeritas Skill v0.3.0-dev (core engine v0.1.0). The original 11 core engine files and one experimental normalization adapter are bundled under `scripts/vendor/c2fidelity`; its SHA-256 manifest is checked before every command. Do not redistribute publicly until the research team approves licensing and authorship. No private benchmark, paper files, cache, or API credentials are bundled.

## Claude web / desktop

Enable code execution and file creation in Claude Settings > Capabilities if available. In the sidebar, open Plugins > Add > Upload plugin (or Customize > Skills > + > Create skill > Upload a skill on the older interface). Upload the skill ZIP without extracting it. Confirm the skill is enabled. Availability depends on account and organization settings. Official guide: https://support.claude.com/en/articles/12512180-use-skills-in-claude

Start a new conversation and ask: “Use C2 Scientific Fidelity. Run its bundled self-test and the three bundled examples, report the actual actions and source cells, and tell me if any execution failed. Do not call another API.” Inspect the code execution transcript and ask for the generated JSON if necessary. The agent must actually execute the script, not predict the outputs. Then try a fresh table and summary; do not provide extraction JSON. Request both the report and `verification.json`.

## Claude Code in VS Code / terminal

Extract the ZIP into `.claude/skills/` inside your project. The correct location is `.claude/skills/c2-scientific-fidelity-skill/SKILL.md`. Keep the entire skill folder together, including scripts/vendor. From the project directory with your virtual environment active:

```powershell
python .claude/skills/c2-scientific-fidelity-skill/scripts/c2_skill.py self-test
python .claude/skills/c2-scientific-fidelity-skill/scripts/c2_skill.py verify .claude/skills/c2-scientific-fidelity-skill/examples/context_resolved.json --profile guarded-recovery -o c2_skill_result.json
```

If Claude Code is installed and signed in, start `claude` from the project root and invoke `/c2-scientific-fidelity-skill` with your task or ask Claude to use the skill explicitly. Restart the session if the skill is not discovered. Shell/file permissions may require user approval. Claude Code itself may consume your Claude plan usage or API quota; the C2 runner does not call APIs. Official guide: https://code.claude.com/docs/en/skills

## Fresh integration smoke test (not an experiment)

Provide the following table and summary directly to Claude, without prepared JSON:

| System | Accuracy (%) | F1 (%) |
|---|---:|---:|
| Atlas | 82 | 80 |
| Nova | 91 | 89 |

Summary: “We focus on Atlas. Atlas achieves 91% accuracy and an F1 score of 80%.”

Ask it to extract all atomic claims from the summary, run C2 with v3, and return the exact JSON and a table of decisions. Expected in a correct extraction: Atlas accuracy repaired to 82% (row 1, col 1), Atlas F1 preserved at 80% (row 1, col 2). Actual outcomes depend on Claude's extraction. If it fails, record the actual output instead of changing the summary or numbers to force a pass.

Then remove “We focus on Atlas.” and test the isolated sentence “Atlas achieves 91% accuracy.” Expected: abstain due to two supported repairs with no discriminative evidence. No claims should be presented as verified for this isolated ambiguous case. Confirm the actual code was run.

## Publication

This skill is a portable integration layer, not a newly evaluated method. Use the existing project repository; copy the entire skill directory under `skills/` for distribution or `.claude/skills/` for local Claude Code. Preserve original package version and report the selected profile. Public release requires license, authorship, and supervisor approval. Claude web/Code execution has not been tested by the package builder; local runner tests do not prove live agent behavior.

## Normalized workflow

See [TABLE_NORMALIZATION.md](TABLE_NORMALIZATION.md). From the skill directory:

```sh
python scripts/c2_skill.py verify-normalized examples/normalization_demo.json --config examples/normalization_demo_config.json --out normalization_demo_run
```

Expected 1 preserve, raw source `0.82†`, cell (2,2). Do not reuse an existing output directory. Updated Skill hosted integration is not yet tested.

## Normal use: three modes

Enable the Skill and use a fresh Claude session. Upload the source paper and ask one of the following:

- Summary: `Summarize this paper using Numeritas.`
- Verification: `Verify the numerical claims in this summary using Numeritas.` (include the original summary and source paper.)
- Audit: `Perform a numerical fidelity audit of Table 2 using Numeritas.`

The Skill selects a route and mode internally. Summary and Verification reconstruct a narrative from authoritative emissions and recheck it using the actual engine and `check-summary`; if the final check fails, they return clearly labeled ledger statements instead. Audit returns the full evidence trail. See [OUTPUT_MODES.md](OUTPUT_MODES.md) for exact output contracts and limitations. No new engine or adapter behavior is introduced. Hosted acceptance of the three-mode workflow is pending.
