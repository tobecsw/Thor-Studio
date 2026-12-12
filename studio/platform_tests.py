"""Run upstream tests in a disposable copy, adapting two known Windows-specific fixtures on Linux."""
from pathlib import Path
import hashlib,os,shutil,sys,subprocess as sp,json
def main():
 source,target=map(Path,sys.argv[1:3])
 assert not target.exists()
 shutil.copytree(source,target,ignore=shutil.ignore_patterns('__pycache__'))
 adjustments=[]
 def adjust(rel,old,new):
  p=target/rel;s=p.read_text(encoding='utf8')
  if s.count(old)!=1:raise RuntimeError('Upstream test fixture changed; review '+rel)
  p.write_bytes(s.replace(old,new).encode('utf8'))
  adjustments.append(rel)
 if os.name=='posix':
  adjust('tests/test_task_queue.py','if any(ord(ch) > 127 for ch in out_arg):','if studio_app.os.name == "nt" and any(ord(ch) > 127 for ch in out_arg):')
  # Use the expected Windows representation, without changing the registry implementation.
  adjust('tests/test_v051_features.py','self.assertIn(str(fake_bin), store["Path"][0])','self.assertIn(str(fake_bin).replace("/", chr(92)), store["Path"][0])')
  adjust('tests/test_v051_features.py','patch.object(studio_app.os, "name", "nt"):\n                added = studio_app.add_dir_to_persistent_windows_path(fake_bin)','patch.object(studio_app.os, "name", "nt"), patch.object(studio_app.os, "path", __import__("ntpath")), patch.object(studio_app.os, "pathsep", ";"):\n                added = studio_app.add_dir_to_persistent_windows_path(fake_bin)')
 print(json.dumps({'platform':os.name,'test_only_adjustments':adjustments,'source_unchanged':True}),flush=True)
 env=os.environ.copy();env['PYTHONPATH']=str(target)+os.pathsep+env.get('PYTHONPATH','')
 return sp.call([sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_*.py'],cwd=target,env=env)
if __name__=='__main__':raise SystemExit(main())
