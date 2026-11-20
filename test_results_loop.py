import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from ai_engine import evidence_index
from planner import ROOT, Store, generate, validate
from results_loop import demo_results, learnings, next_questions, prediction_check, save_results, template_rows, validate_results


class ResultsLoopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'test.sqlite')
        data = validate(pd.read_excel(ROOT / 'synthetic-travel-inputs.xlsx', sheet_name=None))
        self.store.import_data(data)
        for e in generate(data):
            self.store.save(e)
        self.entries = self.store.entries()

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def test_results_pin_to_current_version(self):
        e = self.entries[0]
        rows = validate_results([dict(entry_id=e['id'], metric='Click rate', value='4.2%', baseline='3')], self.entries)
        self.assertEqual(rows[0]['entry_version'], e['version'])
        self.assertEqual(rows[0]['metric'], 'click_rate')
        self.assertEqual(rows[0]['value'], 4.2)

    def test_invalid_rows_are_reported_together(self):
        with self.assertRaises(ValueError) as ctx:
            validate_results([dict(entry_id='nope', metric='click_rate', value='1'),
                              dict(entry_id=self.entries[0]['id'], metric='likes', value='1'),
                              dict(entry_id=self.entries[0]['id'], metric='open_rate', value='140')], self.entries)
        message = str(ctx.exception)
        self.assertIn('unknown entry_id', message)
        self.assertIn('metric must be', message)
        self.assertIn('between 0 and 100', message)

    def test_blank_template_rows_are_skipped(self):
        self.assertEqual(validate_results(template_rows(self.entries)[:0] + [dict(entry_id='', value='')], self.entries), [])

    def test_learnings_compare_with_baseline_and_flag_small_samples(self):
        e = self.entries[0]
        learned = learnings(validate_results([dict(entry_id=e['id'], metric='engagement_rate', value=6, baseline=3)], self.entries))
        channel = next(l for l in learned if l['kind'] == 'channel')
        self.assertEqual(channel['lift'], 100.0)
        self.assertIn('Small sample', channel['text'])

    def test_demo_loop_feeds_learnings_back_into_ai_evidence(self):
        save_results(self.store, validate_results(demo_results(self.entries), self.entries, fictional=True))
        learned = self.store.get('learnings')
        self.assertTrue(learned)
        self.assertTrue(all(l['fictional'] for l in learned))
        evidence = evidence_index(self.store, self.entries[0])
        self.assertTrue(any(k.startswith('LRN-') for k in evidence))
        self.assertTrue(next_questions(learned))

    def test_reimport_replaces_rather_than_duplicates(self):
        rows = demo_results(self.entries)
        save_results(self.store, validate_results(rows, self.entries))
        save_results(self.store, validate_results(rows, self.entries))
        self.assertEqual(len(self.store.get('results')), len(rows))

    def test_prediction_check_and_ai_questions(self):
        self.assertEqual(prediction_check(dict(prediction='x', value=5, baseline=3)), 'Beat baseline')
        self.assertEqual(prediction_check(dict(prediction='', value=5, baseline=3)), '')
        learned = [dict(id='LRN-1', text='t', lift=10, name='Email', metric='click_rate')]
        self.assertEqual(next_questions(learned, lambda s, p: json.dumps({'questions': ['Q1 [LRN-1]']})), ['Q1 [LRN-1]'])


if __name__ == '__main__':
    unittest.main()
