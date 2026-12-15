import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from c2fidelity.normalization import adapt, verify_normalized
from c2fidelity import Verifier

ROOT = Path(__file__).resolve().parents[1]

def request(table, entity='Orion', metric='Accuracy', condition='test', number='0.82', caption='† = statistically significant'):
    quote = f'{entity} in {condition or "the experiment"} reports {number} {metric}'
    return {'table': table, 'caption': caption, 'summary': quote+'.', 'extraction': {'claims': [dict(id='a',kind='direct',entity=entity,metric=metric,condition=condition,condition_quote=condition,quote=quote,number_text=number)],'links': [],'focus': []}, 'grounding': {}}

def fixture(**kwargs):
    return request([['System','Split','Accuracy','F1'],['Orion','train','0.95','0.94'],['Orion','test','0.82†','0.81'],['Lyra','test','0.90','0.89']], **kwargs)

def config():
    return {'condition_columns':['Split'],'metric_columns':['Accuracy','F1'],'numeric_markers':{'†':'† = statistically significant'}}

def run(x,c=None,profile='guarded-recovery'):
    return verify_normalized(x,c or config(),profile)

def decision(x,c=None):
    return run(x,c)['normalized_verification']['decisions'][0]

class NormalizationTests(unittest.TestCase):
    def test_preserve_with_marker_and_duplicate_entity(self):
        for p in ('v3','guarded-recovery'):
            r=run(fixture(),profile=p)['normalized_verification']; self.assertEqual(r['counts']['preserve'],1)
            s=r['verified_statements'][0];self.assertEqual((s['row'],s['col'],s['raw_source'],s['normalized_source']),(2,2,'0.82†','0.82'))
    def test_missing_condition_not_guessed_from_number(self):
        for n in ('0.82','0.95','0.999'):
            self.assertEqual(decision(fixture(condition='',number=n))['action'],'unassessed')
    def test_wrong_condition_not_ignored(self):
        self.assertEqual(decision(fixture(condition='validation'))['action'],'unassessed')
    def test_exact_duplicate_rows_withheld(self):
        x=fixture();x['table'].append(x['table'][2].copy());r=run(x);self.assertEqual(r['normalized_verification']['counts']['unassessed'],1);self.assertTrue(r['provenance_ledger']['rows'][1]['ambiguous'])
    def test_value_blind_grounding(self):
        _,a=adapt(fixture(number='0.82'),config());_,b=adapt(fixture(number='0.999'),config());self.assertEqual(a['claim_resolution'],b['claim_resolution'])
        x=fixture();x['table'][2][2]='0.333†';_,c=adapt(x,config());self.assertEqual(a['claim_resolution'],c['claim_resolution'])
    def test_immutable_original_and_coordinates(self):
        x=fixture();c=config();old=copy.deepcopy((x,c));r=run(x,c);self.assertEqual((x,c),old);self.assertEqual(r['original_request'],x);self.assertEqual(len(r['provenance_ledger']['cells']),16);self.assertEqual(r['adapted_input']['summary'],x['summary'])
    def test_undeclared_marker_not_removed(self):
        x=fixture();x['table'][2][2]='0.82‡';a,l=adapt(x,config());self.assertEqual(a['table'][2][2],'0.82‡');self.assertEqual(decision(x)['action'],'unassessed')
    def test_unknown_marker_evidence_rejected(self):
        c=config();c['numeric_markers']={'†':'† means best'};self.assertRaises(ValueError,adapt,fixture(),c)
    def test_unsupported_uncertainty_not_stripped(self):
        x=fixture();x['table'][2][2]='0.82 ± 0.01†';a,_=adapt(x,config());self.assertEqual(a['table'][2][2],'0.82 ± 0.01†')
    def test_signed_decimal_marker(self):
        x=fixture(number='−0.82');x['table'][2][2]='−0.82†';r=run(x)['normalized_verification'];self.assertEqual(r['counts']['preserve'],1);self.assertEqual(r['verified_statements'][0]['raw_source'],'−0.82†')
    def test_metadata_is_not_numeric_candidate(self):
        x=request([['Algorithm','Tokens','Accuracy'],['Orion','512','0.82'],['Orion','1024','0.85']],condition='512');c={'condition_columns':['Tokens'],'metric_columns':['Accuracy']};a,_=adapt(x,c);self.assertEqual(a['table'][1][1],'Metadata: 512');self.assertEqual(decision(x,c)['action'],'preserve')
    def test_condition_units_not_metric_units(self):
        x=request([['Algorithm','Runtime','Accuracy'],['Orion','2 (s)','0.82']],condition='2 (s)');c={'condition_columns':['Runtime'],'metric_columns':['Accuracy']};r=run(x,c)['normalized_verification'];self.assertEqual(r['counts']['preserve'],1);self.assertTrue(r['verified_statements'][0]['verified_statement'].endswith('0.82.'))
    def test_aliases_multiple_conditions(self):
        x=request([['Machine','Mode','Dataset','Macro P'],['Orion','fast','A','0.82'],['Orion','fast','B','0.91'],['Orion','slow','A','0.94']],metric='Macro precision',condition='fast on A');c={'condition_columns':['Mode','Dataset'],'metric_columns':['Macro P'],'metric_aliases':{'Macro precision':'Macro P'},'condition_aliases':{'fast on A':{'Mode':'fast','Dataset':'A'}}};self.assertEqual(decision(x,c)['action'],'preserve')
    def test_alias_must_match_source(self):
        c=config();c['condition_aliases']={'eval':{'Split':'invented'}};self.assertRaises(ValueError,adapt,fixture(),c)
    def test_non_direct_retained_unassessed(self):
        x=fixture();x['extraction']['claims'][0]['kind']='other';r=run(x);self.assertEqual(r['normalized_verification']['counts']['unassessed'],1);self.assertFalse(r['normalized_verification']['verified_statements'])
    def test_rejected_extraction_retained(self):
        x=fixture();x['extraction']['claims'][0]['quote']='imaginary words';r=run(x);self.assertEqual(len(r['normalized_verification']['decisions']),1);self.assertEqual(r['normalized_verification']['counts']['unassessed'],1)
    def test_repair_and_abstain_original_examples(self):
        c={'metric_columns':['Accuracy (%)','F1 (%)'],'metric_aliases':{'Accuracy':'Accuracy (%)','F1':'F1 (%)'}}
        for case,want in [('context_resolved','repair'),('ambiguous','abstain'),('clean','preserve')]:
            x=json.loads((ROOT/'examples'/f'{case}.json').read_text(encoding='utf-8'));r=run(x,c);self.assertEqual(r['normalized_verification']['decisions'][0]['action'],want)
    def test_corrupted_complex_table(self):
        x=fixture(number='0.999');self.assertEqual(decision(x)['action'],'repair')
    def test_cross_condition_repair_is_withheld(self):
        # Mock a core decision only to exercise the wrapper guard independently
        # of evidence scoring. The real core is tested separately above.
        x=fixture(number='0.95');fake={'decisions':[{'claim_id':'a','action':'repair','reason':'test','aligned_tuple':(2,2,'0.95',''),'cell':(1,2,'0.95','')}], 'verified_statements':[{'claim_id':'a','row':1,'col':2,'raw_source':'0.95','verified_statement':'test'}]}
        with patch('c2fidelity.normalization.Verifier') as v:
            v.return_value.verify.return_value.to_dict.return_value=fake
            r=run(x)['normalized_verification'];self.assertEqual(r['counts']['unassessed'],1);self.assertFalse(r['verified_statements']);self.assertIn('condition',r['decisions'][0]['reason'])
    def test_invalid_layout_rejected(self):
        x=fixture();x['table'][1].pop();self.assertRaises(ValueError,adapt,x,config())
    def test_duplicate_ids_rejected(self):
        x=fixture();x['extraction']['claims'].append(copy.deepcopy(x['extraction']['claims'][0]));self.assertRaises(ValueError,adapt,x,config())
    def test_existing_api_unchanged(self):
        x=json.loads((ROOT/'examples'/'clean.json').read_text());self.assertEqual(Verifier().verify(**x).decisions[0]['action'],'preserve')
    def test_all_original_claims_retained_and_unresolved_links_filtered(self):
        x=fixture();b=copy.deepcopy(x['extraction']['claims'][0]);b.update(id='b',condition='',quote='Orion reports 0.82 Accuracy');x['summary']+=' '+b['quote']+'.';x['extraction']['claims'].append(b);x['extraction']['links']=[dict(a='a',b='b',field='entity',quote=x['summary'])];r=run(x);self.assertEqual(len(r['normalized_verification']['decisions']),2);self.assertEqual(r['adapted_input']['extraction']['links'],[]);self.assertEqual(r['normalized_verification']['decisions'][1]['action'],'unassessed')

if __name__=='__main__':unittest.main()
