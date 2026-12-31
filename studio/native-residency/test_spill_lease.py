import ast,os,stat,tempfile,re,time,subprocess,json
from pathlib import Path
p=Path(__file__).with_name('cli_guard_helpers.py')
tree=ast.parse(p.read_text());fns=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('begin_owned_spill','reap_owned_spill')]
mem=lambda:{'HugePages_Total':23040,'HugePages_Free':23040,'HugePages_Rsvd':0,'SwapTotal':0}
env=globals().copy();exec(compile(ast.Module(body=fns,type_ignores=[]),str(p),'exec'),env)
begin,clean=env['begin_owned_spill'],env['reap_owned_spill']
n=0
def ck(x):
 global n
 assert x;n+=1
def gone(pid,s):raise ProcessLookupError()
class Child:
 pid=12345
 def __init__(self,rc=0):self.rc=rc
 def poll(self):return self.rc
def fill(p,pid=12345):
 d=p/f'run_{pid}_0_987';d.mkdir();(d/'shard_0.spill').write_bytes(b'fixture');return d
with tempfile.TemporaryDirectory(dir='/run') as td:
 root=Path(td);p,i=begin(root);ck(clean(p,i,None,mem,lambda _:None,gone) and not list(root.iterdir()))
 p,i=begin(root);d=fill(p);ck(clean(p,i,Child(-15),mem,lambda _:None,gone) and not list(root.iterdir()))
 p,i=begin(root);d=fill(p);samples=iter([dict(mem(),HugePages_Free=100),dict(mem(),HugePages_Rsvd=1),mem()]);ck(clean(p,i,Child(-15),lambda:next(samples),lambda _:None,gone))
 p,i=begin(root);d=fill(p);ck(not clean(p,i,Child(None),mem,lambda _:None,gone) and d.exists());ck(not clean(p,i,Child(),mem,lambda _:None,lambda *a:None) and d.exists());ck(not clean(p,i,Child(),lambda:dict(mem(),HugePages_Free=22999),lambda _:None,gone) and d.exists());ck(not clean(p,i,Child(),lambda:dict(mem(),SwapTotal=1),lambda _:None,gone));ck(not clean(p,i,Child(),lambda:dict(mem(),HugePages_Rsvd=1),lambda _:None,gone));ck(not clean(p,(i[0],i[1]+1,i[2]),Child(),mem,lambda _:None,gone))
 try:begin(root);raise AssertionError('unresolved root accepted')
 except RuntimeError:n+=1
 (d/'unknown.txt').write_text('fixture');ck(not clean(p,i,Child(),mem,lambda _:None,gone) and (d/'shard_0.spill').exists());(d/'unknown.txt').unlink()
 (d/'shard_1.spill').symlink_to('/etc/passwd');ck(not clean(p,i,Child(),mem,lambda _:None,gone));(d/'shard_1.spill').unlink()
 os.link(d/'shard_0.spill',d/'shard_1.spill');ck(not clean(p,i,Child(),mem,lambda _:None,gone));(d/'shard_1.spill').unlink()
 ck(not clean(p,i,Child(),mem,lambda _:None,lambda *a: (_ for _ in ()).throw(PermissionError())))
 ck(clean(p,i,Child(),mem,lambda _:None,gone))
 p,i=begin(root);d=fill(p,pid=2);ck(not clean(p,i,Child(),mem,lambda _:None,gone));(d/'shard_0.spill').unlink();d.rmdir();p.rmdir()
 p,i=begin(root);real=subprocess.Popen(['sleep','1'],start_new_session=True);d=fill(p,real.pid);ck(not clean(p,i,real,mem,lambda _:None));real.terminate();real.wait();ck(clean(p,i,real,mem,lambda _:None))
print(json.dumps({'checks':n,'native_gpu_started':False,'actual_child_group':True}))
