import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from ai_engine import AIUnavailable, complete, enrich_proposal, apply_enrichment, evidence_index, unsupported_numbers
from planner import ROOT, Store, generate, validate


class AIEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'test.sqlite')
        self.data = validate(pd.read_excel(ROOT / 'synthetic-travel-inputs.xlsx', sheet_name=None))
        self.store.import_data(self.data)
        self.entry = self.store.save(next(e for e in generate(self.data) if e['product_ids'] == ['P03']))

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def fake(self, **overrides):
        reply = dict(rationale='Food-led interest supports Vietnam [P03] [S01].', headline='Taste Vietnam on foot',
                     preview_text='Markets and small-group food walks', body='Markets and small group food walks across 11 days.',
                     cta='See the trip', prediction='Beats click baseline', metric='click_rate', citations=['P03', 'S01'], uncertainties='')
        reply.update(overrides)
        return lambda system, prompt: 'Here you go: ' + json.dumps(reply)

    def test_evidence_is_scoped_to_the_proposal(self):
        evidence = evidence_index(self.store, self.entry)
        self.assertIn('P03', evidence)
        self.assertIn('S01', evidence)
        self.assertNotIn('P02', evidence)

    def test_supported_draft_has_no_warnings(self):
        ai = enrich_proposal(self.store, self.entry, root=ROOT, complete_fn=self.fake())
        self.assertEqual(ai['citations'], ['P03', 'S01'])
        self.assertEqual(ai['warnings'], [])

    def test_unknown_citations_and_invented_numbers_are_flagged(self):
        ai = enrich_proposal(self.store, self.entry, root=ROOT,
                             complete_fn=self.fake(citations=['P03', 'X99'], body='Save 40% on 11 days of food walks.'))
        self.assertNotIn('X99', ai['citations'])
        self.assertTrue(any('X99' in w for w in ai['warnings']))
        self.assertTrue(any('40%' in w for w in ai['warnings']))

    def test_saving_ai_draft_clears_approval_and_versions(self):
        approved = self.store.save(self.entry, approve_by='Kat')
        saved = apply_enrichment(self.store, approved, enrich_proposal(self.store, approved, root=ROOT, complete_fn=self.fake()))
        self.assertEqual(saved['status'], 'Draft')
        self.assertEqual(saved['version'], approved['version'] + 1)

    def test_feedback_reaches_the_model(self):
        self.store.put('feedback_' + self.entry['id'], [dict(note='Focus on street food', version=1, time='x')])
        seen = {}
        def capture(system, prompt):
            seen['prompt'] = prompt
            return self.fake()(system, prompt)
        enrich_proposal(self.store, self.entry, root=ROOT, complete_fn=capture)
        self.assertIn('Focus on street food', seen['prompt'])

    def test_missing_copy_is_rejected(self):
        with self.assertRaises(ValueError):
            enrich_proposal(self.store, self.entry, root=ROOT, complete_fn=self.fake(body=''))

    def test_number_check_ignores_supported_values(self):
        self.assertEqual(unsupported_numbers('From USD 2,100 for 11 days', 'price_usd: 2100; days: 11'), [])

    def test_no_key_raises_unavailable(self):
        import os
        old = os.environ.pop('ANTHROPIC_API_KEY', None)
        try:
            with self.assertRaises(AIUnavailable):
                complete('s', 'p')
        finally:
            if old:
                os.environ['ANTHROPIC_API_KEY'] = old


if __name__ == '__main__':
    unittest.main()
