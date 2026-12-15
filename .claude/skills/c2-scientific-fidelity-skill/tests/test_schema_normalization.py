"""Regression fixtures for source-coordinate mapping and explicit vertical spans."""
import copy
import unittest
from test_normalization import request, decision, run
from c2fidelity.normalization import adapt


def fixture(number='0.82', condition='test'):
    # A metric is physically first; entity must move to the engine's first column.
    x = request([['Accuracy','Split','System','F1'],
                 ['0.95','train','Orion','0.94'],
                 ['0.82†','test','Orion','0.81'],
                 ['0.90','','Lyra','0.89']], number=number, condition=condition)
    c = {'entity_column':'System','condition_columns':['Split'],
         'metric_columns':['Accuracy','F1'],
         'numeric_markers':{'†':'† = statistically significant'},
         'merged_cells':[{'column':'Split','start_row':2,'end_row':3}]}
    return x,c

class SchemaTests(unittest.TestCase):
    def test_physical_metric_first_both_profiles(self):
        x,c=fixture()
        for p in ('v3','guarded-recovery'):
            r=run(x,c,profile=p)
            s=r['normalized_verification']['verified_statements'][0]
            self.assertEqual((s['row'],s['col'],s['engine_row'],s['engine_col'],s['raw_source']),(2,0,2,1,'0.82†'))
            self.assertEqual(r['provenance_ledger']['engine_to_source_columns'],[2,0,1,3])
    def test_merge_anchor_and_original_immutability(self):
        x,c=fixture(); x['extraction']['claims'][0].update(entity='Lyra',number_text='0.90',quote='Lyra in test reports 0.90 Accuracy');x['summary']=x['extraction']['claims'][0]['quote']+'.'
        old=copy.deepcopy((x,c));r=run(x,c)
        self.assertEqual((x,c),old)
        self.assertEqual(r['normalized_verification']['counts']['preserve'],1)
        l=r['provenance_ledger'];self.assertEqual(l['rows'][2]['condition_sources']['Split'],{'row':2,'col':1})
        cell=next(z for z in l['cells'] if (z['row'],z['col'])==(3,1))
        self.assertEqual(cell['original'],'');self.assertEqual(cell['merged_from'],{'row':2,'col':1})
        self.assertEqual(cell['normalized'],'Metadata: test')
    def test_no_implicit_fill(self):
        x,c=fixture(); del c['merged_cells'];x['extraction']['claims'][0].update(entity='Lyra',number_text='0.90',quote='Lyra in test reports 0.90 Accuracy');x['summary']=x['extraction']['claims'][0]['quote']+'.'
        r=run(x,c);self.assertEqual(r['normalized_verification']['counts']['unassessed'],1);self.assertTrue(r['provenance_ledger']['rows'][2]['ambiguous'])
    def test_value_blind_resolver_with_spans(self):
        x,c=fixture();_,a=adapt(x,c);x['extraction']['claims'][0]['number_text']='0.999';x['table'][2][0]='0.123';_,b=adapt(x,c);self.assertEqual(a['claim_resolution'],b['claim_resolution'])
    def test_invalid_spans(self):
        for spans in ([{'column':'Accuracy','start_row':2,'end_row':3}],
                      [{'column':'System','start_row':2,'end_row':3}],
                      [{'column':'Split','start_row':1,'end_row':2}],
                      [{'column':'Split','start_row':2,'end_row':4}],
                      [{'column':'Split','start_row':0,'end_row':1}],
                      [{'column':'Split','start_row':2,'end_row':2}],
                      [{'column':'Split','start_row':True,'end_row':3}],
                      [{'column':'Split','start_row':2,'end_row':3}]*2):
            with self.subTest(spans=spans):
                x,c=fixture();c['merged_cells']=spans;self.assertRaises(ValueError,adapt,x,c)
    def test_empty_anchor_rejected(self):
        x,c=fixture();x['table'][2][1]='';self.assertRaises(ValueError,adapt,x,c)
    def test_invalid_entity_column(self):
        x,c=fixture()
        for h in ('invented','Accuracy','Split'):
            with self.subTest(h=h):
                bad=dict(c,entity_column=h);self.assertRaises(ValueError,adapt,x,bad)
    def test_repair_and_abstain_with_shifted_columns(self):
        for n,a in [('0.999','repair'),('0.95','abstain')]:
            with self.subTest(n=n):
                x,c=fixture(number=n);r=run(x,c)['normalized_verification'];self.assertEqual(r['decisions'][0]['action'],a)
                if a=='repair':
                    self.assertEqual((r['verified_statements'][0]['row'],r['verified_statements'][0]['col']),(2,0))
    def test_wrong_condition_and_non_direct(self):
        x,c=fixture(condition='validation');self.assertEqual(decision(x,c)['action'],'unassessed')
        x,c=fixture();x['extraction']['claims'][0]['kind']='other';self.assertEqual(decision(x,c)['action'],'unassessed')
    def test_alias_resolves_merged_condition(self):
        x,c=fixture(condition='evaluation');x['extraction']['claims'][0].update(entity='Lyra',number_text='0.90',quote='Lyra in evaluation reports 0.90 Accuracy');x['summary']=x['extraction']['claims'][0]['quote']+'.';c['condition_aliases']={'evaluation':{'Split':'test'}}
        self.assertEqual(decision(x,c)['action'],'preserve')
