import unittest
from planner import Store
from campaign_layer import align, alignment_issues, save_brief, campaign_audit, phase, ribbon_html, save_event
from datetime import date

class CampaignLayerChecks(unittest.TestCase):
    def setUp(self):
        self.store=Store(':memory:')
        self.brief=dict(id='B1',name='Black Friday',kind='Sale',scope='Global',markets=['US'],audience='Culture seekers',message='Approved sale messaging',start='2026-11-23',end='2026-11-30',launch='2026-11-25',followup='2026-11-29',embargo='2026-11-23',channels=['Email'],media=['Outdoor','Paid social'],required={'Email':2},product_ids=['P01'],restrictions='Eligible products only',creative='',conflicts=[],active=True)
        self.entry=dict(id='E1',date='2026-11-25',channel='Email',product_ids=['P01'],audience='Culture seekers',objective='Conversion',topic='Morocco sale',rationale='Approved promotion',source_ids=['P01'],stale=False)
    def tearDown(self): self.store.db.close()
    def test_date_market_product_and_embargo(self):
        self.assertEqual(align(self.entry,[self.brief])['alignment_ids'],['B1'])
        self.assertFalse(align(self.entry,[self.brief],market='UK')['alignment_ids'])
        self.assertFalse(align(dict(self.entry,date='2026-11-22'),[self.brief])['alignment_ids'])
        self.assertFalse(align(dict(self.entry,product_ids=['P02']),[self.brief])['alignment_ids'])
        self.assertEqual(phase(self.brief,'2026-11-24'),'Teaser')
        self.assertEqual(phase(self.brief,'2026-11-25'),'Launch')
        self.assertEqual(phase(self.brief,'2026-11-29'),'Follow-up')
        embargo=dict(self.brief,embargo='2026-11-26')
        self.assertFalse(align(self.entry,[embargo])['alignment_ids'])
        self.assertTrue(alignment_issues(dict(self.entry,alignment_ids=['B1']),[embargo]))
    def test_brief_change_invalidates_approval_and_saves_history(self):
        save_brief(self.store,self.brief)
        linked=align(self.entry,[self.brief])
        self.store.save(linked,approve_by='Reviewer')
        save_brief(self.store,dict(self.brief,message='Updated message'))
        saved=self.store.entries()[0]
        self.assertTrue(saved['stale']);self.assertEqual(saved['status'],'Draft')
        self.assertEqual(saved['topic'],'Morocco sale')
        self.assertEqual(len(self.store.get('campaign_history_B1')),2)
    def test_coverage_and_conflicts(self):
        save_brief(self.store,self.brief)
        self.store.save(align(self.entry,[self.brief]))
        self.assertTrue(any('1 more supporting' in message for message in campaign_audit(self.store)))
        other=dict(self.brief,id='B2',name='Different brand',conflicts=['B1'])
        self.assertTrue(alignment_issues(dict(self.entry,alignment_ids=['B1','B2']),[self.brief,other]))
    def test_invalid_phase_order_rejected(self):
        with self.assertRaises(ValueError): save_brief(self.store,dict(self.brief,launch='2026-11-22'))
        self.assertEqual(self.store.get('campaign_briefs',[]),[])

    def test_sale_ribbon_clips_at_week_boundaries(self):
        first=ribbon_html([self.brief],date(2026,11,23),date(2026,11,29))
        last=ribbon_html([self.brief],date(2026,11,30),date(2026,12,6))
        self.assertIn('grid-column:1/span 7',first)
        self.assertIn('grid-column:1/span 1',last)
        self.assertIn('Black Friday',first)
        self.assertEqual(ribbon_html([self.brief],date(2026,11,2),date(2026,11,8)),'')
        escaped=ribbon_html([dict(self.brief,name='<script>alert(1)</script>')],date(2026,11,23),date(2026,11,29))
        self.assertNotIn('<script>',escaped)

    def test_business_event_persists_and_flags_related_content(self):
        self.store.save(self.entry,approve_by='Reviewer')
        event=dict(id='EV1',name='Product launch',message='Launch announcement',start='2026-11-25',end='2026-11-25',markets=['US'],scope='Local',product_ids=['P01'],kind='Business event',active=True)
        save_event(self.store,event)
        self.assertEqual(self.store.get('business_events')[0]['name'],'Product launch')
        self.assertTrue(self.store.entries()[0]['stale'])
        self.assertEqual(self.store.entries()[0]['status'],'Draft')
        self.assertIn('grid-column:3/span 1',ribbon_html([event],date(2026,11,23),date(2026,11,29)))

if __name__=='__main__':unittest.main()
