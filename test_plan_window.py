import unittest
from datetime import date

import pandas as pd

from plan_window import add_months, data_window, demo_offset, shift_demo_data, shift_text
from planner import ROOT, constraints, generate, validate


class PlanWindowTests(unittest.TestCase):
    def setUp(self):
        self.data = validate(pd.read_excel(ROOT / 'synthetic-travel-inputs.xlsx', sheet_name=None))

    def test_add_months_clamps_month_end(self):
        self.assertEqual(add_months(date(2026, 11, 30), 3), date(2027, 2, 28))
        self.assertEqual(add_months(date(2026, 11, 9), -2), date(2026, 9, 9))

    def test_shift_text_moves_written_dates(self):
        self.assertEqual(shift_text('November Adventure Sale', 1), 'December Adventure Sale')
        self.assertEqual(shift_text('Bookings open 9 November; first departure 20 February 2027', 2),
                         'Bookings open 9 January; first departure 20 April 2027')
        self.assertEqual(shift_text('November 2026', 14), 'January 2028')

    def test_offset_from_today(self):
        self.assertEqual(demo_offset(date(2026, 11, 20)), 0)
        self.assertEqual(demo_offset(date(2027, 3, 2)), 4)

    def test_unshifted_window_is_november(self):
        self.assertEqual(data_window(self.data), (date(2026, 11, 1), date(2026, 11, 30)))

    def test_shifted_demo_plans_new_month_with_same_story(self):
        moved = shift_demo_data(self.data, 3)
        start, end = data_window(moved)
        self.assertEqual((start, end), (date(2027, 2, 1), date(2027, 2, 28)))
        entries = generate(moved)
        self.assertTrue(entries)
        self.assertTrue(all(start.isoformat() <= e['date'] <= end.isoformat() for e in entries))
        self.assertTrue(all(not constraints(e, moved) for e in entries))
        sale = next(c for c in moved['Campaigns'] if c['campaign_id'] == 'C01')
        self.assertTrue(any(e.get('campaign_id') == 'C01' for e in entries))
        self.assertEqual(sale['name'], 'February Adventure Sale')
        self.assertEqual(self.data['Campaigns'][0]['name'], 'November Adventure Sale')  # original untouched

    def test_out_of_window_date_is_rejected(self):
        moved = shift_demo_data(self.data, 1)
        entry = dict(generate(moved)[0], date='2026-11-15')
        self.assertIn('Choose a date in December 2026.', constraints(entry, moved))


if __name__ == '__main__':
    unittest.main()
