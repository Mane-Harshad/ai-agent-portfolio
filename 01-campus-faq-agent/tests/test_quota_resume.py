import csv, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from backend.llm import Gemini, ProviderError
from evaluation.evaluate import score_case, save, load_previous

class QuotaTests(unittest.TestCase):
    @patch.dict('os.environ',{'GEMINI_API_KEY':'test','GEMINI_MODEL':'test','GEMINI_MIN_INTERVAL_SECONDS':'15'})
    @patch('backend.llm.time.sleep')
    @patch('backend.llm.requests.post')
    def test_spacing(self, post, sleep):
        post.return_value.ok=True
        post.return_value.json.return_value={'candidates':[{'content':{'parts':[{'text':'{}'}]}}]}
        g=Gemini();g.generate('s',{});g.generate('s',{})
        self.assertEqual(post.call_count,2);self.assertGreater(sleep.call_args.args[0],14)

    @patch.dict('os.environ',{'GEMINI_API_KEY':'test','GEMINI_MODEL':'test'})
    @patch('backend.llm.time.sleep')
    @patch('backend.llm.requests.post')
    def test_retry_hint(self, post, sleep):
        bad=Mock(ok=False,status_code=429,headers={});bad.json.return_value={'error':{'details':[{'retryDelay':'2s'}]}}
        good=Mock(ok=True);good.json.return_value={'candidates':[{'content':{'parts':[{'text':'{}'}]}}]}
        post.side_effect=[bad,good];self.assertEqual(Gemini().generate('s',{}),{});self.assertEqual(post.call_count,2)

    @patch.dict('os.environ',{'GEMINI_API_KEY':'test','GEMINI_MODEL':'test'})
    @patch('backend.llm.requests.post')
    def test_daily_not_retried(self, post):
        post.return_value.ok=False;post.return_value.status_code=429;post.return_value.headers={};post.return_value.json.return_value={'error':{'details':[{'violations':[{'quotaId':'RequestsPerDay'}]},{'retryDelay':'2s'}]}}
        with self.assertRaisesRegex(ProviderError,'Daily'):Gemini().generate('s',{})
        self.assertEqual(post.call_count,1)

    def test_checkpoint_resume(self):
        cases=[{'id':str(i),'category':'unsupported','question':str(i),'expected_status':'refused','expected_ids':[],'required_terms':[]} for i in range(2)]
        result={'status':'refused','answer':'I do not know','citations':[],'retrieved':[],'latency_ms':1,'reason':'test'}
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp);row=score_case(cases[0],result,'rag','semantic');rows={('rag','0'):row}
            m=save(path,'live',rows,['rag'],cases,'semantic','test');self.assertEqual(m['rag']['pending'],1)
            self.assertEqual(load_previous(path,['rag'],cases,'semantic','test'),rows)
            with self.assertRaises(ValueError):load_previous(path,['rag'],cases,'semantic','different')
