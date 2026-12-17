import json,tempfile,unittest,zipfile
from pathlib import Path
from thor_studio import supervisor
class FakeUpdater:
 def __init__(self,root,requirements=False):
  self.root=root;self.staging=root/'out/staging';self.backups=root/'out/backups'
  self.staging.mkdir(parents=True);self.backups.mkdir()
  self.pending=root/'out/pending.json';self.last=root/'out/last.json'
  self.backup=self.backups/'old.zip';self.backup.write_bytes(b'fixture')
  (root/'studio').mkdir();(root/'studio/app.py').write_bytes(b'old')
  (self.staging/'studio').mkdir();(self.staging/'studio/app.py').write_bytes(b'new');(self.staging/'studio/new.py').write_bytes(b'new file')
  self.pending.write_text(json.dumps({'from_version':'old','to_version':'new','backup_zip':str(self.backup),'staging_dir':str(self.staging),'requirements_changed':requirements}))
  self.calls=[]
 def get_update_paths(self,root):
  return {'pending_file':self.pending,'last_result_file':self.last,'staging_dir':self.staging,'backups_dir':self.backups}
 def validate_update_archive(self,path,require_core_files=True):
  assert path.is_file()
 def is_allowed_update_relpath(self,p):return p.startswith('studio/')
 def apply_pending_update(self,root,skip_pip=True):
  assert skip_pip
  self.calls.append('apply')
  j=json.loads(self.pending.read_bytes());self.pending.unlink()
  if j['to_version']=='new':
   (root/'studio/app.py').write_bytes(b'new');(root/'studio/new.py').write_bytes(b'new file')
  else:(root/'studio/app.py').write_bytes(b'old')
  return {'ok':True}
 def create_backup(self,root,version,protect):
  assert self.backup.name in protect
  p=self.backups/'new.zip';p.write_bytes(b'fixture')
  return p
 def stage_archive_for_apply(self,root,archive,action,from_version,to_version,backup_zip):
  assert archive==self.backup and action=='rollback'
  self.pending.write_text(json.dumps({'from_version':from_version,'to_version':to_version}))
class SupervisorTests(unittest.TestCase):
 def test_success(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);u=FakeUpdater(root)
   child=object()
   self.assertIs(supervisor.apply_and_restart(root,u,lambda:child,lambda c,v:v=='new',lambda c:self.fail()),child)
   self.assertEqual((root/'studio/app.py').read_bytes(),b'new')
   self.assertEqual(u.calls,['apply'])
 def test_failed_health_rolls_back_exactly(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);u=FakeUpdater(root);children=[object(),object()];stopped=[]
   final=supervisor.apply_and_restart(root,u,lambda:children.pop(0),lambda c,v:v=='old',stopped.append)
   self.assertEqual(len(stopped),1)
   self.assertEqual((root/'studio/app.py').read_bytes(),b'old')
   self.assertFalse((root/'studio/new.py').exists())
   self.assertTrue(json.loads(u.last.read_bytes())['rolled_back'])
   self.assertEqual(u.calls,['apply','apply'])
 def test_satisfied_dependency_change_can_apply(self):
  with tempfile.TemporaryDirectory() as td:
   from unittest.mock import patch
   root=Path(td);u=FakeUpdater(root,requirements=True)
   (root/'requirements.txt').write_text('requests>=2\n')
   (u.staging/'requirements.txt').write_text('requests>=2\npillow>=10\n')
   u.is_allowed_update_relpath=lambda p:p.startswith('studio/') or p=='requirements.txt'
   with patch('thor_studio.dependency_gate.metadata.version',return_value='13.0'):
    supervisor.apply_and_restart(root,u,lambda:object(),lambda c,v:v=='new',lambda c:self.fail())
   self.assertEqual(u.calls,['apply'])
 def test_requirements_change_preserves_current(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);u=FakeUpdater(root,requirements=True)
   supervisor.apply_and_restart(root,u,lambda:object(),lambda c,v:v=='old',lambda c:self.fail())
   self.assertEqual(u.calls,[])
   self.assertEqual((root/'studio/app.py').read_bytes(),b'old')
   self.assertFalse(u.pending.exists())
   self.assertFalse(json.loads(u.last.read_bytes())['ok'])
if __name__=='__main__':unittest.main()
