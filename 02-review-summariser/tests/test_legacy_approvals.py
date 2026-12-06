import unittest
import test_product
from backend import main as m

class LegacyApprovalChecks(unittest.TestCase):
    setUp=test_product.Product.setUp
    tearDown=test_product.Product.tearDown
    authorize=test_product.Product.authorize
    ready=test_product.Product.ready
    def seed_legacy(self):
        self.ready()
        with m.db() as c:
            c.execute("UPDATE reviews SET draft=?,status='approved',revision=2 WHERE id='R001'",('Your comments will be shared with the team.',))
            c.execute("UPDATE reviews SET status='approved',revision=2 WHERE id='R002'")
    def test_legacy_state_revokes_invalid_approval(self):
        self.seed_legacy();r=self.client.get('/api/state').json()['reviews'][0]
        self.assertEqual((r['status'],r['revision']),('pending',3))
        self.assertEqual(self.client.get('/api/reviews/R001/history').json()[-1]['action'],'approval requires renewed review')
    def test_legacy_export_excludes_invalid(self):
        self.seed_legacy();out=self.client.get('/api/export');self.assertEqual(out.status_code,200);self.assertNotIn('R001',out.text);self.assertIn('R002',out.text)
    def test_legacy_copy_blocks_and_persists(self):
        self.seed_legacy();self.assertEqual(self.client.get('/api/reviews/R001/approved').status_code,409)
        with m.db() as c:self.assertEqual(c.execute("SELECT status FROM reviews WHERE id='R001'").fetchone()[0],'pending')
    def test_legacy_stale_approval_rejected(self):
        self.seed_legacy();self.client.get('/api/state');self.assertEqual(self.client.post('/api/reviews/R001/decision',json={'action':'approved','revision':2}).status_code,409)

