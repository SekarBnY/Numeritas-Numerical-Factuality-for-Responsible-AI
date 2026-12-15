"""Private archive action/cell parity check; does not execute notebooks or call providers.
Run after installation: python experiments/check_parity.py /path/to/research-archives
Expected files are named as in the original Colab run. Do not publish these files blindly.
"""
import argparse, json, zipfile, hashlib, time
from pathlib import Path
from c2fidelity import Verifier

def records(z,n):return [json.loads(l) for l in z.read(n).splitlines() if l.strip()]
def byid(z,n,k='case_id'):return {r[k]:r for r in records(z,n)}
def signature(rows):return sorted((str(r['claim_id']),r['action'],tuple(r.get('cell') or ())) for r in rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('archives',type=Path);p.add_argument('--output',type=Path,default=Path('regression-report.json'));a=p.parse_args();d=a.archives
 names=['c2_final_v3_results (1).zip','C2_V3_Offline_Reproduction_Results.zip','c2_day7_full_results.zip','c2_day7_gpt_budget_results.zip']
 start=time.perf_counter(); checks=[];baseline=Verifier();treatment=Verifier('guarded-recovery')
 with zipfile.ZipFile(d/names[0]) as z,zipfile.ZipFile(d/names[1]) as expected,zipfile.ZipFile(d/names[2]) as d7,zipfile.ZipFile(d/names[3]) as gpt:
  for f in (z,expected,d7,gpt):assert f.testzip() is None
  sources=byid(z,'fresh_sources.jsonl','sample_id');inputs=byid(z,'fresh_controlled_inputs.jsonl');corrupt=byid(z,'fresh_corruption_plan.jsonl')
  target=byid(expected,'results/predictions.jsonl'); archived_target=byid(expected,'results/archived_predictions.jsonl'); archived=byid(z,'replay_runs.jsonl')
  def check(x,r,st,cohort,cid,old,desired):
   args={k:x[k] for k in ('table','summary','caption','context') if k in x};args.update(extraction=r.get('extraction'),grounding=r.get('grounding') or {})
   # Some archived failed runs have invalid or absent extraction; original engine returns no rows.
   # Retain engine-level parity for these by using an empty extraction envelope, with explicit status.
   ext=args['extraction']; invalid=not isinstance(ext,dict) or not all(isinstance(ext.get(k),list) for k in ('claims','links','focus'))
   if invalid:args['extraction']={'claims':[],'links':[],'focus':[]}
   b=baseline.verify(**args);t=treatment.verify(**args)
   s0,s1=signature(b.decisions),signature(t.decisions);want=signature(desired)
   ok=s0==signature(old) if old is not None else None
   checks.append(dict(case_id=cid,stage=st,cohort=cohort,baseline_match=ok,treatment_match=s1==want,invalid_cached_extraction=invalid))
   if ok is False or s1!=want:print('MISMATCH',cid,st,cohort,flush=True)
  for r in records(z,'fresh_runs.jsonl'):
   st,cid=r['stage'],r['case_id'];x=dict(sources[cid.split('::')[1]],summary=r['summary']) if st=='natural' else (inputs[cid] if st=='controlled' else corrupt[cid]);raw=r['new'] if st=='natural' else r['pipeline']
   check(x,raw,st,'fresh',cid,raw['v3'],target[cid]['rows'])
  print('Fresh cases complete:',len(checks),flush=True)
  F=byid(d7,'fresh_source_tables.jsonl','sample_id');X=byid(d7,'fresh_controlled_inputs.jsonl');CR=byid(d7,'natural_corruption_plan.jsonl');NR=byid(d7,'fresh_natural_runs.jsonl')
  for cohort,st,rs in [('GPT','natural',records(gpt,'natural_runs.jsonl')),('GPT','controlled',records(gpt,'controlled_runs.jsonl')),('GPT','corruption',records(gpt,'corruption_runs.jsonl')),('DeepSeek','controlled',[r for r in records(d7,'fresh_raw_runs.jsonl') if r['v1_run']['stage']=='ready' and r['v2_run']['stage']=='ready'])]:
   for r in rs:
    cid=r['case_id'];x=dict(F[NR[cid]['sample_id']],summary=r['summary']) if st=='natural' else X[cid] if st=='controlled' else CR[cid]
    check(x,r['v2_run'],st,cohort,cid,archived[cid]['v3'] if cohort=='GPT' else None,archived_target[cid]['rows'])
   print(cohort,st,'complete',len(checks),flush=True)
 report=dict(protocol='package action/cell parity against archived Colab predictions; no independent test',input_hashes={n:sha(d/n) for n in names},runs=len(checks),baseline_checks=sum(r['baseline_match'] is not None for r in checks),baseline_matches=sum(r['baseline_match'] is True for r in checks),treatment_matches=sum(r['treatment_match'] for r in checks),seconds=round(time.perf_counter()-start,2),records=checks)
 a.output.write_text(json.dumps(report,indent=2)); print({k:v for k,v in report.items() if k not in ('records','input_hashes')});return int(any(r['baseline_match'] is False or not r['treatment_match'] for r in checks))
if __name__=='__main__':raise SystemExit(main())
