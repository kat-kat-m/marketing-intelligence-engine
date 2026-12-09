import unittest
import json
from io import BytesIO
import zipfile
from planner import Store,generate,validate,ROOT,AD_CHANNELS
from campaign_assets import save_asset,export_assets,asset_is_current
from company_channels import save_channel
import pandas as pd

class AssetChecks(unittest.TestCase):
    def setUp(self):
        self.store=Store(':memory:')
        self.entry=dict(id='E1',date='2026-11-12',channel='Email',topic='Product story',audience='Opted-in prospects',objective='Branding',product_ids=['P1'],source_ids=['P1'],rationale='Verified product description',stale=False)
        self.draft=dict(title='Product story',body='Verified product copy',cta='Read more',url='https://my-company.test/product',preview='Product preview',creative_url='')
    def tearDown(self):self.store.db.close()
    def test_approval_gates_and_stale_export(self):
        unapproved=self.store.save(self.entry)
        with self.assertRaises(ValueError):save_asset(self.store,unapproved,self.draft)
        approved=self.store.save(unapproved,approve_by='Planner')
        asset=save_asset(self.store,approved,self.draft,reviewed=True,reviewer='Content reviewer')
        bundle,count=export_assets(self.store);self.assertEqual(count,1)
        with zipfile.ZipFile(BytesIO(bundle)) as archive:
            self.assertEqual(json.loads(archive.read('approved-assets.json'))[0]['approved_by'],'Content reviewer')
        changed=self.store.save(dict(approved,topic='Changed story'))
        self.assertFalse(asset_is_current(asset,changed,self.store))
        with self.assertRaises(ValueError):export_assets(self.store)
        reapproved=self.store.save(changed,approve_by='Planner')
        with self.assertRaises(ValueError):save_asset(self.store,reapproved,self.draft)
        save_asset(self.store,reapproved,self.draft,reviewed=True)
        with self.assertRaises(ValueError):export_assets(self.store)
    def test_content_edits_clear_approval_and_bad_links_rejected(self):
        approved=self.store.save(self.entry,approve_by='Planner')
        save_asset(self.store,approved,self.draft,reviewed=True,reviewer='Reviewer')
        edited=save_asset(self.store,approved,dict(self.draft,body='Updated copy'))
        self.assertEqual(edited['status'],'Draft');self.assertEqual(edited['approved_by'],'')
        with self.assertRaises(ValueError):save_asset(self.store,approved,dict(self.draft,url='javascript:alert(1)'))
    def test_visual_ad_needs_creative_for_approval(self):
        approved=self.store.save(dict(self.entry,channel='Display advertising',objective='Acquisition'),approve_by='Planner')
        with self.assertRaises(ValueError):save_asset(self.store,approved,self.draft,reviewed=True,reviewer='Reviewer')
    def test_company_account_does_not_imply_authorization(self):
        save_channel(self.store,'Instagram','Company','https://instagram.com/company')
        save_channel(self.store,'Instagram','Company revised','https://instagram.com/company/')
        channels=self.store.get('company_channels')
        self.assertEqual(len(channels),1);self.assertEqual(channels[0]['authorization'],'Not authorized')
        with self.assertRaises(ValueError):save_channel(self.store,'Facebook','Company','https://name:password@example.com')
    def test_advertising_is_separate_from_organic_frequency(self):
        data=validate(pd.read_excel(ROOT/'synthetic-travel-inputs.xlsx',sheet_name=None))
        entries=generate(data,channels=AD_CHANNELS,social=7,email=0,ads=1)
        self.assertTrue(entries)
        self.assertEqual({e['channel'] for e in entries},set(AD_CHANNELS))
        self.assertEqual(len(entries),18)

if __name__=='__main__':unittest.main()
