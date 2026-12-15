"""Portable Table 4 diagnostic adapter. Not a general table normalizer.
Adapted from the Claude diagnostic: no changes to the frozen C2 engine.
Only run with the bundled Table 4 source and claims from that same table.
"""
import argparse
import copy
import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def adapt(orig, src):
    # Fail closed on a different table/caption. The mappings are Table 4-specific.
    reference = read_json(HERE / "source_table.json")
    if src["table"] != reference["table"] or src["caption"] != reference["caption"]:
        raise ValueError("This diagnostic adapter supports only the bundled Table 4 source.")
    if orig["table"] != src["table"] or orig["caption"] != src["caption"]:
        raise ValueError("Request and source table/caption differ.")
    T=src['table']; caption=src['caption']; H=T[0]
    LEGEND={"⋆":("recommended deployment model","caption"),"†":("best value per metric","caption"),
            "‡":("evaluated at native 1,024-token context","caption")}
    MARK=re.compile('[⋆†‡]')
    NUM=re.compile(r'^[−+-]?\d+(?:\.\d+)?$')
    # ---------- 1. cell-level normalisation + provenance ledger ----------
    cell_ledger=[]; A=[]
    def led(r,c,o,a,ann,kind): cell_ledger.append(dict(row=r,col=c,original=o,adapted=a,annotations=ann,transformation=kind,
            header=H[c] if r else None,model=T[r][0] if r else None))
    rowinfo={}
    for r,row in enumerate(T):
        out=[]
        for c,s in enumerate(row):
            ann=[dict(marker=m,legend=LEGEND[m][0],legend_source=LEGEND[m][1]) for m in MARK.findall(s)]
            clean=MARK.sub('',s).strip()
            if r==0 or c==0:
                out.append(s)                                    # header and model cells handled below
                if r==0 and c>=1: led(0,c,s,s,[],'unchanged header cell')
            else:
                out.append(clean)
                if ann and c>=2: led(r,c,s,clean,ann,"footnote marker separated from numeric value"); 
                elif ann: led(r,c,s,clean,ann,"footnote marker separated from Input label (marker is a table annotation)")
                elif NUM.match(clean): led(r,c,s,clean,[],"unchanged numeric cell")
                else: led(r,c,s,clean,[],"unchanged non-numeric cell")
        A.append(out)
        if r:
            inp=A[r][1]; ann=[a for c in (1,) for a in [dict(marker=m,legend=LEGEND[m][0]) for m in MARK.findall(T[r][c])]]
            ctx=None; why=None
            if "(512 tok)" in inp: ctx="512-token truncation"; why="explicit '(512 tok)' in the row's own Input cell"
            if any(a['marker']=='‡' for a in ann): ctx="native 1,024-token context"; why="‡ legend in caption: 'evaluated at native 1,024-token context'"
            rid=f"{T[r][0]} | {inp}"+(f" | {ctx}" if ctx and "(512 tok)" not in inp else "")
            A[r][0]=rid; rowinfo[r]=dict(row=r,model=T[r][0],input_clean=inp,context=ctx,context_evidence=why,input_annotations=ann,composite_id=rid,original_model_cell=T[r][0],original_input_cell=T[r][1])
            led(r,0,T[r][0],rid,[],"composite row identifier (model | input [| caption/row-label-resolved context])")
    A[0][0]="Model | Input"; led(0,0,T[0][0],A[0][0],[],"composite header for first column")
    assert len({ri['composite_id'] for ri in rowinfo.values()})==9, "composite ids must be unique"
    # table-level defaults are RECORDED but never used for row selection
    table_defaults=[dict(statement="all rows without ‡ use 512-token truncation",source="caption",used_for_row_selection=False,
      reason="explicit row-level evidence takes precedence; applying the default would make rows 5 and 6 indistinguishable")]
    # ---------- 2. value-blind claim resolver ----------
    METRIC={"accuracy":(2,"header 'Accuracy'"),"macro f1":(3,"header 'Macro F1'"),"macro precision":(4,"header 'Macro P' (P = precision, abbreviation)"),
            "macro recall":(5,"header 'Macro R' (R = recall, abbreviation)"),
            "headline-minus-full-text f1 difference":(6,"header '∆F1 (H−F)' + caption '∆F1 (Headline only − Full text)'")}
    COND={"headline + body input":("inp","Headline + body"),"full text (headline + body)":("inp","Headline + body"),"headline and body text":("inp","Headline + body"),
          "headline-only input":("inp","Headline only"),"headline-only":("inp","Headline only"),"the headline alone":("inp","Headline only"),"headline text only":("inp","Headline only"),
          "512-token truncation":("ctx","512-token truncation"),"native 1,024-token context":("ctx","native 1,024-token context"),"at 1,024 tokens":("ctx","native 1,024-token context")}
    def resolve(c):                       # c has ONLY id, kind, entity, metric, condition
        assert set(c)=={'id','kind','entity','metric','condition'}
        ev=[]; 
        if c['kind']!='direct': return dict(id=c['id'],status='out_of_scope',reason=f"non-direct ({c['kind']}) claim: derived/comparative; not a table-cell claim",evidence=ev)
        models={ri['model'] for ri in rowinfo.values()}
        if c['entity'] not in models: return dict(id=c['id'],status='out_of_scope',reason=f"entity '{c['entity']}' is not a table row label; caption-only quantity",evidence=ev)
        m=METRIC.get(c['metric'].casefold())
        if not m: return dict(id=c['id'],status='unresolved',reason=f"metric '{c['metric']}' has no supported header alignment",evidence=ev)
        col,mw=m; ev.append(f"metric '{c['metric']}' -> col {col}: {mw}")
        cand=[r for r,ri in rowinfo.items() if ri['model']==c['entity']]; ev.append(f"entity '{c['entity']}' -> candidate rows {cand}")
        if c['condition']:
            k=COND.get(c['condition'].casefold())
            if not k: return dict(id=c['id'],status='unresolved',reason=f"condition '{c['condition']}' not alignable to table/caption",evidence=ev)
            kind,val=k
            cand=[r for r in cand if (rowinfo[r]['input_clean'].startswith(val) and (val!='Headline only' or rowinfo[r]['input_clean']=='Headline only')) ] if kind=='inp' \
                 else [r for r in cand if rowinfo[r]['context']==val]
            ev.append(f"condition '{c['condition']}' ({kind}='{val}') -> candidate rows {cand}")
        if col==6 and len(cand)>1:
            elig=[r for r in cand if T[r][6]!='N/A']
            ev.append(f"∆F1 structural eligibility: rows whose ∆F1 cell is not the placeholder 'N/A' -> {elig} (value of the cell is NOT compared with the claim)")
            cand=elig
        if len(cand)!=1: return dict(id=c['id'],status='unresolved',reason=f"{len(cand)} candidate rows remain {cand}; not guessing",evidence=ev)
        r=cand[0]
        if col==6 and T[r][6]=='N/A': return dict(id=c['id'],status='unresolved',reason="target ∆F1 cell is N/A",evidence=ev)
        return dict(id=c['id'],status='resolved',row=r,col=col,reason="; ".join(ev),evidence=ev)
    claims=orig['extraction']['claims']
    res=[resolve({k:c[k] for k in('id','kind','entity','metric','condition')}) for c in claims]
    maps=[dict(id=x['id'],row=x['row'],col=x['col'],entity_axis='row',reason=x['reason']) for x in res if x['status']=='resolved']
    # ---------- 3. adapted request: frozen summary + frozen extraction, adapted table + resolver mappings ----------
    req=copy.deepcopy(orig); req['table']=A; req['grounding']={"mappings":maps,"focus_mappings":[]}
    assert req['summary']==orig['summary'] and req['extraction']==orig['extraction'] and req['caption']==orig['caption']
    ledger = dict(label="POST-HOC INPUT-NORMALIZATION PROVENANCE LEDGER (diagnostic; not independent evaluation)",
      source_table_file="source_table.json (unchanged)",coordinate_convention="zero-based physical (row, col); header row = 0",
      marker_legend={k:dict(meaning=v[0],source=v[1]) for k,v in LEGEND.items()},table_level_defaults=table_defaults,
      row_identifiers=list(rowinfo.values()),cells=cell_ledger,claim_resolution=res,
      guards=dict(resolver_inputs=["id","kind","entity","metric","condition"],value_blind=True,
       note="quote and number_text are never passed to the resolver; the resolver reads only N/A-vs-numeric status of ∆F1 cells, never a numeric value"))
    return req, ledger


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "structured_input.json")
    parser.add_argument("--out", type=Path, required=True, help="New output directory (must not exist)")
    args = parser.parse_args()
    from c2fidelity import Verifier
    original = read_json(args.input)
    request, ledger = adapt(original, read_json(HERE / "source_table.json"))
    result = Verifier(profile="guarded-recovery").verify(**request).to_dict()
    args.out.mkdir(parents=True, exist_ok=False)
    for name, data in [("adapted_input.json", request), ("provenance_ledger.json", ledger), ("adapted_verification.json", result)]:
        (args.out / name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    counts = Counter(x["action"] for x in result["decisions"] + result["rejected_proposals"])
    print({key: counts[key] for key in ("preserve", "repair", "abstain", "unassessed")})
    print("Output:", args.out)

if __name__ == "__main__":
    main()
