"""Public inference API; only source information and extraction/grounding enter the engine."""
from copy import deepcopy
from dataclasses import dataclass, asdict
import json
from . import _frontend as v3, recovery
from .prompts import EXTRACT_NEW, GROUND, ready_env

PROFILES=('v3','guarded-recovery')
@dataclass
class VerificationResult:
    profile: str
    decisions: list
    trace: list
    verified_statements: list
    withheld: list
    verified_summary: str
    rejected_proposals: list
    note: str
    def to_dict(self): return asdict(self)

class Verifier:
    def __init__(self, profile='v3', provider=None):
        if profile not in PROFILES: raise ValueError(f'Unknown profile: {profile}')
        self.profile=profile; self.provider=provider
    def verify(self, *, table, summary, caption='', context='', extraction=None, grounding=None):
        if not isinstance(table,list) or len(table)<2 or not all(isinstance(r,list) for r in table) or len(table[0])<2:
            raise ValueError('Expected a table (header row + data rows; first column labels)')
        if not all(isinstance(v,str) for row in table for v in row):
            raise ValueError('All table cells must be strings; retain raw scientific formatting')
        if not all(isinstance(v,str) for v in (summary,caption,context)): raise ValueError('Text fields must be strings')
        x=dict(table=deepcopy(table),summary=summary,caption=caption,context=context)
        if extraction is None:
            if self.provider is None: raise ValueError('Provide cached extraction or explicitly configure a provider')
            extraction=self.provider(EXTRACT_NEW+summary,stage='extraction')
        if not ready_env(extraction): raise ValueError('Extraction must contain claims, links and focus arrays')
        if grounding is None:
            grounding={}
            if self.provider is not None:
                cs,_,focus,_=v3.NAT['validate_extraction'](summary,v3.clean_focus2(summary,extraction))
                # V3 payload includes label candidates but not numeric values or table cell content.
                local,_=v3.local_maps2(x,cs)
                unresolved={c['id'] for c in cs if c['kind']=='direct' and c['id'] not in local}
                if unresolved:
                    payload=v3.payload2(x,cs,focus,unresolved)
                    assert all(set(c).isdisjoint({'number_text','quote','value','cell'}) for c in payload['claims']) and 'table' not in payload
                    grounding=self.provider(GROUND+' Use label candidates only as hints. Inspect all labels. Never guess or change a claimed label. '+v3.dump(payload),stage='grounding')
                    if not isinstance(grounding,dict) or not isinstance(grounding.get('mappings'),list): raise ValueError('Invalid grounding response')
        if not isinstance(grounding,dict):raise ValueError('Grounding must be an object')
        raw=dict(extraction=deepcopy(extraction),grounding=deepcopy(grounding))
        if self.profile=='v3':
            rows,trace=v3.natural2(x,raw); ledger=v3.verified_output(x,rows)
        else:
            rows,trace,_=recovery.recover(x,raw);ledger=recovery.V['verified_output'](x,rows)
        ids={r['claim_id'] for r in rows}
        rejected=[{'claim_id':c.get('id'),'quote':c.get('quote'),'kind':c.get('kind'),'action':'unassessed','reason':'No accepted extraction record'} for c in extraction['claims'] if isinstance(c,dict) and c.get('id') not in ids]
        return VerificationResult(self.profile,rows,trace,ledger['verified_statements'],ledger['withheld'],ledger['verified_summary'],rejected,ledger['note'])
