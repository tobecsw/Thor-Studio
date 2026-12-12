import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from thor_studio import managed as m
class ThorManagedReleaseTests(unittest.TestCase):
 def test_forward(self):
  a="a"*40;b="b"*40
  self.assertTrue(m.verify_forward_release(a,b,{"status":"ahead","behind_by":0,"ahead_by":1,"merge_base_commit":{"sha":a}}))
  for status in ("behind","diverged","identical","unknown"):
   with self.assertRaises(RuntimeError):m.verify_forward_release(a,b,{"status":status,"behind_by":0,"ahead_by":1,"merge_base_commit":{"sha":a}})
  with self.assertRaises(RuntimeError):m.verify_forward_release(a,a,{})
  with self.assertRaises(RuntimeError):m.verify_forward_release(a,b,{"status":"ahead","behind_by":0,"ahead_by":1,"merge_base_commit":{"sha":b}})
 def test_saved_library_and_spill(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);base=p/"models";default=base/"default";alt=base/"alt";state=p/"state";spill=p/"spill";other=spill/"other"
   for q in (default,alt):
    for k in ("diffusion_models","text_encoders","vae","loras"):(q/k).mkdir(parents=True)
   state.mkdir();other.mkdir(parents=True)
   (state/"studio_config.json").write_text(json.dumps({"models_dir":str(alt),"spill_dir":str(other)}))
   with patch.dict(os.environ,{"THOR_STUDIO_MODELS":str(default),"THOR_STUDIO_STATE":str(state),"THOR_STUDIO_SPILL":str(spill)}):
    self.assertEqual(m.root(),alt.resolve());self.assertEqual(m.spill(),other.resolve())
    with self.assertRaises(ValueError):m.select_models(base)
    with self.assertRaises(ValueError):m.select_spill(p)
 def test_pins_missing(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(RuntimeError):m.release_pin(Path(d),"tela")
