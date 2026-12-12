"""Unprivileged Studio preparation. Official upstream updater + existing Git patch tools."""
from pathlib import Path
import ast,os,sys,json,hashlib,subprocess as sp,zipfile,re,shutil
from studio.updater import check_remote_release,download_release_archive,validate_update_archive,normalize_relpath
def sha(b):return hashlib.sha256(b).hexdigest()
def tree(p):return {q.relative_to(p).as_posix():sha(q.read_bytes()) for q in p.rglob('*') if q.is_file() and '.git' not in q.relative_to(p).parts and '__pycache__' not in q.relative_to(p).parts}
def version(root):
 t=ast.parse((root/'studio/app.py').read_text(encoding='utf8'))
 for n in t.body:
  if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='STUDIO_VERSION' for x in n.targets):return ast.literal_eval(n.value)
 raise ValueError('Missing installed version')
def run(cmd,**kw):return sp.run([str(x) for x in cmd],check=True,timeout=180,**kw)
def git(repo,*args):return sp.check_output(['git','-C',str(repo),*args],timeout=120)
def main():
 live,P,S=map(Path,sys.argv[1:4]);assert all(x.is_absolute() for x in (live,P,S))
 old=json.loads((P/'upstream-lock.json').read_bytes())['studio']['commit'];current=version(live)
 info=check_remote_release(current_version=current,default_min_tela='0.5.1',default_best_tela='0.5.18',mirror='',timeout=12)
 if not info.get('ok'):raise RuntimeError('Official update check failed')
 if not info.get('update_available'):
  (S/'receipt.json').write_text(json.dumps({'no_update':True,'version':current}));return
 assert info.get('has_verified_sha256')
 v=str(info['latest_version']);name='Tela-H3-Studio-v'+v+'.zip'
 assert re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',v) and info['asset_name']==name and info['asset_url']=='https://github.com/panxxpan/Tela-H3-Studio/releases/download/v'+v+'/'+name
 archive=S/name;archive_cache_reused=False
 if len(sys.argv)==5:
  cache=Path(sys.argv[4]);assert cache.is_absolute() and cache.resolve()==cache and cache.parent==S.parent and cache!=S
  ca=cache/name
  assert ca.is_file() and not ca.is_symlink()
  assert sha(ca.read_bytes())==str(info['expected_sha256']).lower(),'Cached archive differs from current official checksum'
  shutil.copyfile(ca,archive);archive_cache_reused=True
  print('Reusing board-local ZIP matching newly retrieved official SHA256',flush=True)
 else:
  download_release_archive(info['asset_url'],archive,mirror=os.environ.get('THOR_UPDATE_MIRROR',''),log_cb=lambda x:print(x,flush=True))
 receipt=validate_update_archive(archive,expected_sha256=info['expected_sha256'],require_core_files=True)
 repo=S/'repo';cache_reused=False
 # Optional explicit board-local cache. It is only a source of Git objects, never an approval.
 # Official release metadata, ZIP checksum, source bytes and forward ancestry remain mandatory.
 if len(sys.argv)==5:
  cache=Path(sys.argv[4]);assert cache.is_absolute() and cache.resolve()==cache and cache.parent==S.parent and cache!=S
  ca=cache/name;cr=cache/'repo'
  assert ca.is_file() and not ca.is_symlink() and sha(ca.read_bytes())==receipt['sha256'],'Cached official ZIP identity differs'
  assert cr.is_dir() and cr.resolve()==cr and not any(p.is_symlink() for p in cr.rglob('*'))
  shutil.copytree(cr,repo);cache_reused=True
  print('Reusing board-local Git objects for identical verified official release',flush=True)
 else:
  run(['git','init','-q',repo]);run(['git','-C',repo,'fetch','--no-tags','--depth=80','https://github.com/panxxpan/Tela-H3-Studio.git','refs/tags/v'+v])
 commit=git(repo,'rev-parse','FETCH_HEAD^{commit}').decode().strip();assert re.fullmatch(r'[0-9a-f]{40}',commit) and commit!=old
 if sp.run(['git','-C',str(repo),'merge-base','--is-ancestor',old,commit]).returncode:run(['git','-C',repo,'fetch','--no-tags','--deepen=400','https://github.com/panxxpan/Tela-H3-Studio.git','refs/tags/v'+v])
 assert sp.run(['git','-C',str(repo),'merge-base','--is-ancestor',old,commit]).returncode==0
 with zipfile.ZipFile(archive) as z:
  for f in z.infolist():
   if not f.is_dir():assert git(repo,'show',commit+':'+normalize_relpath(f.filename)).replace(b'\r\n',b'\n')==z.read(f).replace(b'\r\n',b'\n'),f.filename
 print('Official release and Git ancestry verified',v,commit,flush=True)
 candidate=S/'candidate';cmd=[sys.executable,'-B',P/'refresh_upstream.py','studio','--repo',repo,'--commit',commit,'--output',candidate,'--git','git']
 review=P/'studio/review/review.json'
 if review.is_file():
  doc=json.loads(review.read_bytes())
  if (doc['base_commit'],doc['commit'])==(old,commit):cmd+=['--review',review]
 run(cmd)
 r=json.loads((candidate/'refresh-receipt.json').read_bytes());assert r['source_replay'] and not r['conflicts']
 source=S/'source';run([sys.executable,'-B',candidate/'prepare_sources.py','studio','--repo',repo,'--output',source,'--git','git'])
 # First migration only: replay an exact-hash-reviewed local patch, no bundled new source.
 mig=P/'studio/migration/contract.json'
 if mig.is_file():
  m=json.loads(mig.read_bytes())
  if old==m['base_commit']:
   assert commit==m['target_commit'],'Newer unreviewed migration target; stop'
   delta=mig.parent/'local-adaptations.patch';assert sha(delta.read_bytes())==m['delta_sha256'] and tree(source)==m['input']
   run(['git','apply','--check',delta],cwd=source);run(['git','apply',delta],cwd=source);assert tree(source)==m['output']
   upstream=S/'canonical-base';upstream.mkdir()
   import tarfile,io
   with tarfile.open(fileobj=io.BytesIO(git(repo,'archive','--format=tar',commit))) as t:t.extractall(upstream,filter='data')
   before=tree(upstream);after=tree(source);run(['git','init','-q',upstream]);run(['git','-C',upstream,'add','-f','-A']);run(['git','-C',upstream,'-c','user.email=local@localhost','-c','user.name=Thor maintenance','commit','-qm','Pinned upstream'])
   for k in before.keys()-after.keys():(upstream/k).unlink()
   for k in after:
    if before.get(k)!=after[k]:
     q=upstream/k;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((source/k).read_bytes())
   run(['git','-C',upstream,'add','-f','-A'])
   patch=git(upstream,'diff','--cached','--binary','--full-index','--no-ext-diff','HEAD','--')
   f=candidate/'studio/source-tree.json';f.write_text(json.dumps({'upstream':before,'patched':after},ensure_ascii=False,indent=2));(candidate/'studio/thor.patch').write_bytes(patch)
   lock=json.loads((candidate/'upstream-lock.json').read_bytes());lock['studio'].update(patch_sha256=sha(patch),source_tree_manifest_sha256=sha(f.read_bytes()));(candidate/'upstream-lock.json').write_text(json.dumps(lock,indent=2))
   run([sys.executable,'-B',candidate/'prepare_sources.py','studio','--repo',repo,'--output',S/'replay','--git','git']);assert tree(S/'replay')==after
 assert version(source)==v
 contract=candidate/'studio/adapter/thor_studio'
 run([sys.executable,'-B',contract/'route_contract.py',source/'studio/app.py',contract/'native-route-contract.json'])
 adapter=candidate/'studio/adapter';assert tree(adapter)==json.loads((candidate/'studio/adapter-manifest.json').read_bytes())
 # One-time review and transition inputs are no longer required by the candidate's new locked source.
 if mig.is_file() and old==json.loads(mig.read_bytes())['base_commit']:
  shutil.rmtree(candidate/'studio/migration')
  if (candidate/'studio/review').is_dir():shutil.rmtree(candidate/'studio/review')
 # Existing dependencies are reused. Unknown dependency changes stop rather than mutate shared system packages.
 assert (source/'requirements.txt').read_bytes()==(live/'requirements.txt').read_bytes(),'Dependency change requires isolated dependency validation'
 testenv=os.environ.copy();testenv['PYTHONPATH']=os.pathsep.join([str(source),str(candidate/'studio/adapter'),str(candidate/'foundation'),testenv.get('PYTHONPATH','')])
 for k in tuple(testenv):
  if k.startswith(('THOR_','TELA_')):testenv.pop(k,None)
 with (S/'upstream-tests.log').open('wb') as f:
  t=sp.run([sys.executable,'-B',candidate/'studio/platform_tests.py',source,S/'upstream-test-copy'],cwd=source,env=testenv,stdout=f,stderr=sp.STDOUT,timeout=180)
 assert t.returncode==0,(S/'upstream-tests.log').read_text(errors='replace')[-2000:]
 with (S/'adapter-tests.log').open('wb') as f:
  t=sp.run([sys.executable,'-B','-m','unittest','discover','-s',str(adapter/'tests'),'-p','test_*.py'],cwd=source,env=testenv,stdout=f,stderr=sp.STDOUT,timeout=90)
 assert t.returncode==0,(S/'adapter-tests.log').read_text(errors='replace')[-2000:]
 sums=[{'path':k,'bytes':(candidate/k).stat().st_size,'sha256':h} for k,h in sorted(tree(candidate).items()) if k!='SHA256SUMS.json']
 (candidate/'SHA256SUMS.json').write_text(json.dumps(sums,indent=2))
 res={'old_version':current,'version':v,'old_commit':old,'commit':commit,'source_replay':True,'official_sha256':receipt['sha256'],'official_files':receipt['file_count'],'upstream_tests_passed':True,'test_log_sha256':sha((S/'upstream-tests.log').read_bytes()),'reviewed_conflicts':r['reviewed_conflicts'],'retained_engine':True,'verified_git_cache_reused':cache_reused,'verified_zip_cache_reused':archive_cache_reused}
 (S/'receipt.json').write_text(json.dumps(res,indent=2));print(json.dumps(res),flush=True)
if __name__=='__main__':main()
