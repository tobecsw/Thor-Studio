"""Optional managed deployment. No private paths or credentials in source."""
import os, json, hashlib, shutil, socket, ipaddress, asyncio, sys, re
from pathlib import Path
from thor_studio import features

def default_root():
    value=os.environ.get("THOR_STUDIO_MODELS")
    return Path(value).resolve() if value else None

def _saved_path(key):
    state=os.environ.get("THOR_STUDIO_STATE")
    if not state:return ""
    try:return str(json.loads((Path(state)/"studio_config.json").read_text()).get(key) or "")
    except (OSError,ValueError,TypeError):return ""

def _allowed_path(raw, base):
    base=Path(base).resolve()
    path=Path(raw).resolve()
    if not path.is_relative_to(base) or not path.is_dir():
        raise ValueError("Directory must exist inside the configured storage area")
    if any(part.startswith(".") for part in path.relative_to(base).parts):
        raise ValueError("Hidden or staging directory cannot be selected")
    if path.stat().st_dev!=base.stat().st_dev:
        raise ValueError("Directory crosses the configured storage filesystem")
    return path

def select_models(raw):
    default=default_root()
    if default is None:return Path(raw).resolve()
    base=default.parent
    path=_allowed_path(raw,base)
    if path==base:raise ValueError("Select a model library, not its parent")
    categories=("diffusion_models","text_encoders","vae","loras")
    for name in categories:
        q=path/name
        if not q.is_dir() or q.is_symlink() or q.resolve().parent!=path or q.stat().st_dev!=path.stat().st_dev:
            raise ValueError("Select a complete native model library with the four category folders")
    return path

def select_spill(raw):
    base=os.environ.get("THOR_STUDIO_SPILL")
    if not base:return Path(raw).resolve()
    return _allowed_path(raw,base)

def root():
    default=default_root()
    if default is None:return None
    value=_saved_path("models_dir")
    if value:
        try:return select_models(value)
        except (OSError,ValueError):pass
    return default

def spill():
    base=os.environ.get("THOR_STUDIO_SPILL")
    if not base:return None
    value=_saved_path("spill_dir")
    if value:
        try:return select_spill(value)
        except (OSError,ValueError):pass
    return Path(base).resolve()

def config(cfg):
    if root():
        cfg=dict(cfg)
        try:models=select_models(cfg.get("models_dir") or root())
        except (OSError,ValueError):models=root()
        cfg.update(models_dir=str(models),comfyui_fallback=False,auto_check_update=False,mcp_lan_enabled=False,managed_foundation=True,onboarding_done=True,gpu_device=0,ram_budget_mode="auto")
        # Preserve native recommended/low/high/custom mode; saved manual values may
        # exceed a later smaller pool, so the effective native preset clamps at use.
        if cfg.get("vram_budget_mode")=="custom":
            n=float(cfg.get("vram_budget_custom_gb") or 0)
            if n>=3:cfg["vram_budget_custom_gb"]=min(n,features.ceiling())
        if spill():
            try:cfg["spill_dir"]=str(select_spill(cfg.get("spill_dir") or spill()))
            except (OSError,ValueError):cfg["spill_dir"]=str(spill())
    return cfg

def check_root(p):
    if root() and Path(p).resolve()!=root():
        from fastapi import HTTPException
        raise HTTPException(400,"Select and save the model library before downloading: "+str(root()))
    return root() if root() else Path(p)

def browse_directory(selection):
    from fastapi import HTTPException
    purpose=selection.get("purpose","models")
    if purpose not in ("models","spill"):raise HTTPException(400,"Unknown directory purpose")
    base=default_root().parent if purpose=="models" else Path(os.environ.get("THOR_STUDIO_SPILL",str(root()/".studio-spill"))).resolve()
    current=root() if purpose=="models" else spill()
    try:path=_allowed_path(selection.get("path") or current or base,base)
    except (OSError,ValueError) as exc:raise HTTPException(400,str(exc)) from exc
    folders=[]
    for q in sorted(path.iterdir(),key=lambda p:p.name.casefold()):
        if len(folders)>=300:break
        if q.name.startswith(".") or q.is_symlink() or not q.is_dir():continue
        if q.resolve().is_relative_to(base) and q.stat().st_dev==base.stat().st_dev:
            folders.append({"name":q.name,"path":str(q)})
    try:
        selectable=(select_models(path) if purpose=="models" else select_spill(path))==path
    except (OSError,ValueError):selectable=False
    return {"path":str(path),"root":str(base),"parent":str(path.parent) if path!=base else None,
            "folders":folders,"selectable":selectable,"free_bytes":shutil.disk_usage(path).free,"locked":True}

def inside(parent, *parts):
    parent=Path(parent).resolve()
    p=parent.joinpath(*parts)
    if not p.resolve().is_relative_to(parent):raise RuntimeError("Path leaves managed root")
    return p

def asset_path(category, filename):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",category):raise RuntimeError("Invalid model category")
    if not filename or Path(filename).name!=filename or filename in (".","..") or "/" in filename or "\\" in filename:raise RuntimeError("Invalid model filename")
    return inside(root(),category,filename)

def valid_settings(body):
    if not root():return
    if body.get("models_dir"):select_models(body["models_dir"])
    if body.get("spill_dir"):select_spill(body["spill_dir"])
    if body.get("mcp_lan_enabled") or body.get("comfyui_fallback") or body.get("auto_check_update"):raise RuntimeError("Managed deployment controls these settings")
    if body.get("gpu_device",0) not in (None,0):raise RuntimeError("Only the configured Thor GPU is available")
    if body.get("vram_budget_custom_gb") is not None and body.get("vram_budget_mode","custom")=="custom":features.budget(body["vram_budget_custom_gb"])

# Unknown future routes are denied in managed mode until explicitly audited.
READ={"/","/api/status","/api/task","/api/logs/full","/api/logs/stream","/api/prompts","/api/recipes","/api/gallery","/api/queue","/api/history","/api/update/status","/api/update/check","/api/mcp/status","/openapi.json","/docs","/redoc","/favicon.ico"}
POST={"/api/gallery/delete","/api/setup-comfyui","/api/setup-newbie","/api/pick-folder","/api/preview-cmd","/api/task/cancel","/api/prompts/temp","/api/prompts/saved","/api/recipes","/api/recipes/parse-comfy","/api/settings","/api/fix-cublas","/api/fix-ffmpeg","/api/fix-all-env","/api/download-models","/api/download-bundle","/api/upload","/api/generate/image","/api/generate/video","/api/generate/swap","/api/extract-last-frame","/api/queue/pause","/api/queue/clear","/api/history/delete-many","/api/history/clear","/api/llm/test","/api/llm/models","/api/analyze-media","/api/ai-write-prompt","/api/polish-prompt"}
def route_allowed(method,path):
    if method in ("GET","HEAD"):
        if path in ("/api/thor/features","/api/thor/models","/api/thor/model-info","/api/thor/features.js","/api/thor/trash","/api/thor/compatibility"):return True
        return path in READ or path.startswith(("/static/","/outputs/")) or bool(re.fullmatch(r"/api/history/[^/]+",path))
    if method=="POST":
        if path in ("/api/thor/features","/api/thor/model-trash","/api/thor/model-restore","/api/thor/model-purge","/api/open-folder","/api/storyboard/concat"):return True
        if path=="/api/update/prepare":return True
        if path in ("/api/refmod","/api/refmods/delete"):return os.environ.get("THOR_ENABLE_REFMOD")=="1"
        if path in ("/api/update/skip","/api/update/ack-result"):return True
        if path in ("/api/quantize","/api/quantize-int4"):return os.environ.get("THOR_ENABLE_QUANTIZE")=="1"
        if path=="/api/generate/upscale":return os.environ.get("THOR_ENABLE_UPSCALE")=="1"
        return path in POST or bool(re.fullmatch(r"/api/(queue/[^/]+/reorder|history/[^/]+/rerun)",path))
    if method=="DELETE":
        if re.fullmatch(r"/api/refmods/[^/]+",path):return os.environ.get("THOR_ENABLE_REFMOD")=="1"
        return bool(re.fullmatch(r"/api/(prompts/(temp|saved)/[^/]+|recipes/[^/]+|queue/[^/]+|history/[^/]+)",path))
    return False

def release_pin(root_dir,component):
    pins=Path(root_dir)/"release-pins.json"
    if pins.is_symlink() or not pins.is_file():
        raise RuntimeError("Installed source identity unavailable")
    if os.name=="posix" and (pins.stat().st_uid!=0 or pins.stat().st_mode&0o022):
        raise RuntimeError("Untrusted installed source identity")
    value=json.loads(pins.read_bytes()).get(component)
    if not isinstance(value,str) or not re.fullmatch(r"[0-9a-f]{40}",value):
        raise RuntimeError("Invalid installed source identity")
    return value

def verify_forward_release(current,candidate,compare):
    if not all(isinstance(x,str) and re.fullmatch(r"[0-9a-f]{40}",x) for x in (current,candidate)):
        raise RuntimeError("Invalid source identity")
    if candidate==current:
        raise RuntimeError("Official source is already installed")
    if compare.get("status")!="ahead" or compare.get("behind_by")!=0 or compare.get("ahead_by",0)<=0 or (compare.get("merge_base_commit") or {}).get("sha")!=current:
        raise RuntimeError("Release is older, divergent, or forward ancestry is unproven")
    return True

def foundation():
    r=Path(os.environ["THOR_STUDIO_FOUNDATION"])
    m=json.loads((r/"foundation-manifest.json").read_text())
    for rel in ("cuda13/toolkit/bin/nvcc","cuda13/toolkit/lib/libcudart.so.13","cuda13/cublas/lib/libcublas.so.13"):
        if not (r/rel).is_file():raise RuntimeError("Shared foundation missing: "+rel)
    return m

def preflight_models(ids,scan,gpu_cc):
    from fastapi import HTTPException
    catalog={x["id"]:x for x in scan["catalog"]}
    need=0
    for mid in set(ids):
        item=catalog.get(mid)
        if not item:raise HTTPException(400,"未知模型："+mid)
        if item["installed"]:continue
        if gpu_cc==110 and item["category"]=="diffusion_models" and item.get("precision")=="nvfp4":
            raise HTTPException(400,"SM110a 未启用 NVFP4 DiT")
        if not any(item.get(k) for k in ("hf_repo","ms_repo")):
            raise HTTPException(400,"该模型需手动安装："+item["filename"])
        need+=int(float(item.get("size_gb",0))*1024**3)
    free=shutil.disk_usage(root()).free
    if need and free<need+4*1024**3:raise HTTPException(409,f"模型盘空间不足：预计需 {need/1024**3:.1f} GiB + 4 GiB 保留，实际可用 {free/1024**3:.1f} GiB")
    return {"estimated_bytes":need,"free_bytes":free}

def function_support(scan,doc):
    caps=doc.get("hardware_capabilities") or {}
    t=doc.get("tela_caps") or {}
    def item(engine,ready,route=None):
        enabled=not root() or not route or route_allowed("POST",route)
        return dict(engine_declared=bool(engine),models_present=bool(ready),managed_enabled=enabled)
    return {"native_doctor_verified":bool(caps.get("native_report_verified")),
            "video":item(doc.get("cc_supported"),scan.get("ready_for_video")),
            "image_native":item(doc.get("cc_supported"),scan.get("has_h3_image_dit")),
            "image_fallback":item(doc.get("cc_supported"),scan.get("ready_for_image")),
            "ref2va":item(doc.get("cc_supported"),any(x.get("role")=="ref2va" for x in scan.get("available_dit",[]))),
            "viggle_swap":item(t.get("viggle_remake"),scan.get("has_viggle_remake_swap")),
            "viggle_edit":item(t.get("viggle_remake"),scan.get("has_viggle_remake_edit")),
            "upscale":item(t.get("upscaler"),scan.get("ready_for_upscale"),"/api/generate/upscale"),
            "refmod":item(t.get("refmod"),bool(scan.get("available_refmods")),"/api/refmod"),
            "quantize":item(t.get("text_4bit"),False,"/api/quantize"),
            "feature_flags_source":"Tela version/CLI flags; not a successful generation test"}

def install_ms(repo,filename,stage):
    import requests
    from urllib.parse import quote
    stage=Path(stage).resolve()
    if not stage.is_relative_to(root()/".studio-download"):raise RuntimeError("Invalid staging directory")
    base="https://modelscope.cn/api/v1/models/"+quote(repo,safe="/")+"/repo"
    rev="master"
    r=requests.get(base+"/files",params={"Revision":rev,"Recursive":"True"},timeout=(10,30));r.raise_for_status()
    m=next((x for x in r.json()["Data"]["Files"] if x.get("Path")==filename),None)
    if not m:raise RuntimeError("ModelScope catalog entry missing")
    size=int(m.get("Size",0));expected=str(m.get("Sha256","")).lower()
    if not re.fullmatch(r"[0-9a-f]{64}",expected) or size<=0:raise RuntimeError("Authoritative size/hash unavailable")
    final=inside(stage,filename);final.parent.mkdir(parents=True,exist_ok=True)
    partial=final.with_name(final.name+".partial");meta=partial.with_name(partial.name+".json")
    identity=dict(repo=repo,filename=filename,revision=rev,sha256=expected,bytes=size,source="modelscope")
    if final.is_file():
        with final.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
        if final.stat().st_size!=size or actual!=expected:raise RuntimeError("Existing staged file differs")
        (stage/"verified.json").write_text(json.dumps(identity));return
    if partial.exists() and (not meta.is_file() or json.loads(meta.read_text())!=identity):raise RuntimeError("Existing partial belongs to another identity; preserved")
    meta.write_text(json.dumps(identity))
    offset=partial.stat().st_size if partial.exists() else 0
    if offset>size:raise RuntimeError("Partial exceeds authoritative size")
    if shutil.disk_usage(stage).free<size-offset+4*1024**3:raise RuntimeError("Insufficient storage reserve")
    if offset<size:
        headers={"Range":f"bytes={offset}-"} if offset else {}
        with requests.get(base,params={"Revision":rev,"FilePath":filename},headers=headers,stream=True,timeout=(15,90)) as response:
            response.raise_for_status()
            if offset and not response.headers.get("Content-Range","").startswith(f"bytes {offset}-"):raise RuntimeError("Range resume not confirmed")
            with partial.open("ab" if offset else "wb") as out:
                for chunk in response.iter_content(1024**2):
                    if chunk:out.write(chunk)
                    if out.tell()>size:raise RuntimeError("Download exceeds authoritative size")
    with partial.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
    if actual!=expected or partial.stat().st_size!=size:raise RuntimeError("ModelScope hash/size mismatch; not activated")
    os.replace(partial,final);meta.unlink(missing_ok=True)
    (stage/"verified.json").write_text(json.dumps(identity))
    print("Verified ModelScope",expected,flush=True)

def install(repo, filename, stage):
    from thor_studio.download_policy import verified_download
    stage=Path(stage).resolve()
    if not stage.is_relative_to(root()/".studio-download"):raise RuntimeError("Invalid staging directory")
    verified_download(repo,filename,stage,features.hf_endpoint())

def download_models(model_ids, models_dir, gpu_cc, *, tasks, find_tool, model_catalog, scan_models, tela_version, validate_model, program_root):
    foundation()
    if not (find_tool("ffmpeg") and find_tool("ffprobe")):
        raise RuntimeError("Managed FFmpeg/ffprobe must be available")
    models_dir = check_root(models_dir).resolve()
    catalog = {m["id"]: m for m in model_catalog}
    scan=scan_models(models_dir,gpu_cc=gpu_cc,tela_version=tela_version())
    preflight_models(model_ids,scan,gpu_cc)
    installed={m["id"]:m for m in scan["catalog"] if m["installed"]}
    completed = []
    for mid in model_ids:
        if tasks.cancel_flag: raise RuntimeError("Download cancelled; no partial weight activated")
        item = catalog[mid]
        if mid in installed:
            completed.append(installed[mid]["matched_file"])
            tasks.log("复用已扫描兼容权重: "+installed[mid]["abs_path"])
            continue
        category = item["category"]
        target = asset_path(category,item["filename"])
        folder = target.parent
        folder.mkdir(parents=True, exist_ok=True)
        names = [target] + [asset_path(category,n) for n in item.get("alt_filenames", [])]
        if gpu_cc == 110 and mid == "qwen3vl_nvfp4_awq": names = names[1:]
        if gpu_cc == 110 and category == "diffusion_models" and item.get("precision") == "nvfp4":
            raise RuntimeError("NVFP4 DiT is not enabled for this hardware")
        existing = next((p for p in names if validate_model(p, category, gpu_cc=gpu_cc, item=item)), None)
        if existing:
            tasks.log("复用现有权重: "+str(existing));completed.append(existing.name);continue
        if gpu_cc == 110 and mid == "qwen3vl_nvfp4_awq":
            raise RuntimeError("Restore the verified non-AWQ encoder from your asset store")
        if target.exists() or target.is_symlink():raise RuntimeError("Existing invalid model preserved: "+str(target))
        sources=[]
        if item.get("ms_repo") and item.get("ms_path"):sources.append(("download-ms",item["ms_repo"],item["ms_path"],"modelscope"))
        if item.get("hf_repo") and item.get("hf_path"):sources.append(("download",item["hf_repo"],item["hf_path"],"hf"))
        candidate=None
        for mode,repo,filename,source in sources:
            if tasks.cancel_flag:break
            tmp=inside(models_dir,".studio-download",mid,source)
            tmp.mkdir(parents=True,exist_ok=True)
            rc=tasks.run_cmd([sys.executable,"-u","-m","thor_studio.managed",mode,repo,filename,str(tmp)],cwd=program_root,env={"HF_HUB_DISABLE_XET":"1","HF_HUB_DISABLE_IMPLICIT_TOKEN":"1","HF_HUB_ETAG_TIMEOUT":"12","HF_HUB_DOWNLOAD_TIMEOUT":"60"})
            test=inside(tmp,filename)
            if not rc and not tasks.cancel_flag and validate_model(test,category,gpu_cc=gpu_cc,item=item):
                candidate=test;break
        if candidate is None:
            raise RuntimeError("下载未激活；可续传，或手动放入原生模型目录后重新扫描")
        receipt = json.loads((tmp/"verified.json").read_text())
        os.link(candidate,target)  # atomic, no overwrite
        candidate.unlink()
        recdir = inside(models_dir,".studio-receipts")
        recdir.mkdir(exist_ok=True)
        (recdir/(mid+".json")).write_text(json.dumps({**receipt,"installed":str(target)},ensure_ascii=False,indent=2))
        completed.append(target.name)
        tasks.log("已校验并启用: "+str(target))
    return {"ok":True,"completed":completed}

def origin_allowed(headers, peer, proxy_peers, proxy_origins=()):
    from urllib.parse import urlsplit
    origin=headers.get("origin")
    site=headers.get("sec-fetch-site","").lower()
    # Browser-controlled Fetch Metadata is an additional CSRF boundary.
    if site=="cross-site":return False
    if not origin:return True
    try:
        o=urlsplit(origin)
        if o.scheme not in ("http","https") or not o.hostname or o.username or o.password or o.path or o.query or o.fragment:return False
        host=headers.get("host","").lower()
        if o.netloc.lower()==host:return True
        if peer not in proxy_peers:return False
        if origin.lower() in proxy_origins:return site in ("","same-origin")
        # The NAS rewrites Host. Only a browser-marked same-origin request
        # from an explicitly configured proxy can use this compatibility path.
        # Do not trust client-supplied X-Forwarded-Host as proof of origin.
        return site=="same-origin"
    except (ValueError,TypeError):return False

def protect(app):
    if not root():return
    from starlette.responses import JSONResponse
    from urllib.parse import urlsplit
    peers={ipaddress.ip_address(x.strip()) for x in os.environ.get("THOR_STUDIO_PEERS","127.0.0.1").split(",")}
    proxy_peers={ipaddress.ip_address(x.strip()) for x in os.environ.get("THOR_STUDIO_PROXY_PEERS","").split(",") if x.strip()}
    proxy_origins={x.strip().lower() for x in os.environ.get("THOR_STUDIO_PROXY_ORIGINS","").split(",") if x.strip()}
    @app.middleware("http")
    async def managed_boundary(request,call_next):
        try: peer=ipaddress.ip_address(request.client.host)
        except Exception: return JSONResponse({"detail":"Unknown peer"},403)
        if peer not in peers:return JSONResponse({"detail":"Private Studio access only"},403)
        path=request.url.path
        if request.method not in ("GET","HEAD","OPTIONS"):
            if not origin_allowed(request.headers,peer,proxy_peers,proxy_origins):
                import logging
                def authority(value):
                    try:return (urlsplit(value).hostname or "")[:200]
                    except ValueError:return ""
                logging.getLogger("uvicorn.error").warning("Studio origin rejected: peer=%s origin_host=%s host=%s fetch_site=%s",peer,authority(request.headers.get("origin","")),authority("//"+request.headers.get("host","")),request.headers.get("sec-fetch-site","")[:30])
                return JSONResponse({"detail":"Origin mismatch"},403)
        if not route_allowed(request.method,path):
            return JSONResponse({"detail":"Managed Thor deployment: use the guarded maintenance entry, or enable a validated capability."},409)
        if path=="/api/update/prepare" and request.method=="POST" and os.environ.get("THOR_STUDIO_UPDATE_STAGE"):
            try:
                body=await request.json()
                if body.get("component","studio")=="studio":
                    from studio import app as upstream
                    from thor_studio.update_entry import prepare
                    if upstream.TASKS.running or upstream.QUEUE_CTRL.is_any_busy() or upstream.QUEUE_CTRL.snapshot().get("pending_count",0):
                        return JSONResponse({"detail":"Wait until tasks and queue are idle"},409)
                    upstream.TASKS.start_task("update","Prepare official Studio candidate",prepare,upstream)
                    return JSONResponse({"ok":True,"candidate_only":True})
            except (ValueError,TypeError):return JSONResponse({"detail":"Invalid update request"},400)
        if path=="/api/refmod" and request.method=="POST":
            try:
                body=await request.json()
                for raw in [*(body.get("ref_items") or []),body.get("mask_path")]:
                    if not raw:continue
                    from studio.app import _ensure_upload_path
                    _ensure_upload_path(raw)
            except Exception:return JSONResponse({"detail":"Select media within this Studio output/upload library"},400)
        if path.startswith("/api/refmods/") and request.method in ("POST","DELETE"):
            from studio import app as upstream
            if upstream.TASKS.running or upstream.QUEUE_CTRL.is_any_busy() or upstream.QUEUE_CTRL.snapshot().get("pending_count",0):
                return JSONResponse({"detail":"Wait until generation and queue are idle"},409)
            p=root()/"refmods"
            if p.is_symlink() or p.resolve()!=p:
                return JSONResponse({"detail":"Unsafe RefMod library"},400)
        # Validate settings before the upstream handler can mkdir or persist anything.
        # Endpoint-level validation is also used by direct function calls.
        return await call_next(request)

async def serve():
    import uvicorn
    features.activate_output()
    from studio import app as upstream
    app=upstream.app
    features.register(app,upstream,sys.modules[__name__])
    protect(app)
    socks=[]
    try:
        for host in os.environ.get("THOR_STUDIO_BIND","127.0.0.1").split(","):
            s=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind((host.strip(),int(os.environ.get("THOR_STUDIO_PORT","8902"))))
            s.listen(128);s.setblocking(False);socks.append(s)
        await uvicorn.Server(uvicorn.Config(app,proxy_headers=False,workers=1)).serve(sockets=socks)
    finally:
        for s in socks:s.close()

if __name__=="__main__":
    if len(sys.argv)==5 and sys.argv[1]=="download-ms":install_ms(*sys.argv[2:])
    elif len(sys.argv)==5 and sys.argv[1]=="download":install(*sys.argv[2:])
    else:asyncio.run(serve())
