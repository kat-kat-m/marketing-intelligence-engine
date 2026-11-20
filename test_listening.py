import json
import tempfile
import unittest
from pathlib import Path

from listening import fetch, import_url, merge, normalise_rows, parse_items, read_source, to_observations
from planner import Store

PRODUCTS = [dict(product_id='P03', name='Vietnam Food Trail', description='Markets and food walks'),
            dict(product_id='P07', name='Portugal Coastal Walks', description='Coastal trails')]
RSS = '''<?xml version="1.0"?><rss><channel>
<item><title>Why Vietnam street food tours are booming</title><link>https://blog.example.org/vietnam</link>
<pubDate>Tue, 10 Nov 2026 09:00:00 GMT</pubDate><description>&lt;p&gt;Readers say they want to eat where locals eat.&lt;/p&gt;</description></item>
<item><title>Packing for winter</title><link>https://blog.example.org/packing</link><description>Layers matter.</description></item>
</channel></rss>'''
ATOM = '''<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Coastal walking in Portugal</title>
<link href="https://news.example.org/portugal"/><updated>2026-11-02T10:00:00Z</updated><summary>Trails and food.</summary></entry></feed>'''


def fetcher(responses):
    def get(url):
        return responses[url]
    return get


class ListeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'test.sqlite')

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def test_rss_and_atom_items_are_parsed(self):
        items = parse_items('https://blog.example.org/feed', RSS)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]['published'], '2026-11-10')
        self.assertEqual(items[0]['text'], 'Readers say they want to eat where locals eat.')
        atom = parse_items('https://news.example.org/feed', ATOM)
        self.assertEqual(atom[0]['link'], 'https://news.example.org/portugal')
        self.assertEqual(atom[0]['published'], '2026-11-02')

    def test_html_page_becomes_one_item(self):
        items = parse_items('https://example.org/a', '<html><title>T</title><nav><p>Menu</p></nav><p>Real paragraph.</p></html>')
        self.assertEqual(items[0]['text'], 'Real paragraph.')

    def test_redirects_are_followed_through_the_safe_fetcher(self):
        get = fetcher({'https://a.example.org/feed': (301, {'Location': 'https://b.example.org/feed'}, ''),
                       'https://b.example.org/feed': (200, {}, RSS)})
        url, body = fetch('https://a.example.org/feed', get)
        self.assertEqual(url, 'https://b.example.org/feed')

    def test_keyword_matching_without_ai(self):
        obs = read_source('https://blog.example.org/feed', PRODUCTS, fetcher({'https://blog.example.org/feed': (200, {}, RSS)}), use_ai=False)
        self.assertEqual(obs[0]['product_ids'], ['P03'])
        self.assertEqual(obs[1]['product_ids'], [])
        self.assertEqual(obs[0]['method'], 'Fetched')

    def test_ai_quotes_must_be_verbatim_and_products_known(self):
        items = parse_items('https://blog.example.org/feed', RSS)
        reply = {'items': [{'index': 0, 'summary': 'Demand for local food', 'quote': 'eat where locals eat', 'product_ids': ['P03', 'P99'], 'relevance': 3},
                           {'index': 1, 'summary': 'Packing', 'quote': 'an invented quote', 'product_ids': []}]}
        obs = to_observations('https://blog.example.org/feed', items, PRODUCTS, use_ai=True, complete_fn=lambda s, p: json.dumps(reply))
        self.assertEqual(obs[0]['quote'], 'eat where locals eat')
        self.assertEqual(obs[0]['product_ids'], ['P03'])
        self.assertEqual(obs[1]['quote'], '')

    def test_merge_keeps_reviewer_status(self):
        obs = read_source('https://blog.example.org/feed', PRODUCTS, fetcher({'https://blog.example.org/feed': (200, {}, RSS)}), use_ai=False)
        self.assertEqual(merge(self.store, obs), 2)
        self.store.put('observations', [dict(o, status='Useful') for o in self.store.get('observations')])
        self.assertEqual(merge(self.store, obs), 0)
        self.assertTrue(all(o['status'] == 'Useful' for o in self.store.get('observations')))

    def test_n8n_import_normalises_rows(self):
        body = json.dumps({'observations': [{'title': 'Forum thread', 'summary': 'Travellers ask about rail', 'link': 'https://f.example.org/1',
                                              'published': '2026-11-03', 'product_ids': 'P07;P99', 'themes': 'rail, slow travel'}]})
        rows = import_url('https://n8n.example.org/webhook/listen', PRODUCTS, fetcher({'https://n8n.example.org/webhook/listen': (200, {}, body)}))
        self.assertEqual(rows[0]['product_ids'], ['P07'])
        self.assertEqual(rows[0]['themes'], ['rail', 'slow travel'])
        self.assertEqual(rows[0]['method'], 'Imported')

    def test_invalid_import_is_rejected(self):
        with self.assertRaises(ValueError):
            normalise_rows([{'link': 'https://x.example.org'}], PRODUCTS)
        with self.assertRaises(ValueError):
            normalise_rows('nope', PRODUCTS)


if __name__ == '__main__':
    unittest.main()
