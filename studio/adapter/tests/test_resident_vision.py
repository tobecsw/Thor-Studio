import ast,types,json,io,base64,pathlib
from PIL import Image
p=pathlib.Path(__file__).resolve().parents[1]/'thor_studio/runtime_hooks.py'
a=ast.parse(p.read_text())
install=next(x for x in a.body if isinstance(x,ast.FunctionDef) and x.name=="install_x99_llm")
nodes=[x for x in install.body if isinstance(x,ast.FunctionDef) and x.name in ("guarded_completion","response_error","private_get")]
class R:
 def __init__(self,status=200,d=None):self.status_code=status;self.d=d
 def json(self):return self.d
class S:
 def __enter__(self):return self
 def __exit__(self,*x):pass
 def get(self,u,**kw):
  assert kw["allow_redirects"] is False and self.trust_env is False
  return R(d=H if u.endswith("/health") else V if u.endswith("/status") else G)
 def post(self,u,**kw):
  assert kw["allow_redirects"] is False and self.trust_env is False
  posts.append(kw);return R(200)
req=types.SimpleNamespace(Session=S,Response=R,RequestException=OSError)
ns={"requests":req,"json":json,"base":"http://192.0.2.10:8080/v1","alias":"local-resident"}
exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),"isolated","exec"),ns)
f=ns["guarded_completion"]
buf=io.BytesIO();Image.new("RGB",(4,4),"red").save(buf,"PNG")
uri="data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode()
img={"type":"image_url","image_url":{"url":uri}}
text={"type":"text","text":"synthetic"}
def reset(model):
 global H,V,G,posts
 H={"status":"ok","model":model,"loaded":True,"loading":False,"images":True}
 V={"model":model,"loaded":True,"loading":False,"asleep":False,"vision":{"enabled":True,"available":True,"error":None}}
 G={"data":[{"id":model,"images":True,"architecture":{"input_modalities":["text","image"]}}]}
 posts=[]
def invoke(model,content):
 return f(lambda url,**kw:R(201),ns["base"]+"/chat/completions",headers={"Authorization":"sentinel"},payload={"model":model,"messages":[{"role":"user","content":content}]},timeout=5)
def good(m,w,content,wire):
 reset(m);assert invoke(w,content).status_code==200 and len(posts)==1
 assert posts[0]["json"]["model"]==wire and "Authorization" not in posts[0]["headers"]
 assert ("X-X99-Resident-Only" in posts[0]["headers"])==(wire!="local-resident")
def bad(m,w,content,mutator=lambda:None):
 reset(m);mutator();assert invoke(w,content).status_code==400 and not posts
n="vision-model-a";q="vision-model-b"
good(n,"local-resident",[text,img],n)
good(q,"local-resident",[text,img],q)
good(q,q,[text,img],q)
good(n,"local-resident","text","local-resident")
good(n,n,[text],n)
bad(n,q,[img])
bad(n,"missing",[img])
bad(n,"local-resident",[img],lambda:H.update(images=False))
bad(n,"local-resident",[img],lambda:V.update(asleep=True))
bad(n,"local-resident",[img],lambda:V.update(model=q))
bad(n,"local-resident",[img],lambda:G.update(data=[]))
bad(n,"local-resident",[img],lambda:V["vision"].update(available=False))
bad(n,"local-resident",[{"type":"image_url","image_url":{"url":"https://example.com/private"}}])
bad(n,"local-resident",[{"type":"image_url","image_url":{"url":"data:image/png;base64,YWJj"}}])
bad(n,"local-resident",[{"type":"audio","data":"fake"}])
bad(n,"local-resident",[img]*12)
assert f(lambda url,**kw:R(201),"https://external.invalid/v1/chat/completions",headers={},payload={},timeout=1).status_code==201
print("17 isolation checks passed; no network or model calls")
