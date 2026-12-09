import unittest
from unittest.mock import patch
from website_profile import analyze


class EditorialTests(unittest.TestCase):
    def scan(self, home, about=''):
        def read(url):
            if url.endswith('robots.txt'):
                return 404,{},''
            return 200,{'Content-Type':'text/html'},about if url.endswith('about') else home
        with patch('website_profile.request',side_effect=read):
            return analyze('example.org','Intrepid Travel')

    def test_screenshot_language(self):
        result=self.scan('<meta name="description" content="The best small group tour means you’ll travel the local way. Affordable travel packages and the experience of a lifetime. Book an Intrepid tour today."><h1>Real and remarkable small group trips worldwide</h1><h2>Our trip styles</h2>')
        self.assertEqual(result['description'],'Intrepid Travel offers small group trips worldwide.')
        self.assertEqual(result['voice'],'')

    def test_about_page_and_nested_prose(self):
        result=self.scan('<p>We offer guided tours for independent travellers.</p><nav><a href="/about">Who we are</a></nav>',
                         '<p>We organise small-group <a href="/trips">walking trips</a> in Europe.</p><p>Your local guides explain the history of each village along the route.</p>')
        self.assertEqual(result['description'],'Intrepid Travel organises small-group walking trips in Europe.')
        self.assertIn('Address the reader',result['voice'])
        self.assertIn('Name the people',result['voice'])
        self.assertEqual(result['editorial_evidence'][0][1],'https://example.org/about')

    def test_navigation_is_not_prose(self):
        result=self.scan('<nav><p>We offer the tools you need to manage your account.</p></nav><h1>Who we are</h1>')
        self.assertEqual((result['description'],result['voice']),('',''))
