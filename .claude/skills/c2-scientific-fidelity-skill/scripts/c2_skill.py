"""Offline interface for the C2 Claude skill. No provider calls, no installation."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import unittest
from summary_check import check_summary

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / 'scripts' / 'vendor'
sys.path.insert(0, str(VENDOR))
from c2fidelity import Verifier, __version__
from c2fidelity.normalization import verify_normalized
from c2fidelity import _frontend as v3
from c2fidelity.prompts import EXTRACT_NEW, GROUND, ready_env

ALLOWED = {'table', 'summary', 'caption', 'context', 'extraction', 'grounding'}


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def output(path, value):
    if path is None:
        print(value)
    else:
        p = Path(path)
        p.write_text(value + '\n', encoding='utf-8')


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)


def load_request(path):
    x = read_json(path)
    if not isinstance(x, dict) or set(x) - ALLOWED:
        raise ValueError('Unknown input fields; do not provide gold or evaluation data')
    t = x.get('table')
    if not isinstance(t, list) or len(t) < 2 or not all(isinstance(row, list) for row in t) or len(t[0]) < 2:
        raise ValueError('One rectangular scientific table with headers and data rows is required')
    if not all(len(row) == len(t[0]) and all(isinstance(cell, str) for cell in row) for row in t):
        raise ValueError('All rows must have equal length and all cells must be strings; do not silently reshape ambiguous tables')
    for key in ('summary','caption','context'):
        if not isinstance(x.get(key,''), str):
            raise ValueError(f'{key} must be text')
    if not x.get('summary','').strip():
        raise ValueError('A nonempty original summary is required')
    e = x.get('extraction')
    if not ready_env(e):
        raise ValueError('Provide extracted claims, links and focus arrays; this runner never calls an LLM')
    if not all(isinstance(c,dict) and isinstance(c.get('id'),str) and c['id'].strip() for c in e['claims']):
        raise ValueError('Every claim needs a unique nonempty string ID')
    ids = [c['id'] for c in e['claims']]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate claim IDs; use a distinct ID for each atomic mention')
    if not isinstance(x.get('grounding',{}),dict):
        raise ValueError('grounding must be an object')
    x.setdefault('grounding',{})
    return x


def grounding_request(x):
    # Same label-only payload as the v0.1.0 provider path. No numeric data cells,
    # raw summary, or numeric tokens. Labels can legitimately contain digits.
    source = {k: x.get(k, '') for k in ('table','summary','caption','context')}
    claims, _, focus, _ = v3.NAT['validate_extraction'](source['summary'],v3.clean_focus2(source['summary'],x['extraction']))
    local, _ = v3.local_maps2(source,claims)
    unresolved = {c['id'] for c in claims if c['kind']=='direct' and c['id'] not in local}
    if not unresolved:
        return {'needed':False,'unresolved_claim_ids':[],'instruction':'Use grounding: {}. No semantic fallback required.'}
    payload = v3.payload2(source,claims,focus,unresolved)
    if 'table' in payload or any(set(c) & {'number_text','quote','value','cell'} for c in payload['claims']):
        raise RuntimeError('Grounding payload contains prohibited fields')
    return {'needed':True,'unresolved_claim_ids':sorted(unresolved),'instruction':GROUND+' Use label candidates only as hints. Inspect all labels. Never guess or change a claimed label.','payload':payload}


def verify(x, profile):
    return Verifier(profile=profile).verify(**x).to_dict()


def check_integrity():
    manifest = read_json(ROOT/'references'/'engine-manifest.json')
    files = manifest['files']
    actual = {p.relative_to(VENDOR).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in VENDOR.rglob('*.py')}
    if actual != files:
        raise RuntimeError('Bundled engine or adapter source differs from the integrity manifest')
    return len(files)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--version', action='version', version=f'Numeritas skill 0.3.0-dev / engine {__version__}')
    sub = p.add_subparsers(dest='command',required=True)
    e = sub.add_parser('extraction-prompt',help='Print the frozen extraction instructions; optionally append summary text')
    e.add_argument('--summary',type=Path); e.add_argument('-o','--output',type=Path)
    g = sub.add_parser('grounding-request',help='Produce the value-blind label-only grounding request')
    g.add_argument('input',type=Path); g.add_argument('-o','--output',type=Path)
    v = sub.add_parser('verify',help='Execute the actual C2 package on a prepared request')
    v.add_argument('input',type=Path); v.add_argument('-o','--output',type=Path); v.add_argument('--profile',choices=['v3','guarded-recovery'],default='v3')
    n = sub.add_parser('verify-normalized', help='Run opt-in schema-configured normalization and the frozen engine')
    n.add_argument('input', type=Path); n.add_argument('--config', required=True, type=Path)
    n.add_argument('--out', required=True, type=Path); n.add_argument('--profile', choices=['v3','guarded-recovery'], default='guarded-recovery')
    c = sub.add_parser('check-summary',help='Compare original and reconstructed authoritative reports for the same source table')
    c.add_argument('original_report',type=Path); c.add_argument('final_report',type=Path); c.add_argument('-o','--output',type=Path)
    sub.add_parser('self-test',help='Run core and skill integration tests, without API calls')
    a=p.parse_args(argv)
    try:
        check_integrity()
        if a.command=='self-test':
            suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
            result=unittest.TextTestRunner(verbosity=2).run(suite)
            return 0 if result.wasSuccessful() else 1
        if a.command=='check-summary':
            if a.output and a.output.resolve() in (a.original_report.resolve(), a.final_report.resolve()):
                raise ValueError('Output cannot overwrite a report')
            result = check_summary(read_json(a.original_report), read_json(a.final_report))
            output(a.output,dump(result))
            return 0 if result['passed'] else 1
        inp=getattr(a,'input',None) or getattr(a,'summary',None)
        if getattr(a,'output',None) and inp and a.output.resolve()==inp.resolve():
            raise ValueError('Output cannot overwrite the input')
        if a.command=='extraction-prompt':
            output(a.output, EXTRACT_NEW+(a.summary.read_text(encoding='utf-8-sig') if a.summary else ''))
        elif a.command=='grounding-request':
            output(a.output,dump(grounding_request(load_request(a.input))))
        elif a.command=='verify-normalized':
            if a.out.exists():
                raise ValueError('Output directory already exists; choose a new path')
            request = load_request(a.input)
            # Preserve the exact supplied request in the audit output. load_request
            # may insert an empty grounding field as a convenience for the engine.
            original = read_json(a.input)
            result = verify_normalized(request, read_json(a.config), a.profile)
            result['original_request'] = original
            payloads = {name: dump(data) for name,data in result.items()}
            a.out.mkdir(parents=True, exist_ok=False)
            for name,data in payloads.items():
                output(a.out / (name + '.json'), data)
            print(dump(result['normalized_verification']['counts']))
        else:
            output(a.output,dump(verify(load_request(a.input),a.profile)))
        return 0
    except Exception as exc:
        print(f'C2 skill error: {type(exc).__name__}: {exc}',file=sys.stderr)
        return 2

if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    raise SystemExit(main())
