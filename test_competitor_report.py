import unittest
from planner import Store
from competitor_report import competitor_list,add_competitor,set_competitor_active,activity_channel

class CompetitorChecks(unittest.TestCase):
    def test_removed_suggestions_stay_removed_and_restore_without_duplicates(self):
        s=Store(':memory:')
        try:
            items=competitor_list(s,demo=True)
            self.assertEqual(len(items),2)
            set_competitor_active(s,items[0]['id'],False)
            self.assertFalse(competitor_list(s,demo=True)[0]['active'])
            add_competitor(s,'  g ADVENTURES  ')
            self.assertEqual(len(competitor_list(s,demo=True)),2)
            self.assertTrue(competitor_list(s,demo=True)[0]['active'])
            add_competitor(s,'Example Tours','https://example.com')
            self.assertEqual(len(competitor_list(s,demo=True)),3)
            with self.assertRaises(ValueError):add_competitor(s,'Bad','javascript:alert(1)')
        finally:s.db.close()
    def test_category_filters_cover_legacy_and_new_observations(self):
        self.assertEqual(activity_channel(dict(channel='Email signup')),'Email')
        self.assertEqual(activity_channel(dict(channel='Instagram')),'Social media')
        self.assertEqual(activity_channel(dict(channel='Paid search')),'Paid media')
        self.assertEqual(activity_channel(dict(channel='Some network',activity_category='Social media')),'Social media')
    def test_suggestions_respect_company_industry(self):
        s=Store(':memory:')
        try:
            s.put('profile',dict(industry='Accounting'))
            self.assertEqual(competitor_list(s),[])
        finally:s.db.close()

if __name__=='__main__':unittest.main()
