import copy
import tempfile
import unittest
from pathlib import Path
import pandas as pd
from planner import ROOT, Store, validate, generate, constraints, opportunities

class PlannerChecks(unittest.TestCase):
    def setUp(self):
        self.data=validate(pd.read_excel(ROOT/'synthetic-travel-inputs.xlsx',sheet_name=None))
    def test_schedule_constraints(self):
        entries=generate(self.data)
        self.assertTrue(entries)
        self.assertTrue(all(not constraints(e,self.data) for e in entries))
        self.assertTrue(all(e['date']>='2026-11-09' for e in entries if 'P05' in e['product_ids']))
        sale=[e for e in entries if e['campaign_id']=='C01']
        self.assertTrue(sale)
        self.assertTrue(all('2026-11-23'<=e['date']<='2026-11-30' and set(e['product_ids'])<={'P01','P03','P06'} and e['terms'] for e in sale))
        self.assertTrue(any(e['campaign_id']=='C02' and e['offer']=='New itinerary; no discount' for e in entries))
        self.assertFalse(any('P02' in e['product_ids'] for e in entries))
        self.assertEqual([e['id'] for e in entries],[e['id'] for e in generate(self.data)])
        bad=copy.deepcopy(sale[0]); bad['date']='2026-11-22'
        self.assertTrue(constraints(bad,self.data))

    def test_email_objectives_and_grounded_context(self):
        from proposal_context import demo_context, EMAIL_OBJECTIVES
        emails=[e for e in generate(self.data) if e['channel']=='Email']
        self.assertTrue(all(e['objective'] in EMAIL_OBJECTIVES and e['send_time']=='10:00' for e in emails))
        morocco=next(e for e in emails if e['product_ids']==['P01'])
        context=demo_context(morocco,self.data)
        self.assertEqual(morocco['objective'],'Reengagement')
        self.assertIn('18 seats',context['why'])
        self.assertIn('fell 40.8%',context['why'])
        self.assertNotIn('fictional signal',context['why'])
        bad=dict(morocco,objective='Acquisition')
        self.assertTrue(constraints(bad,self.data))

    def test_priority_ranking_changes_flexible_slots_but_protects_campaigns(self):
        default=generate(self.data)
        reordered=generate(self.data,priority_order=['signals','opportunities','launch','sale'])
        self.assertNotEqual([e['topic'] for e in default],[e['topic'] for e in reordered])
        protected=lambda entries:{(e['id'],e['campaign_id']) for e in entries if e['reserved_campaign_slot']}
        self.assertEqual(protected(default),protected(reordered))
        self.assertTrue(all(not constraints(e,self.data) for e in reordered))
        with self.assertRaises(ValueError):generate(self.data,priority_order=['signals','signals','launch','sale'])
        bad=copy.deepcopy(next(e for e in default if e['campaign_id']=='C01')); bad['product_ids']=['P05']
        self.assertTrue(constraints(bad,self.data))
    def test_inventory_and_volume(self):
        stats={p['product_id']:change for p,change,_,_ in opportunities(self.data)}
        self.assertLess(stats['P01'],0); self.assertGreater(stats['P03'],0)
        self.data['Products'][0]['available_seats']=0
        self.assertFalse(any('P01' in e['product_ids'] for e in generate(self.data)))
    def test_import_validation(self):
        raw=pd.read_excel(ROOT/'synthetic-travel-inputs.xlsx',sheet_name=None)
        raw['Sales'].loc[0,'product_id']='UNKNOWN'
        with self.assertRaises(ValueError): validate(raw)
        raw=pd.read_excel(ROOT/'synthetic-travel-inputs.xlsx',sheet_name=None)
        raw['Products'].loc[0,'available_seats']=-1
        with self.assertRaises(ValueError): validate(raw)
    def test_persistence_approval_and_history(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            path=Path(tmp)/'test.sqlite'
            store=Store(path); store.import_data(self.data)
            entry=generate(self.data)[0]
            store.save(entry); store.save(entry,approve_by='Tester')
            saved=store.entries()[0]; self.assertEqual(saved['status'],'Approved')
            saved['topic']='Edited topic'; store.save(saved)
            self.assertEqual(store.entries()[0]['status'],'Draft')
            store.save(store.entries()[0],approve_by='Tester'); store.db.close()
            store=Store(path)
            self.assertEqual(store.entries()[0]['topic'],'Edited topic')
            self.assertEqual(store.entries()[0]['status'],'Approved')
            changed=copy.deepcopy(self.data); changed['Campaigns'][0]['offer']='Revised offer'
            store.import_data(changed)
            self.assertTrue(store.entries()[0]['stale'])
            self.assertEqual(store.entries()[0]['status'],'Draft')
            self.assertGreaterEqual(store.db.execute('SELECT count(*) FROM versions').fetchone()[0],5)
            store.delete(entry['id']); self.assertEqual(store.entries(),[])
            store.db.close()

if __name__=='__main__': unittest.main()

