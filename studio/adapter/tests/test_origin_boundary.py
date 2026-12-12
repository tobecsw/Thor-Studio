import ipaddress,unittest
from thor_studio.managed import origin_allowed
class OriginBoundary(unittest.TestCase):
 def test_proxy_and_direct(self):
  p=ipaddress.ip_address('192.0.2.1')
  d=ipaddress.ip_address('192.0.2.3')
  h={'host':'192.0.2.8:8902','origin':'https://studio.example','sec-fetch-site':'same-origin'}
  self.assertTrue(origin_allowed(h,p,{p}))
  self.assertFalse(origin_allowed(h,d,{p}))
  self.assertFalse(origin_allowed(dict(h,**{'sec-fetch-site':'cross-site'}),p,{p}))
  self.assertFalse(origin_allowed(dict(h,**{'sec-fetch-site':'same-site'}),p,{p}))
  self.assertFalse(origin_allowed(dict(h,**{'sec-fetch-site':''}),p,{p}))
  self.assertTrue(origin_allowed(dict(h,**{'sec-fetch-site':''}),p,{p},{'https://studio.example'}))
  self.assertFalse(origin_allowed(dict(h,origin='null'),p,{p}))
  self.assertFalse(origin_allowed(dict(h,origin='https://user@studio.example'),p,{p}))
  self.assertTrue(origin_allowed({'host':'192.0.2.8:8902','origin':'http://192.0.2.8:8902'},d,{p}))
  self.assertTrue(origin_allowed({'host':'192.0.2.8:8902'},d,{p}))
  self.assertFalse(origin_allowed({'host':'192.0.2.8:8902','sec-fetch-site':'cross-site'},d,{p}))
