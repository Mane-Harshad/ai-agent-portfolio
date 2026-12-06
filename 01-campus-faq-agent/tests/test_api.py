import unittest
from fastapi.testclient import TestClient
from unittest.mock import patch
from backend import main
class APITests(unittest.TestCase):
    def setUp(self): self.c=TestClient(main.app)
    def test_pages(self):
        for url in ['/', '/assets/style.css','/assets/app.js','/api/health','/api/sources','/assets/icons.svg','/assets/favicon.svg']: self.assertEqual(self.c.get(url).status_code,200)
    def test_private_evaluation(self):
        self.assertEqual(self.c.get('/api/evaluation').status_code,404)
        self.assertNotIn('configured',self.c.get('/api/health').json())
    def test_api_refuses_empty(self): self.assertEqual(self.c.post('/api/ask',json={'question':''}).status_code,422)
    @patch.dict('os.environ',{'ANSWER_MODE':'offline','RETRIEVER':'lexical'})
    def test_ask(self):
        main.cache.clear(); result=self.c.post('/api/ask',json={'question':'Where is the project lab?'}).json(); self.assertEqual(result['status'],'answered'); self.assertEqual(set(result),{'status','answer','citations'}); main.cache.clear()
    def test_invalid_feedback(self): self.assertEqual(self.c.post('/api/feedback',json={'rating':'helpful','passage_ids':['D999']}).status_code,400)
if __name__=='__main__': unittest.main()
