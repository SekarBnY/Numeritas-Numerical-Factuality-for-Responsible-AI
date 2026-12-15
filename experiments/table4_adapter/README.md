# Table 4 post-hoc diagnostic adapter

A portable replay of the Claude diagnostic for the supplied Table 4. This is not a universal adapter, a new independent benchmark, or an update to the frozen v0.1.0 engine. Rules for condition aliases, column aliases, footnotes and the N/A eligibility criterion are specific to this table. The N/A criterion is a structural assumption. The adapter deliberately rejects a different source table or caption. The original extraction and summary remain unchanged in the natural replay. The two corruption smoke tests manually update cached extraction and links, so they do not test automatic extraction.

From the repository root with the editable c2fidelity package installed:

```powershell
python experiments/table4_adapter/adapter.py --out experiments/table4_adapter/output
python experiments/table4_adapter/test_adapter.py
python -m unittest discover -s tests -v
```

The output directory must not already exist. The input fixture is never overwritten. Use another output directory to repeat the diagnostic. Files contain a transcribed scientific table; keep this add-on local until distribution permissions and research publication arrangements are clear. Do not add it to public Git history without reviewing those permissions. No APIs or extra Python dependencies are used.
