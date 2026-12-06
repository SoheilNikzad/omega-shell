import unittest
from unittest.mock import patch
import intent_router as i
import web_tools as w
import blockchain_tools as b
A='TNUC9Qb1rRpS5CbWLmNMxXBjyFoydXjWFR'
class Routing(unittest.TestCase):
    def test_explicit_web(self):
        self.assertEqual(i.choose('درباره ترون در اینترنت جستجو کن',[]),(None,'web_search'))
    def test_private_search(self):
        for text in ['search '+A,'search password','search test@example.com','search 09123456789']:
            self.assertFalse(i.may_search(text))
    def test_read_scope(self):
        self.assertTrue(w.approved_page('https://developers.tron.network/docs/getting-started'))
        for url in ['https://192.168.9.119/','http://en.wikipedia.org/','https://en.wikipedia.org:8080/','https://en.wikipedia.org@localhost/','https://en.wikipedia.org/?q=secret']:
            self.assertFalse(w.approved_page(url),url)
    def test_html(self):
        html='<div class="snippet svelte-x" data-type="web"><a href="/go/v1/test"><div class="title search-snippet-title">TRON</div></a><div class="content abc line-clamp-dynamic">A <strong>network</strong></div></div>'
        self.assertEqual(w.parse_brave(html),[{'title':'TRON','url':'https://search.brave.com/go/v1/test','excerpt':'A network'}])
    def test_web_failure_not_guess(self):
        with patch.object(w,'collect',side_effect=OSError('private')):
            r=w.answer('جستجو کن');self.assertIsNone(r['tool']);self.assertNotIn('private',r['reply'])
    def test_semantic_route(self):
        with patch.object(i,'classify',return_value='usdt_balance'),patch.object(b,'rpc',side_effect=[hex(b.CHAINS['tron'][0]),'0x'+format(1000000,'064x')]):
            r,op=i.choose('تتر متعلق به این آدرس '+A,[])
            self.assertEqual(r['tool'],'get_token_balance');self.assertEqual(r['data']['address'],A)
    def test_rpc_followup(self):
        h=[{'role':'user','content':'موجودی تتر ترون میخوام'},{'role':'user','content':A}]
        with patch.object(b,'rpc',side_effect=[hex(b.CHAINS['tron'][0]),'0x'+format(1000000,'064x')]):
            r,_=i.choose('از سرویس rpc امگا استفاده کن',h);self.assertEqual(r['tool'],'get_token_balance')
    def test_source_links(self):
        with patch.object(w,'collect',return_value=('web_search',[{'title':'Test','url':'https://example.com/','excerpt':'Evidence'}])),patch.object(w,'summarize',return_value='Answer [1]'):
            r=w.answer('search test');self.assertEqual(r['tool'],'web_search');self.assertIn('https://example.com/',r['reply'])
if __name__=='__main__':unittest.main(verbosity=2)
