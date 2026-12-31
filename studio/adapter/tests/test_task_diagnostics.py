import pathlib,importlib.util,threading
p=pathlib.Path(__file__).resolve().parents[1]/"thor_studio/task_diagnostics.py"
spec=importlib.util.spec_from_file_location("diag",p);d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
class Task:
 def __init__(self):
  self.lock=threading.Lock();self.cancel_flag=False;self.lines=[];self.rc=0;self.running=False;self.last_error=""
 def _begin_task_runtime(self,*args,**kw):self.lines=[];self.running=True;self.cancel_flag=False;self.last_error=""
 def log(self,msg,*args,**kw):self.lines.append(msg)
 def run_cmd(self,cmd,*args,**kw):
  self.log("tela: warning: requested window single-pass")
  for l in cmdlines:self.log(l)
  self.log("[EXIT] 子进程退出码: "+str(self.rc))
  return self.rc
 def last_tela_error(self):return "native original error"
d.install_class(Task)
t=Task();cmd=["/managed/tela","render","--size","832x480","--frames","124","--steps","8","--prompt","secret-do-not-project"]
guard="Thor guard: Resource guard: ordinary RAM 2243 MiB below 2500 MiB for 3 consecutive samples"
cmdlines=[guard];t._begin_task_runtime("generate","ignored");t.rc=3;assert t.run_cmd(cmd)==3
assert t.last_tela_error()==guard and guard in t.lines and t.lines[0].startswith("tela: warning")
assert t._thor_attempt=={"size":"832×480","frames":124,"steps":8}
n={"has_run":True,"text":"old 928×544 124 frames","detail":"native result"}
r=d.fingerprint(n,True,t._thor_attempt,False,False)
assert r["text"]=="Current render · 832×480 · 124 frames · 8 steps" and "Previous successful: old 928×544" in r["detail"]
assert "secret" not in str(r) and "928" not in r["text"]
r=d.fingerprint(n,False,t._thor_attempt,True,False);assert r["text"].startswith("Last attempt failed") and "832" in r["text"]
t.cancel_flag=True;assert t.last_tela_error()=="native original error"
assert d.fingerprint(n,False,t._thor_attempt,True,True)["text"].startswith("Last attempt canceled")
t._begin_task_runtime("generate","ignored");assert t._thor_attempt is None and t.last_tela_error()=="native original error"
cmdlines=[guard];t.rc=0;assert t.run_cmd(cmd)==0 and t.last_tela_error()=="native original error"
t.rc=3;cmdlines=[];assert t.run_cmd(cmd)==3 and t.last_tela_error()=="native original error"
cmdlines=[guard,"ordinary subsequent log"];assert t.run_cmd(cmd)==3 and t.last_tela_error()=="native original error"
cmdlines=[guard];t.rc=2;assert t.run_cmd(cmd)==2 and t.last_tela_error()=="native original error"
t.rc=3;cmdlines=[guard];assert t.run_cmd(["other","render","--size","832x480"])==3 and t.last_tela_error()=="native original error"
t._begin_task_runtime("generate","ignored");cmdlines=["Thor guard: output verified; GPU released on exit"];assert t.run_cmd(cmd)==3 and t.last_tela_error()=="native original error"
assert d.terminal_guard("prompt contains Thor guard: arbitrary text") is None
assert d.terminal_guard("Thor guard: x\nnew") is None
assert d.actual_render(["tela","render","--prompt","--size","--size","832x480","--frames=124","--steps=8"])=={"size":"832×480","frames":124,"steps":8}
assert d.actual_render(["tela","render","--size","832x480","--size","928x544"]) is None
assert d.actual_render(["tela","render","--size","auto"])=={"size":None}
r=d.fingerprint(n,True,None,False,False);assert "dimensions pending" in r["text"] and "928" not in r["text"]
r=d.fingerprint(n,False,None,False,False,{"status":"failed","params":{"size":"832x480","steps":8,"prompt":"not shown"}})
assert "requested" in r["text"] and "832×480" in r["text"] and "actual aligned dimensions unknown" in r["detail"] and "not shown" not in str(r)
assert d.fingerprint(n,False,None,False,False,{"status":"done"})["text"].startswith("Previous successful:")
assert d.fingerprint({},False,None,False,False)["text"]=="Ready · no current render"
assert d.history_request({"status":"failed","params":{"size":"invalid","steps":-3,"frames":None}})["size"] is None
before=Task.run_cmd;d.install_class(Task);assert Task.run_cmd==before
print("26 isolated diagnostics assertions passed")
