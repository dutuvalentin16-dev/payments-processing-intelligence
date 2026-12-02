import unittest
from fastapi.testclient import TestClient
from payments.api import app
class ApiTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.c=TestClient(app)
 def test_health(self):self.assertEqual(self.c.get('/health').json()['status'],'ok')
 def test_summary(self):self.assertEqual(self.c.get('/v1/summary').json()['baseline']['attempts'],1800)
 def test_pagination(self):
  r=self.c.get('/v1/payments?merchant=Atlas%20Market&month=2026-01&limit=5').json();self.assertEqual(len(r['items']),5);self.assertTrue(all(x['merchant']=='Atlas Market' and x['day'].startswith('2026-01') for x in r['items']))
 def test_invalid_limit(self):self.assertEqual(self.c.get('/v1/payments?limit=999').status_code,422)
 def test_invalid_state(self):self.assertEqual(self.c.get('/v1/payments?state=UNKNOWN').status_code,422)
 def test_reconciliation(self):self.assertEqual(self.c.get('/v1/reconciliation').json()['total'],35)
 def test_ledger(self):self.assertEqual(len(self.c.get('/v1/ledger').json()['accounts']),2)
 def test_read_only(self):self.assertEqual(self.c.post('/v1/payments',json={}).status_code,405)
