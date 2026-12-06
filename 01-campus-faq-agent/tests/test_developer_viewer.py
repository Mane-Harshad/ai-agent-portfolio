import unittest
from developer.view_evaluation import build,load_csv,get_metrics,percent
class DeveloperViewerTests(unittest.TestCase):
    def test_saved_report(self):
        report=build()
        rows=[r for r in load_csv('live_results.csv') if r.get('mode')=='rag']
        metrics=get_metrics('live_metrics.json')
        self.assertIn('Individual test results',report)
        if metrics:
            self.assertIn(f"{percent(metrics.get('passed',0),metrics.get('total',0)):.2f}%",report)
        self.assertEqual(report.count('class="test" data-state='),len(rows))
        self.assertEqual(report.count('data-state="failed"'),sum(r.get('passed','').lower()!='true' and r.get('actual_status')!='error' for r in rows))
    def test_viewer_does_not_require_api(self):
        self.assertNotIn('/api/evaluation',build())
