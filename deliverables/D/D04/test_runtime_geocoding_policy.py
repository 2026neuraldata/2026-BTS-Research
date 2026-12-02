"""Synthetic offline tests only, no real facility coordinates."""
import unittest
from runtime_geocoding_policy import evaluate
class Gate(unittest.TestCase):
    def setUp(self):
        self.row=dict(facility_id='SYNTHETIC',query_address='가상시 예시로 123',preflight_status='eligible_on_demand')
        self.d=dict(addresses=[self.row['query_address']],exact_address_type=True,latitude=37.0,longitude=127.0)
    def run_gate(self,docs,complete=True,**kw):
        return evaluate(self.row,dict(complete=complete,candidates=docs),provider='synthetic',checked_at='2000-01-01T00:00:00Z',**kw)
    def test_candidate(self):
        r=self.run_gate([self.d]);self.assertEqual(r['status'],'address_candidate');self.assertFalse(r['facility_location_verified']);self.assertEqual(r['latitude'],37)
    def test_missing(self):
        self.row['query_address']='';self.assertEqual(self.run_gate([self.d])['status'],'manual_review_required')
    def test_review(self):
        self.row['preflight_status']='manual_review_required';self.assertIsNone(self.run_gate([self.d])['latitude'])
    def test_empty(self):self.assertEqual(self.run_gate([])['status'],'no_match')
    def test_multiple(self):self.assertEqual(self.run_gate([self.d,self.d])['status'],'ambiguous')
    def test_incomplete(self):self.assertEqual(self.run_gate([self.d],False)['status'],'ambiguous')
    def test_mismatch(self):
        self.d['addresses']=['가상시 예시로 124'];self.assertEqual(self.run_gate([self.d])['status'],'address_mismatch')
    def test_centroid(self):
        self.d['exact_address_type']=False;self.assertIsNone(self.run_gate([self.d])['longitude'])
    def test_swapped(self):
        self.d.update(latitude=127,longitude=37);self.assertEqual(self.run_gate([self.d])['status'],'invalid_coordinate')
    def test_nan(self):
        self.d['latitude']='nan';self.assertEqual(self.run_gate([self.d])['status'],'invalid_coordinate')
    def test_provider_error(self):self.assertEqual(self.run_gate([self.d],provider_error=True)['status'],'provider_error')
    def test_provenance(self):self.assertEqual(evaluate(self.row,dict(complete=True,candidates=[self.d]))['status'],'provider_error')
if __name__=='__main__':unittest.main()
