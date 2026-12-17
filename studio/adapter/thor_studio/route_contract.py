"""Native API surface audit: static review gates plus runtime visibility."""
import ast,json,sys,re
from pathlib import Path
VERBS={"get","post","put","delete","patch"}
def inventory(source):
    p=Path(source);files=[p]
    if p.name=="app.py" and (p.parent/"routes").is_dir():
        files.extend(sorted((p.parent/"routes").glob("*_routes.py")))
    out={}
    for f in files:
        t=ast.parse(f.read_text(encoding="utf8"))
        for n in t.body:
            if not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
            for d in n.decorator_list:
                if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and isinstance(d.func.value,ast.Name) and d.func.value.id in {"app","router"} and d.func.attr in VERBS and d.args and isinstance(d.args[0],ast.Constant):
                    key=d.func.attr.upper()+" "+d.args[0].value
                    if key in out:raise ValueError("Duplicate route "+key)
                    out[key]={"name":n.name,"signature":ast.dump(n.args,include_attributes=False)}
    return out
def diff(source,baseline):
    now=inventory(source);old=json.loads(Path(baseline).read_bytes())
    return {"added":sorted(now.keys()-old.keys()),"removed":sorted(old.keys()-now.keys()),"changed":sorted(k for k in now.keys()&old.keys() if now[k]!=old[k])}
def runtime_report(app,managed):
    result=[]
    routes=list(app.routes);upstream=sys.modules.get("studio.app")
    if upstream is not None and getattr(upstream,"app",None) is app:
        for name in ("workspace_router","generation_router","system_ops_router"):
            router=getattr(upstream,name,None)
            if router is not None:routes.extend(router.routes)
    seen=set()
    for r in routes:
        path=getattr(r,"path","")
        if not path.startswith("/api/"):continue
        sample=re.sub(r"\{[^}]+\}","audit-id",path)
        for verb in sorted(getattr(r,"methods",[]) or []):
            key=(verb,path)
            if key in seen:continue
            seen.add(key)
            result.append({"method":verb,"path":path,"enabled":managed.route_allowed(verb,sample)})
    return {"routes":result,"blocked":[r for r in result if not r["enabled"]]}
if __name__=="__main__":
    d=diff(sys.argv[1],sys.argv[2]);print(json.dumps(d,ensure_ascii=False))
    if any(d.values()):raise SystemExit(3)
