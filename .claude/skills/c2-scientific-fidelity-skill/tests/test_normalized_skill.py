import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from test_skill import cmd, example, s
from c2fidelity.normalization import verify_normalized

CONFIG = example('normalization_demo_config')
DEMO = example('normalization_demo')

class NormalizedSkillTests(unittest.TestCase):
    def test_version(self):
        p=cmd('--version'); self.assertEqual(p.returncode,0,p.stderr)
        self.assertIn('0.3.0-dev',p.stdout); self.assertIn('engine 0.1.0',p.stdout)
    def test_full_report_parity_and_raw_provenance(self):
        for profile in ('v3','guarded-recovery'):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as d:
                out=Path(d)/'result'; before=DEMO.read_bytes(),CONFIG.read_bytes()
                p=cmd('verify-normalized',DEMO,'--config',CONFIG,'--out',out,'--profile',profile)
                self.assertEqual(p.returncode,0,p.stderr)
                expected=verify_normalized(s.read_json(DEMO),s.read_json(CONFIG),profile)
                self.assertEqual(set(f.stem for f in out.glob('*.json')),set(expected))
                for name,value in expected.items(): self.assertEqual(s.read_json(out/(name+'.json')),json.loads(s.dump(value)))
                report=s.read_json(out/'normalized_verification.json'); self.assertEqual(report['counts'],{'preserve':1,'repair':0,'abstain':0,'unassessed':0})
                self.assertEqual(report['verified_statements'][0]['raw_source'],'0.82†')
                self.assertEqual((DEMO.read_bytes(),CONFIG.read_bytes()),before)
    def test_corruption_and_missing_condition(self):
        for number,condition,action in [('0.999','test','repair'),('0.95','test','abstain'),('0.82','','unassessed')]:
            with self.subTest(action=action), tempfile.TemporaryDirectory() as d:
                x=s.read_json(DEMO); c=x['extraction']['claims'][0]; quote=f'Orion in {condition or "the experiment"} reports {number} Accuracy'; c.update(number_text=number,condition=condition,condition_quote=condition,quote=quote); x['summary']=quote+'.'
                inp=Path(d)/'request.json'; inp.write_text(s.dump(x),encoding='utf-8'); out=Path(d)/'out'
                p=cmd('verify-normalized',inp,'--config',CONFIG,'--out',out); self.assertEqual(p.returncode,0,p.stderr)
                self.assertEqual(s.read_json(out/'normalized_verification.json')['decisions'][0]['action'],action)
    def test_existing_directory_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); sentinel=out/'sentinel.txt'; sentinel.write_text('unchanged')
            p=cmd('verify-normalized',DEMO,'--config',CONFIG,'--out',out); self.assertEqual(p.returncode,2); self.assertEqual(sentinel.read_text(),'unchanged'); self.assertEqual(list(out.iterdir()),[sentinel])
    def test_invalid_config_no_output(self):
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/'config.json'; c.write_text(json.dumps({'metric_columns':['invented']})); out=Path(d)/'out'
            p=cmd('verify-normalized',DEMO,'--config',c,'--out',out); self.assertEqual(p.returncode,2,p.stdout); self.assertFalse(out.exists())
    def test_missing_grounding_original_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            x=s.read_json(DEMO); del x['grounding']; inp=Path(d)/'request.json'; inp.write_text(s.dump(x),encoding='utf-8'); out=Path(d)/'out'
            p=cmd('verify-normalized',inp,'--config',CONFIG,'--out',out); self.assertEqual(p.returncode,0,p.stderr); self.assertEqual(s.read_json(out/'original_request.json'),x)
