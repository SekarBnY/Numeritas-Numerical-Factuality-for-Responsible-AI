"""Offline replay and two targeted corruption smoke tests (not a benchmark)."""
import copy
import unittest
from collections import Counter
from adapter import HERE, adapt, read_json
from c2fidelity import Verifier

class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.original = read_json(HERE / 'structured_input.json')
        self.source = read_json(HERE / 'source_table.json')

    def run_case(self, request):
        adapted, ledger = adapt(request, self.source)
        result = Verifier(profile='guarded-recovery').verify(**adapted).to_dict()
        return adapted, ledger, result

    def corrupt(self, value):
        request = copy.deepcopy(self.original)
        old, new = 'an accuracy of 0.860', 'an accuracy of ' + value
        assert request['summary'].count(old) == 1
        request['summary'] = request['summary'].replace(old, new)
        claim = request['extraction']['claims'][0]
        assert claim['id'] == 'c01' and claim['quote'] == old
        claim['quote'], claim['number_text'] = new, value
        for link in request['extraction']['links']:
            link['quote'] = link['quote'].replace(old, new)
        return request

    def test_original_replay(self):
        before = copy.deepcopy(self.original)
        adapted, ledger, result = self.run_case(self.original)
        self.assertEqual(self.original, before)
        self.assertEqual(adapted['summary'], before['summary'])
        self.assertEqual(adapted['extraction'], before['extraction'])
        self.assertEqual(len(ledger['cells']), 70)
        self.assertEqual(Counter(d['action'] for d in result['decisions'] + result['rejected_proposals']), {'preserve':19,'unassessed':2})
        self.assertEqual(len(result['decisions']),21)

    def test_corruption_repair(self):
        original, _, _ = self.run_case(self.original)
        adapted, _, result = self.run_case(self.corrupt('0.999'))
        self.assertEqual(adapted['grounding'], original['grounding'])
        decision = next(d for d in result['decisions'] if d['claim_id']=='c01')
        self.assertEqual(decision['action'],'repair')
        self.assertEqual(tuple(decision['cell'][:3]),(9,2,'0.86'))

    def test_corruption_abstain(self):
        original, _, _ = self.run_case(self.original)
        adapted, _, result = self.run_case(self.corrupt('0.861'))
        self.assertEqual(adapted['grounding'], original['grounding'])
        decision = next(d for d in result['decisions'] if d['claim_id']=='c01')
        self.assertEqual(decision['action'],'abstain')
        self.assertIsNone(decision['cell'])

    def test_reject_different_source(self):
        other = copy.deepcopy(self.source)
        other['table'][1][2]='0.123'
        with self.assertRaises(ValueError):
            adapt(self.original, other)

if __name__ == '__main__':
    unittest.main(verbosity=2)
