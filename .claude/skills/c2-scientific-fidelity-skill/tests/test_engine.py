import unittest,json,copy
from pathlib import Path
from c2fidelity import Verifier
from c2fidelity import _frontend as f, recovery as r
from c2fidelity.decision import choose_cell,CFG
ROOT=Path(__file__).resolve().parents[1]
def example(name):return json.loads((ROOT/'examples'/f'{name}.json').read_text())
class EngineTests(unittest.TestCase):
 def test_thresholds(self):self.assertEqual(CFG,{'w_context':.5,'min_score':.25,'margin':.5});self.assertIs(r.V['choose_cell'],choose_cell)
 def test_preserve(self):
  for p in ('v3','guarded-recovery'):
   o=Verifier(p).verify(**example('clean'));self.assertEqual(o.decisions[0]['cell'],(1,1,'92','%'));self.assertEqual(o.decisions[0]['action'],'preserve');self.assertEqual(o.verified_statements[0]['raw_source'],'92')
 def test_ambiguity(self):
  for p in ('v3','guarded-recovery'):
   o=Verifier(p).verify(**example('ambiguous'));self.assertEqual(o.decisions[0]['action'],'abstain');self.assertEqual(len(o.decisions[0]['candidates']),2);self.assertFalse(o.verified_statements)
 def test_context(self):
  for p in ('v3','guarded-recovery'):
   o=Verifier(p).verify(**example('context_resolved'));self.assertEqual(o.decisions[0]['cell'],(1,1,'92','%'));self.assertEqual(o.decisions[0]['action'],'repair')
 def test_counterfactual_anchor(self):
  fs=f.schema2(example('clean'))[0];q=(1,1,'95','%');self.assertEqual(choose_cell(q,fs,anchors=[(0,2,'94','%')])['cell'],(2,1,'95','%'))
 def test_conflicting_evidence(self):
  fs=f.schema2(example('clean'))[0];self.assertEqual(choose_cell((1,1,'95','%'),fs,cues=[(0,1,'focus')],anchors=[(0,2,'94','%')])['action'],'abstain')
 def test_input_unchanged(self):
  x=example('clean');old=copy.deepcopy(x);Verifier('guarded-recovery').verify(**x);self.assertEqual(x,old)
 def test_no_provider_default(self):
  x=example('clean');del x['extraction'];self.assertRaises(ValueError,Verifier().verify,**x)
 def test_gold_rejected(self):self.assertRaises(TypeError,Verifier().verify,**example('clean'),gold='answer')
 def test_mock_provider_extraction_isolation(self):
  x=example('clean');e=x.pop('extraction');x.pop('grounding');calls=[]
  def provider(prompt,*,stage):
   calls.append(stage);self.assertNotIn('RoBERTa',prompt);return e
  self.assertEqual(Verifier(provider=provider).verify(**x).decisions[0]['action'],'preserve');self.assertEqual(calls,['extraction'])
 def test_rejected_claim_recorded(self):
  x=example('clean');x['extraction']['claims'][0]['quote']='invented 92%';o=Verifier().verify(**x);self.assertFalse(o.decisions);self.assertEqual(o.rejected_proposals[0]['action'],'unassessed')
 def test_unit_recovery(self):self.assertEqual(r.h4(r'Rate (\%)\tnote{a}'),'%');self.assertEqual(r.n4('9.32×10⁻²'),('0.0932',''));self.assertIsNone(r.n4('9.32–10.2'))
 def test_no_implicit_percent(self):
  x={'table':[['Method','Accuracy'],['A','82.1'],['B','83.1']],'caption':'Evaluation results','summary':'A has 82.1% accuracy.'};self.assertIsNone(r.V['align2']({'id':'a','entity':'A','metric':'Accuracy','kind':'direct','number_text':'82.1%'},{'row':1,'col':1},*r.schema(x))[0])
 def test_partial_token(self):self.assertFalse(r.num_spans('Accuracy was 92.5.','92'))
 def test_physical_coordinates(self):
  x={'table':[['','Game','Score'],['(i)','A vs B','3'],['(ii)','C vs D','4']],'caption':'Match results'};self.assertIn((1,2,'3',''),r.schema(x)[0]);self.assertEqual(dict(r.axis(x)[0])[1],'A vs B')
 def test_conditions_not_merged(self):self.assertFalse(r.label_forms('with learned weights') & r.label_forms('with equal weights'))
 def test_contrast_not_coreference(self):
  q='A reached 5, outperforming B (3).';e={'claims':[dict(id='a',quote='A reached 5',number_text='5',entity='A',metric='score',kind='direct',condition='',condition_quote=''),dict(id='b',quote='B (3)',number_text='3',entity='B',metric='score',kind='direct',condition='',condition_quote='')],'links':[dict(a='a',b='b',field='entity',quote=q)],'focus':[]};self.assertEqual(r.recover_env(q,e)['links'],[])
 def test_exact_target(self):
  q='A reports 42 edges with a degeneracy of 3.';rows=[dict(claim_id='a',quote='42 edges',kind='direct',action='repair'),dict(claim_id='b',quote='s with a degeneracy of 3',kind='direct',action='preserve')];self.assertEqual(r.select_stable({'summary':q,'target_quote':'42 edges'},rows)['claim_id'],'a')
if __name__=='__main__':unittest.main()
