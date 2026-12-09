import unittest
import pandas as pd
from io import BytesIO
from company_workspace import validate_catalog, propose, save_context, read_catalog
from planner import Store


class CompanyTests(unittest.TestCase):
    def setUp(self):
        self.products = validate_catalog(pd.DataFrame([
            dict(product_id='S1',name='Bookkeeping',audience='Small businesses',description='Monthly bookkeeping'),
            dict(product_id='S2',name='Reporting',audience='Retailers',description='Monthly reports')]))
        self.controls = dict(start='2027-01-01',end='2027-01-31',weekdays=[0],channels=['Email','LinkedIn'],audience='Local retailers',goal='Acquisition',voice='Plain and helpful')

    def test_company_dates_channels_and_rotation(self):
        entries=propose(dict(name='Example accounting'),self.products,self.controls,[])
        self.assertEqual(len(entries),8)
        self.assertEqual({e['product_ids'][0] for e in entries},{'S1','S2'})
        self.assertTrue(all(e['audience']=='Local retailers' and e['date'].startswith('2027-01') for e in entries))

    def test_research_is_product_specific_and_attributed(self):
        entries=propose(dict(name='Example accounting'),self.products,self.controls,[dict(product_id='S1',summary='Manual research',url='https://example.com/article')])
        self.assertIn('not independently verified',entries[0]['rationale'])
        self.assertNotIn('Manual research',entries[2]['rationale'])

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            validate_catalog(pd.DataFrame([self.products[0],self.products[0]]))

    def test_context_changes_invalidate_approval(self):
        store=Store(':memory:')
        try:
            entry=propose(dict(name='Example accounting'),self.products,self.controls,[])[0]
            store.save(entry,approve_by='Reviewer')
            save_context(store,'controls',self.controls)
            self.assertTrue(store.entries()[0]['stale'])
            self.assertEqual(store.entries()[0]['status'],'Draft')
        finally:
            store.db.close()

    def test_excel_and_json_imports(self):
        workbook=BytesIO()
        pd.DataFrame(self.products).to_excel(workbook,index=False,sheet_name='Products')
        workbook.seek(0);workbook.name='products.xlsx'
        self.assertEqual(read_catalog(workbook),self.products)
        import json
        feed=BytesIO(json.dumps({'products':self.products}).encode());feed.name='feed.json'
        self.assertEqual(read_catalog(feed),self.products)

    def test_inventory_exclusion_and_optional_sources(self):
        products=validate_catalog(pd.DataFrame([dict(self.products[0],inventory_count=0),dict(self.products[1],inventory_count='')]))
        entries=propose(dict(name='Example'),products,self.controls,[dict(product_id='',summary='',url='https://example.com')])
        self.assertTrue(all(e['product_ids']==['S2'] for e in entries))
        with self.assertRaises(ValueError):
            validate_catalog(pd.DataFrame([dict(self.products[0],inventory_count=-1)]))

    def test_rejection_clears_approval_and_preserves_history(self):
        store=Store(':memory:')
        try:
            entry=propose(dict(name='Example'),self.products,self.controls,[])[0]
            approved=store.save(entry,approve_by='Reviewer')
            rejected=store.save(approved,review_status='Rejected')
            self.assertEqual(rejected['status'],'Rejected')
            self.assertEqual(rejected['approved_by'],'')
            self.assertEqual(store.db.execute('SELECT count(*) FROM versions').fetchone()[0],2)
        finally:
            store.db.close()

if __name__=='__main__':
    unittest.main()
