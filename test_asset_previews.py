import unittest
from urllib.parse import urlsplit,parse_qs
from pathlib import Path
from asset_previews import resolve_test_link,preview_html,uploaded_image

class PreviewChecks(unittest.TestCase):
    def setUp(self):
        self.entry=dict(id='P',date='2026-11-02',channel='Email',product_ids=['P07'],campaign_id='',market='US',topic='Portugal coastal walks',synthetic=True)
    def test_dynamic_links_resolve_and_preserve_query_values(self):
        target=resolve_test_link('https://company.test/trips/{product_id}?tag=a&tag=b&name={first_name}',self.entry,'Alex & Jo',True)
        self.assertEqual(urlsplit(target).path,'/trips/P07')
        values=parse_qs(urlsplit(target).query)
        self.assertEqual(values['tag'],['a','b'])
        self.assertEqual(values['name'],['Alex & Jo'])
        self.assertEqual(values['utm_medium'],['email'])
    def test_unsafe_or_unknown_links_rejected(self):
        for target in ['javascript:alert(1)','https://user:password@company.test','https://company.test/{unknown}']:
            with self.assertRaises(ValueError):resolve_test_link(target,self.entry)
    def test_copy_is_escaped_and_demo_photo_included(self):
        html=preview_html(self.entry,dict(title='<script>alert(1)</script>',body='<img src=x onerror=alert(1)>',url='https://company.test',cta='Explore'))
        self.assertNotIn('<script>',html);self.assertIn('&lt;script&gt;',html)
        self.assertNotIn('<img src=x',html)
        self.assertIn('data:image/png;base64,',html)
        self.assertIn('target="_blank"',html)
    def test_upload_rejects_active_content(self):
        with self.assertRaises(ValueError):uploaded_image(b'<svg onload="alert(1)"></svg>')
        photo=Path('assets/portugal-coastal-illustrative.png').read_bytes()
        self.assertTrue(uploaded_image(photo).startswith('data:image/png;base64,'))

if __name__=='__main__':unittest.main()
