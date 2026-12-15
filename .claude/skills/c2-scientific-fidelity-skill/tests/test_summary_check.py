"""Output-layer checks, with real engine reports and negative mutations."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from test_skill import cmd, example, s
from c2fidelity.normalization import verify_normalized
from summary_check import check_summary


def report(name, profile='v3'):
    return s.verify(s.load_request(example(name)), profile)


class SummaryCheckTests(unittest.TestCase):
    def test_real_repair_to_preserve_both_profiles(self):
        for profile in ('v3', 'guarded-recovery'):
            with self.subTest(profile=profile):
                first = report('context_resolved', profile)
                final = report('clean', profile)
                self.assertEqual(first['decisions'][0]['action'], 'repair')
                self.assertEqual(final['decisions'][0]['action'], 'preserve')
                self.assertTrue(check_summary(first, final)['passed'])

    def test_real_normalized_report(self):
        x = s.load_request(example('normalization_demo'))
        cfg = s.read_json(example('normalization_demo_config'))
        first = copy.deepcopy(x)
        first['summary'] = 'Orion in test reports 0.999 Accuracy.'
        first['extraction']['claims'][0].update(number_text='0.999', quote=first['summary'][:-1])
        a = verify_normalized(first, cfg)['normalized_verification']
        b = verify_normalized(x, cfg)['normalized_verification']
        self.assertEqual(a['decisions'][0]['action'], 'repair')
        self.assertEqual(b['verified_statements'][0]['raw_source'], '0.82†')
        self.assertTrue(check_summary(a, b)['passed'])

    def test_changed_cell_or_relation_is_not_a_match(self):
        a = report('clean')
        for field, val in [('row', 2), ('col', 2), ('raw_source', '92.0'),
                           ('verified_statement', 'RoBERTa — Accuracy (%): 92 %.')]:
            with self.subTest(field=field):
                b = copy.deepcopy(a); b['verified_statements'][0][field] = val
                r = check_summary(a, b)
                self.assertFalse(r['passed']); self.assertEqual(len(r['extra']),1)

    def test_new_duplicate_or_missing_facts(self):
        a = report('clean')
        b = copy.deepcopy(a)
        for key in ('decisions', 'verified_statements'):
            b[key].append(dict(b[key][0], claim_id='duplicate'))
        self.assertFalse(check_summary(a, b)['passed'])
        b = copy.deepcopy(a); b['decisions'] = []; b['verified_statements'] = []
        self.assertFalse(check_summary(a, b)['passed'])

    def test_final_repair_abstain_unassessed_or_rejected_fails(self):
        a = report('clean')
        self.assertFalse(check_summary(a, report('context_resolved'))['passed'])
        self.assertFalse(check_summary(a, report('ambiguous'))['passed'])
        b = copy.deepcopy(a); b['decisions'].append({'claim_id':'b','action':'unassessed'})
        self.assertFalse(check_summary(a, b)['passed'])
        b = copy.deepcopy(a); b['rejected_proposals'].append({'claim_id':'b'})
        self.assertFalse(check_summary(a, b)['passed'])
        b = copy.deepcopy(a); b['withheld'].append({'claim_id':'b'})
        self.assertFalse(check_summary(a, b)['passed'])

    def test_empty_original_and_profile_mismatch(self):
        a = report('ambiguous'); self.assertFalse(check_summary(a,a)['passed'])
        self.assertFalse(check_summary(report('clean'),report('clean','guarded-recovery'))['passed'])

    def test_withheld_original_is_not_reintroduced(self):
        a = report('clean'); b = copy.deepcopy(a)
        a['decisions'].append({'claim_id':'b','action':'abstain'})
        a['withheld'].append({'claim_id':'b'})
        self.assertTrue(check_summary(a,b)['passed'])
        # A distinct final verified fact is still new, even if it is supported.
        b['decisions'].append({'claim_id':'b','action':'preserve'})
        b['verified_statements'].append(dict(b['verified_statements'][0],claim_id='b',row=2,raw_source='95',verified_statement='RoBERTa — Accuracy (%): 95 %.'))
        self.assertFalse(check_summary(a,b)['passed'])

    def test_cli_status_and_input_immutability(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'first.json'; q = Path(d)/'final.json'; o = Path(d)/'check.json'
            p.write_text(s.dump(report('context_resolved')),encoding='utf-8')
            q.write_text(s.dump(report('clean')),encoding='utf-8')
            before = p.read_bytes(), q.read_bytes()
            r = cmd('check-summary',p,q,'-o',o)
            self.assertEqual(r.returncode,0,r.stderr); self.assertTrue(s.read_json(o)['passed'])
            self.assertEqual((p.read_bytes(),q.read_bytes()),before)
            r = cmd('check-summary',p,p)
            self.assertEqual(r.returncode,1,r.stderr); self.assertFalse(json.loads(r.stdout)['passed'])
            self.assertEqual(cmd('check-summary',p,q,'-o',p).returncode,2)
            self.assertEqual(p.read_bytes(),before[0])
