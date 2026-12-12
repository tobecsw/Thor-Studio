import json,os,sys,tempfile,unittest
from pathlib import Path
from thor_studio import features
from thor_studio.route_contract import inventory,diff
class CloseoutTests(unittest.TestCase):
 def test_trash_restore(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d).resolve();(root/'vae').mkdir();p=root/'vae/example.safetensors';p.write_bytes(b"fixture")
   r=features.trash_model(root,'vae/example.safetensors');self.assertFalse(p.exists())
   self.assertEqual(features.trash_entries(root)[0]['rel'],'vae/example.safetensors')
   p.write_bytes(b"new")
   with self.assertRaises(ValueError):features.restore_model(root,r['trashed'])
   p.unlink();features.restore_model(root,r['trashed']);self.assertEqual(p.read_bytes(),b"fixture")
   self.assertEqual(features.trash_entries(root),[])
 def test_route_change(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'app.py';b=p.with_suffix('.json');p.write_text('@app.get("/a")\ndef a(x:int):pass\n')
   b.write_text(json.dumps(inventory(p)));self.assertFalse(any(diff(p,b).values()))
   p.write_text('@app.get("/a")\ndef a(x:str):pass\n@app.post("/b")\ndef b():pass\n')
   self.assertEqual(diff(p,b),{'added':['POST /b'],'removed':[],'changed':['GET /a']})
