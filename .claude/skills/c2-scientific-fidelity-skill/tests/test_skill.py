import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'scripts'/'c2_skill.py'
sys.path.insert(0,str(ROOT/'scripts'))
import c2_skill as s
from c2fidelity import Verifier

def example(name): return ROOT/'examples'/f'{name}.json'

def cmd(*args):
    return subprocess.run([sys.executable,str(SCRIPT),*map(str,args)],capture_output=True,text=True,encoding='utf-8',cwd=tempfile.gettempdir())

class SkillTests(unittest.TestCase):
    def test_integrity(self): self.assertEqual(s.check_integrity(),12)
    def test_all_examples_both_profiles_full_output_parity(self):
        for profile in ('v3','guarded-recovery'):
            for name,action in [('clean','preserve'),('ambiguous','abstain'),('context_resolved','repair')]:
                with self.subTest(profile=profile,name=name):
                    p=cmd('verify',example(name),'--profile',profile)
                    self.assertEqual(p.returncode,0,p.stderr)
                    out=json.loads(p.stdout)
                    expected=json.loads(s.dump(Verifier(profile).verify(**s.read_json(example(name))).to_dict()))
                    self.assertEqual(out,expected)
                    self.assertEqual(out['decisions'][0]['action'],action)
    def test_output_file(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'verification.json'
            p=cmd('verify',example('clean'),'-o',out)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertEqual(s.read_json(out)['verified_statements'][0]['raw_source'],'92')
    def test_no_gold_or_missing_extraction(self):
        with tempfile.TemporaryDirectory() as d:
            x=s.read_json(example('clean')); p=Path(d)/'input.json'
            for change in ('gold','missing','duplicate','ragged'):
                y=copy.deepcopy(x)
                if change=='gold':y['gold']='answer'
                elif change=='missing':del y['extraction']
                elif change=='duplicate':y['extraction']['claims']*=2
                else:y['table'][1].pop()
                p.write_text(json.dumps(y))
                r=cmd('verify',p); self.assertEqual(r.returncode,2,r.stdout); self.assertFalse(r.stdout)
    def test_prompt_contains_only_summary_input(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'summary.txt';p.write_text('A has 19.42% accuracy.')
            out=cmd('extraction-prompt','--summary',p)
            self.assertEqual(out.returncode,0,out.stderr);self.assertIn('A has 19.42% accuracy.',out.stdout)
            self.assertNotIn('RoBERTa',out.stdout)
    def test_grounding_payload(self):
        x=s.load_request(example('clean'));self.assertFalse(s.grounding_request(x)['needed'])
        x['summary']='The base transformer achieves 92% accuracy.'
        x['extraction']['claims'][0].update(quote='The base transformer achieves 92% accuracy',entity='base transformer')
        x['caption']='Data 93.123%.'
        g=s.grounding_request(x);self.assertTrue(g['needed']);p=g['payload']; self.assertNotIn('table',p);self.assertNotIn('summary',p)
        self.assertNotIn('93.123',json.dumps(p)); self.assertNotIn('92%',json.dumps(p))
        for c in p['claims']:self.assertFalse(set(c)&{'quote','number_text','value','cell'})
    def test_rejected_proposal_preserved(self):
        x=s.load_request(example('clean'));x['extraction']['claims'][0]['quote']='invented 92%'
        out=s.verify(x,'v3');self.assertFalse(out['verified_statements']);self.assertEqual(out['rejected_proposals'][0]['action'],'unassessed')
    def test_no_live_flag(self):self.assertNotEqual(cmd('verify',example('clean'),'--live').returncode,0)

