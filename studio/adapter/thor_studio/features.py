"""Thor deployment feature contracts, independent of upstream Studio implementation."""
import os,json,math,re,struct,uuid,threading
from pathlib import Path
from urllib.parse import urlsplit
from contextlib import contextmanager
HF_ENDPOINTS={"official":"https://huggingface.co","cn":"https://hf-mirror.com"}
import resource_pool
def memory():
    p=resource_pool.snapshot()
    return {**p,"manual_ceiling_gib":resource_pool.max_budget(p)}
def ceiling(engine_total=None):
    return resource_pool.max_budget(resource_pool.snapshot(),engine_total)
def budget(raw):
    return round(resource_pool.validate_budget(raw,resource_pool.snapshot()),1)
def launch_budget(raw):
    m=re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(gb|mb)",raw.lower())
    if not m:raise ValueError("Invalid GPU budget")
    n=float(m[1])/(1024 if m[2]=="mb" else 1)
    resource_pool.validate_budget(n,resource_pool.snapshot())
    return raw.lower()
def presets(native,engine_total,format_flag):
    if engine_total<=0:return native
    maximum=ceiling(engine_total)
    if maximum<float(native["min_custom_gb"]):raise ValueError("GPU pool below native minimum")
    return {**native,"max_custom_gb":maximum,"high_gb":maximum,"high_flag":format_flag(maximum,min_gb=float(native["min_custom_gb"]))}
def config_path():
    return Path(os.environ["THOR_STUDIO_STATE"])/"thor_features.json"
def settings():
    p=config_path()
    v=json.loads(p.read_bytes()) if p.is_file() else {}
    if not isinstance(v,dict) or set(v)-{"hf_source","output_dir"}:raise ValueError("Unknown external feature setting")
    if v.get("hf_source","official") not in HF_ENDPOINTS:raise ValueError("Unknown HF source")
    return v
def hf_endpoint():
    return HF_ENDPOINTS[settings().get("hf_source","official")]
def approved_output(raw,base):
    base=Path(base).resolve();p=Path(raw)
    if not p.is_absolute() or p.resolve()!=p or not p.is_dir() or p.stat().st_dev!=base.stat().st_dev:raise ValueError("Select an existing directory on the configured output filesystem")
    if p!=base:
        rel=p.relative_to(base)
        if len(rel.parts)!=2 or rel.parts[0]!="libraries" or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",rel.parts[1]):raise ValueError("Use an existing named folder under output/libraries")
    return p
def activate_output():
    base=Path(os.environ["THOR_OUTPUT_ROOT"]).resolve()
    os.environ["THOR_OUTPUT_BASE"]=str(base)
    selected=approved_output(settings().get("output_dir") or str(base),base)
    for name in ("images","videos","swaps","upscales","uploads","cache",".thor-staging"):
        p=selected/name
        if p.is_symlink():raise ValueError("Unexpected output symlink")
        p.mkdir(exist_ok=True)
        if not p.is_dir() or p.resolve()!=p or p.stat().st_dev!=selected.stat().st_dev:raise ValueError("Invalid output directory")
    logical=Path(os.environ.get("THOR_LOGICAL_OUTPUT_ROOT",str(base)))/selected.relative_to(base)
    os.environ.update(THOR_OUTPUT_ROOT=str(selected),THOR_STAGING_ROOT=str(selected/".thor-staging"),TELA_OUTPUT_DIR=str(selected),THOR_LOGICAL_OUTPUT_ROOT=str(logical))
def save_features(body):
    if not isinstance(body,dict) or set(body)-{"hf_source","output_dir"}:raise ValueError("Unknown feature settings")
    cfg=settings()
    if "hf_source" in body:
        if body["hf_source"] not in HF_ENDPOINTS:raise ValueError("Unknown HF source")
        cfg["hf_source"]=body["hf_source"]
    if "output_dir" in body:cfg["output_dir"]=str(approved_output(body["output_dir"],os.environ["THOR_OUTPUT_BASE"]))
    p=config_path();tmp=p.with_name("."+p.name+"."+uuid.uuid4().hex)
    try:
        with tmp.open("x",encoding="utf8") as f:json.dump(cfg,f,indent=2);f.flush();os.fsync(f.fileno())
        tmp.chmod(0o600);os.replace(tmp,p)
    finally:
        if tmp.exists():tmp.unlink()
    return cfg
def model_file(root,rel):
    root=Path(root).resolve();p=Path(rel)
    if p.is_absolute() or len(p.parts)!=2 or p.parts[0] not in ("diffusion_models","text_encoders","vae","loras") or p.suffix.lower()!=".safetensors" or any(x.startswith(".") for x in p.parts):raise ValueError("Only native model files may be selected")
    f=root/p
    if f.resolve()!=f or not f.is_file() or f.stat().st_dev!=root.stat().st_dev:raise ValueError("Missing or unsafe model file")
    return f
def inspect_model(root,rel):
    f=model_file(root,rel);n=f.stat().st_size
    with f.open("rb") as h:
        raw=h.read(8)
        if len(raw)!=8:raise ValueError("Incomplete model header")
        size=struct.unpack("<Q",raw)[0]
        if size>100*1024**2 or size<2 or size+8>n:raise ValueError("Invalid model header")
        head=json.loads(h.read(size))
    return {"name":f.name,"bytes":n,"tensors":len([x for x in head if x!="__metadata__"]),"metadata":{str(k)[:100]:str(v)[:300] for k,v in list(head.get("__metadata__",{}).items())[:20]}}
def list_models(root):
    result=[]
    for category in ("diffusion_models","text_encoders","vae","loras"):
        for f in sorted((root/category).glob("*.safetensors")):
            if not f.is_file() or f.is_symlink():continue
            result.append({"rel":f.relative_to(root).as_posix(),"bytes":f.stat().st_size})
            if len(result)>=500:return result
    return result
def trash_model(root,rel):
    f=model_file(root,rel);trash=root/".studio-trash"
    if trash.is_symlink():raise ValueError("Invalid trash")
    trash.mkdir(exist_ok=True)
    if trash.resolve()!=trash or trash.stat().st_dev!=root.stat().st_dev:raise ValueError("Invalid trash filesystem")
    dest=trash/(uuid.uuid4().hex+"-"+f.name)
    record=dest.with_name(dest.name+".json")
    with record.open("x",encoding="utf8") as h:json.dump({"rel":str(rel),"name":dest.name},h)
    try:os.rename(f,dest)
    except BaseException:record.unlink();raise
    return {"ok":True,"trashed":dest.name}
def trash_entries(root):
    root=Path(root).resolve();trash=root/".studio-trash"
    if not trash.is_dir() or trash.is_symlink():return []
    result=[]
    for record in sorted(trash.glob("*.safetensors.json")):
        if record.is_symlink():continue
        try:
            x=json.loads(record.read_bytes());f=trash/x["name"]
            if f.parent==trash and f.is_file() and not f.is_symlink() and record.name==f.name+".json":
                result.append({"name":f.name,"rel":x["rel"],"bytes":f.stat().st_size})
        except (ValueError,OSError,KeyError,TypeError):continue
    return result
def restore_model(root,name):
    root=Path(root).resolve();trash=root/".studio-trash"
    if not isinstance(name,str) or Path(name).name!=name or not re.fullmatch(r"[0-9a-f]{32}-.+\.safetensors",name):raise ValueError("Invalid trash entry")
    x=next((v for v in trash_entries(root) if v["name"]==name),None)
    if x is None:raise ValueError("Unknown trash entry")
    rel=Path(x["rel"]);target=root/rel
    if len(rel.parts)!=2 or rel.parts[0] not in ("diffusion_models","text_encoders","vae","loras") or target.parent.resolve()!=target.parent or target.exists() or target.is_symlink():raise ValueError("Restore destination unavailable")
    source=trash/name
    os.link(source,target);source.unlink();(trash/(name+".json")).unlink()
    return {"ok":True,"restored":str(rel)}
def purge_model(root,name):
    root=Path(root).resolve();trash=root/".studio-trash"
    x=next((v for v in trash_entries(root) if v["name"]==name),None)
    if x is None or Path(name).name!=name:raise ValueError("Unknown trash entry")
    f=trash/name
    if f.is_symlink() or f.resolve()!=f:raise ValueError("Unsafe trash entry")
    f.unlink();(trash/(name+".json")).unlink()
    return {"ok":True,"purged":name}
def register(app,upstream,managed):
    from fastapi import HTTPException
    from fastapi.responses import FileResponse
    def idle():
        if upstream.TASKS.running or upstream.QUEUE_CTRL.is_any_busy() or upstream.QUEUE_CTRL.snapshot().get("pending_count",0):raise HTTPException(409,"Wait until task and queue are idle")
    @app.get("/api/thor/features")
    def get_features():
        base=Path(os.environ["THOR_OUTPUT_BASE"]);dirs=[str(base)]
        libraries=base/"libraries"
        if libraries.is_dir() and not libraries.is_symlink():
            for p in sorted(libraries.iterdir())[:300]:
                try:dirs.append(str(approved_output(p,base)))
                except (ValueError,OSError):pass
        return {"settings":settings(),"memory":memory(),"output_dirs":dirs,"active_output":os.environ["THOR_OUTPUT_ROOT"],"models":str(managed.root()),"hf_endpoints":HF_ENDPOINTS}
    @app.post("/api/thor/features")
    def set_features(body:dict):
        idle()
        try:return {"ok":True,"settings":save_features(body),"output_restart_required":settings().get("output_dir",os.environ["THOR_OUTPUT_BASE"])!=os.environ["THOR_OUTPUT_ROOT"]}
        except (ValueError,OSError,TypeError) as e:raise HTTPException(400,str(e))
    @app.get("/api/thor/models")
    def files():return {"root":str(managed.root()),"files":list_models(managed.root())}
    @app.get("/api/thor/model-info")
    def info(rel:str):
        try:return inspect_model(managed.root(),rel)
        except (ValueError,OSError,TypeError) as e:raise HTTPException(400,str(e))
    @app.post("/api/thor/model-trash")
    def remove(body:dict):
        idle()
        if set(body)!={"rel","confirm"} or body["confirm"] is not True:raise HTTPException(400,"Explicit confirmation required")
        # Serialize against task start using the upstream lock. Do not call task methods while held.
        with upstream.TASKS.lock:
            if upstream.TASKS.running:raise HTTPException(409,"Task busy")
            try:return trash_model(managed.root(),body["rel"])
            except (ValueError,OSError,TypeError) as e:raise HTTPException(400,str(e))
    @app.get("/api/thor/trash")
    def trash():return {"files":trash_entries(managed.root())}
    @app.post("/api/thor/model-restore")
    def restore(body:dict):
        idle()
        if set(body)!={"name","confirm"} or body["confirm"] is not True:raise HTTPException(400,"Explicit confirmation required")
        with upstream.TASKS.lock:
            if upstream.TASKS.running:raise HTTPException(409,"Task busy")
            try:return restore_model(managed.root(),body["name"])
            except (ValueError,OSError,TypeError) as e:raise HTTPException(400,str(e))
    @app.post("/api/thor/model-purge")
    def purge(body:dict):
        idle()
        if set(body)!={"name","confirm"} or body["confirm"]!="PERMANENT":raise HTTPException(400,"Explicit permanent deletion confirmation required")
        with upstream.TASKS.lock:
            if upstream.TASKS.running:raise HTTPException(409,"Task busy")
            try:return purge_model(managed.root(),body["name"])
            except (ValueError,OSError,TypeError) as e:raise HTTPException(400,str(e))
    @app.get("/api/thor/compatibility")
    def compatibility():
        from thor_studio.route_contract import runtime_report
        return runtime_report(app,managed)
    @app.get("/api/thor/features.js")
    def js():return FileResponse(Path(__file__).with_name("features.js"),media_type="application/javascript")
