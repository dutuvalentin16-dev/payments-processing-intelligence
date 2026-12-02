import copy,csv,tempfile,unittest
from pathlib import Path
from payments.pipeline import generate,build,validate,replay,reconcile,render,rows

class PipelineTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.path=Path(cls.tmp.name);generate(cls.path);cls.data=build(cls.path)
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def test_valid(self):self.assertTrue(validate(self.data))
 def test_fixture_volume(self):self.assertEqual(self.data['baseline']['attempts'],1800)
 def test_event_volume(self):self.assertEqual(self.data['baseline']['events'],5129)
 def test_fixture_determinism(self):
  with tempfile.TemporaryDirectory() as t:
   generate(t);self.assertEqual(build(t),self.data)
 def test_state_counts(self):
  b=self.data['baseline'];self.assertEqual(b['approved'],1653);self.assertEqual(b['captures'],1592)
 def test_money(self):
  b=self.data['baseline'];self.assertEqual(b['captured'],38264149);self.assertEqual(b['net'],b['captured']-b['refunded']-b['disputed']);self.assertEqual(b['outstanding'],b['net']-b['settled'])
 def test_source_statement_reconciliation(self):self.assertEqual(sum(int(r['amount_cents']) for r in rows(self.path/'settlements.csv')),self.data['baseline']['statement_total'])
 def test_expected_exceptions(self):self.assertEqual(self.data['baseline']['exceptions'],35)
 def test_outcome_types(self):self.assertEqual({r['control'] for r in self.data['reconciliation']},{'MATCHED','MISSING','AMOUNT_MISMATCH','DUPLICATE','ORPHAN'})
 def test_orphan(self):self.assertEqual(reconcile(None,1,100),'ORPHAN')
 def test_missing(self):self.assertEqual(reconcile({'state':'SETTLED','settled':100},0,0),'MISSING')
 def test_duplicate_precedence(self):self.assertEqual(reconcile({'state':'SETTLED','settled':100},2,100),'DUPLICATE')
 def test_unexpected(self):self.assertEqual(reconcile({'state':'CAPTURED','settled':0},1,100),'UNEXPECTED')
 def test_not_due(self):self.assertEqual(reconcile({'state':'CAPTURED','settled':0},0,0),'NOT_DUE')
 def test_matching(self):self.assertEqual(reconcile({'state':'SETTLED','settled':100},1,100),'MATCHED')
 def test_wrong_amount(self):self.assertEqual(reconcile({'state':'SETTLED','settled':100},1,99),'AMOUNT_MISMATCH')
 def test_replay_partial_capture(self):self.assertEqual(replay({'requested':100},[{'type':'AUTHORIZE','cents':100},{'type':'CAPTURE','cents':60},{'type':'REFUND','cents':10},{'type':'SETTLE','cents':50}])['settled'],50)
 def test_illegal_transition(self):self.assertRaises(ValueError,replay,{'requested':100},[{'type':'CAPTURE','cents':100}])
 def test_overrefund(self):self.assertRaises(ValueError,replay,{'requested':100},[{'type':'AUTHORIZE','cents':100},{'type':'CAPTURE','cents':60},{'type':'REFUND','cents':61}])
 def test_wrong_settlement(self):self.assertRaises(ValueError,replay,{'requested':100},[{'type':'AUTHORIZE','cents':100},{'type':'CAPTURE','cents':60},{'type':'SETTLE','cents':61}])
 def test_ledger(self):self.assertEqual(sum(r['debit'] for r in self.data['ledger']),sum(r['credit'] for r in self.data['ledger']))
 def test_tamper(self):
  d=copy.deepcopy(self.data);d['payments'][0]['net']+=1;self.assertRaises(ValueError,validate,d)
 def test_tamper_daily(self):
  d=copy.deepcopy(self.data);d['daily'][0]['captured']+=1;self.assertRaises(ValueError,validate,d)
 def test_tamper_recon(self):
  d=copy.deepcopy(self.data);d['reconciliation'][0]['actual']+=1;self.assertRaises(ValueError,validate,d)
 def test_tamper_journal(self):
  d=copy.deepcopy(self.data);d['ledger'][0]['debit']+=1;self.assertRaises(ValueError,validate,d)
 def test_public_boundary(self):
  d=copy.deepcopy(self.data);d['payments'][0]['merchant']='Unverified input'
  with tempfile.TemporaryDirectory() as t:
   self.assertRaisesRegex(ValueError,'canonical synthetic',render,d,Path(t)/'output');self.assertFalse((Path(t)/'output').exists())
 def test_rendered_csv(self):
  with tempfile.TemporaryDirectory() as t:
   render(self.data,t);self.assertEqual(sum(int(r['actual']) for r in rows(Path(t)/'reconciliation.csv')),self.data['baseline']['statement_total'])
 def test_no_sensitive_fields(self):self.assertFalse({'pan','cvv','email','cardholder','account_number'}&set(self.data['payments'][0]))
