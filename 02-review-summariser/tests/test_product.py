import os,tempfile,unittest,csv,io,json
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend import main as m
from backend.preprocessing import parse_csv,sanitize
from backend.analyser import classify,aggregate,validate_draft,insights
from backend.prompts import ANALYSIS,BASIC,DRAFT,INSIGHTS,REFERENCE
from evaluation.evaluate import metrics

CSV=b'review_text,rating,rating_scale,property\nHelpful staff and clean room.,9,10,Test property\nDirty bathroom but convenient location.,5,10,Test property\n'
class Fake:
    model='test-fixture-not-live'
    def generate(self,system,payload):
        if system==INSIGHTS:return {'summary':'Guests mention service and cleanliness.','strengths':[{'text':'Helpful staff','review_ids':['R001']}],'improvements':[],'actions':[]}
        items=[]
        for r in payload['reviews']:
            if system==DRAFT:items.append({'id':r['id'],'draft':'Thank you for sharing your experience. We appreciate your feedback about your stay.'})
            elif system==REFERENCE:items.append({'id':r['id'],'sentiment':'positive','themes':['Staff & service']})
            else:items.append({'id':r['id'],'sentiment':'positive' if r['id']=='R001' else 'mixed','aspects':[{'theme':'Staff & service' if r['id']=='R001' else 'Cleanliness & hygiene','sentiment':'positive' if r['id']=='R001' else 'negative','evidence':'Helpful staff' if r['id']=='R001' else 'Dirty bathroom'}]})
        return {'items':items}
class Product(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'REVIEW_DB':self.tmp.name+'/test.sqlite3'});self.env.start();self.old=m.provider;m.provider=Fake();self.client=TestClient(m.app);self.client.post('/api/import',files={'file':('fixture.csv',CSV,'text/csv')})
    def tearDown(self):m.provider=self.old;self.env.stop();self.tmp.cleanup()
    def authorize(self):self.assertEqual(self.client.post('/api/privacy',json={'confirmed':True}).status_code,200)
    def ready(self):self.authorize();self.assertEqual(self.client.post('/api/analyse').status_code,200);self.assertEqual(self.client.post('/api/drafts',json={}).status_code,200)
    def test_state(self):self.assertEqual(self.client.get('/api/state').json()['metrics']['total'],2)
    def test_privacy_gate(self):self.assertEqual(self.client.post('/api/analyse').status_code,409)
    def test_analysis(self):self.authorize();s=self.client.post('/api/analyse').json();self.assertEqual(s['metrics']['analyzed'],2);self.assertEqual(s['metrics']['sentiments']['mixed'],1);self.assertEqual(self.client.post('/api/analyse').json()['metrics']['analyzed'],2)
    def test_drafts_pending(self):self.ready();s=self.client.get('/api/state').json();self.assertEqual(s['metrics']['statuses']['pending'],2);self.assertEqual(self.client.get('/api/export').status_code,409)
    def test_export_only_approved(self):self.ready();r=self.client.post('/api/reviews/R001/decision',json={'action':'approved','revision':1});self.assertEqual(r.status_code,200);out=self.client.get('/api/export');self.assertIn('R001',out.text);self.assertNotIn('R002',out.text)
    def test_edit_invalidates(self):self.ready();self.client.post('/api/reviews/R001/decision',json={'action':'approved','revision':1});r=self.client.put('/api/reviews/R001/draft',json={'draft':'Thank you for your feedback.','revision':2});self.assertEqual(r.status_code,200);self.assertEqual(self.client.get('/api/export').status_code,409)
    def test_reject(self):self.ready();self.assertEqual(self.client.post('/api/reviews/R001/decision',json={'action':'rejected','revision':1}).status_code,200);self.assertEqual(self.client.get('/api/reviews/R001/approved').status_code,409)
    def test_revision_conflict(self):self.ready();self.assertEqual(self.client.post('/api/reviews/R001/decision',json={'action':'approved','revision':0}).status_code,409)
    def test_regenerate_invalidates(self):self.ready();self.client.post('/api/reviews/R001/decision',json={'action':'approved','revision':1});self.client.post('/api/drafts',json={'review_id':'R001'});self.assertEqual(self.client.get('/api/reviews/R001/approved').status_code,409)
    def test_insights(self):self.ready();r=self.client.post('/api/insights');self.assertEqual(r.status_code,200);self.assertEqual(r.json()['insights']['strengths'][0]['review_ids'],['R001'])
    def test_import_reset(self):self.ready();self.client.post('/api/import',files={'file':('fixture.csv',CSV,'text/csv')});s=self.client.get('/api/state').json();self.assertFalse(s['privacy_confirmed']);self.assertEqual(s['metrics']['analyzed'],0)
    def test_no_public_evaluation(self):self.assertEqual(self.client.get('/api/evaluation').status_code,404)
    def test_history(self):self.ready();self.client.post('/api/reviews/R001/decision',json={'action':'approved','revision':1});self.assertEqual([r['action'] for r in self.client.get('/api/reviews/R001/history').json()],['generated','approved'])
    def test_invalid_import(self):self.assertEqual(self.client.post('/api/import',files={'file':('bad.csv',b'bad,data\na,b','text/csv')}).status_code,422)
class Validation(unittest.TestCase):
    def test_privacy(self):self.assertNotIn('a@example.com',sanitize('Email a@example.com'));self.assertIn('[redacted]',sanitize('reservation id ABC123'))
    def test_rating(self):
        with self.assertRaises(ValueError):parse_csv(b'review_text,rating\nFine,nan')
    def test_duplicate(self):self.assertEqual(len(parse_csv(b'review_text,rating\nFine,5\nFine,5')),1)
    def test_bad_evidence(self):
        class Bad(Fake):
            def generate(self,s,p):
                result=super().generate(s,p);result['items'][0]['aspects'][0]['evidence']='invented';return result
        with self.assertRaises(ValueError):classify(Bad(),parse_csv(CSV))
    def test_unknown_id(self):
        class Bad(Fake):
            def generate(self,s,p):
                result=super().generate(s,p);result['items'][0]['id']='R999';return result
        with self.assertRaises(ValueError):classify(Bad(),parse_csv(CSV))
    def test_promise(self):
        with self.assertRaises(ValueError):validate_draft('We guarantee a free stay.')
    def test_aggregate_distinct(self):
        r=parse_csv(CSV)[0];a={'theme':'Staff & service','sentiment':'positive','evidence':'Helpful staff'};r['analysis']={'sentiment':'positive','aspects':[a,a]};self.assertEqual(aggregate([r])['themes'][0]['count'],1)
    def test_metrics(self):
        r={'reference':{'sentiment':'positive','themes':['Staff & service']},'prediction':{'sentiment':'positive','aspects':[{'theme':'Staff & service','evidence':'Helpful staff'}]}};m=metrics([r]);self.assertEqual(m['theme_micro_f1_completed'],1);self.assertEqual(m['sentiment_accuracy_all'],1)
if __name__=='__main__':unittest.main()
