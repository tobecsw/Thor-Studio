"""Thor runtime integration; installed outside pristine Studio source."""
import functools,inspect,os
from pathlib import Path
from thor_studio import managed as m
from thor_studio.capabilities import capabilities,record_native_report,thor_text_nvfp4,supports_text_checkpoint,supports_text_quant
def wrap(mod,name,handler):
    original=getattr(mod,name)
    @functools.wraps(original)
    def call(*a,**k):return handler(original,*a,**k)
    setattr(mod,name,call)
    return call
def install_registry(reg):
    def encoder(fn,p,gpu_cc=0,*,allow_ampere_nvfp4=False):
        p=Path(p)
        if gpu_cc!=110:return fn(p,gpu_cc,allow_ampere_nvfp4=allow_ampere_nvfp4)
        # Do not claim SM120 support globally. Reuse upstream header inspection,
        # then restrict NVFP4 to the real validated physical encoder.
        real=p.resolve()
        result=fn(real,gpu_cc,allow_ampere_nvfp4=True)
        if result.get("precision") in ("nvfp4","nvfp4_awq"):
            if not supports_text_checkpoint(gpu_cc,result["precision"],real.name):
                result.update(valid=False,reason="Thor: encoder not validated for SM110a")
        return result
    wrap(reg,"inspect_text_encoder_header",encoder)
    def bundle(fn,precision,playstyles,gpu_cc=0):
        if gpu_cc!=110:return fn(precision,playstyles,gpu_cc)
        ids=fn("int8" if precision not in ("int4","int8") else precision,playstyles,gpu_cc)
        if thor_text_nvfp4(gpu_cc):
            ids=["qwen3vl_nvfp4_awq" if i in ("qwen3vl_int4","qwen3vl_int8") else i for i in ids]
        if "image" not in playstyles:ids=[i for i in ids if i!="image_vae_2d"]
        return list(dict.fromkeys(ids))
    wrap(reg,"build_bundle_model_ids",bundle)
    def scan(fn,models_dir,gpu_cc=0,extra_roots=None,*,tela_version=""):
        if m.root():
            extra_roots=[m.select_models(p) for p in (extra_roots or [])]
        r=fn(models_dir,gpu_cc,extra_roots=extra_roots,tela_version=tela_version)
        if gpu_cc!=110:return r
        for c in r.get("catalog",[]):
            p=c.get("abs_path")
            if p:
                q=Path(p);c.update(resolved_file=q.resolve().name,alias=q.is_symlink(),validation="header_checked")
            if c["id"]=="qwen3vl_nvfp4_awq" and thor_text_nvfp4(gpu_cc):
                c.update(name="Thor Qwen3-VL 32B NVFP4 (non-AWQ)",filename="qwen3vl_32b_minimax_h3_nvfp4.safetensors",ms_repo=None,hf_repo=None,ms_path=None,hf_path=None)
        r.get("available_dit",[]).sort(key=lambda d:({"ref2va":0,"fl2va":1,"remake_swap":2,"remake_edit":3,"general":4,"image":5}.get(d["role"],9),{"int8":0,"int4":1,"bf16":2,"nvfp4":9}.get(d["precision"],9),d["filename"].lower()))
        for t in r.get("available_text_encoders",[]):
            q=Path(t.get("abs_path") or Path(models_dir)/"text_encoders"/t["filename"])
            t.update(resolved_file=q.resolve().name,alias=q.is_symlink())
        r.get("available_text_encoders",[]).sort(key=lambda t:{"nvfp4":0,"w4a8":1,"int8":2,"nvfp4_awq":9}.get(t.get("precision"),8))
        return r
    wrap(reg,"scan_models_directory",scan)
def install_x99_llm(a):
    """Opt-in managed-node adapter: exact private LAN API; no credential or auto-load."""
    from fastapi import HTTPException
    from studio.services import comfy_llm as llm
    from studio.routes import generation_routes as generation
    import requests
    import json
    # Disabled by default. A deployment operator, not a browser request,
    # explicitly identifies the single trusted private IPv4 X99 endpoint.
    base=os.environ.get("THOR_X99_LLM_BASE","").strip().rstrip("/")
    if not base:return
    from urllib.parse import urlsplit
    import ipaddress
    parsed=urlsplit(base)
    try:
        valid=(parsed.scheme=="http" and parsed.path=="/v1" and parsed.port==8080
               and not (parsed.username or parsed.password or parsed.query or parsed.fragment)
               and any(ipaddress.IPv4Address(parsed.hostname) in ipaddress.IPv4Network(net)
                       for net in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
               and base==f"http://{parsed.hostname}:8080/v1")
    except (ValueError,TypeError):valid=False
    if not valid:raise RuntimeError("Invalid configured private X99 API")
    alias="local-resident"
    def exact(raw):return str(raw or "").strip().rstrip("/")==base
    def is_api(req,cfg):return llm.normalize_llm_provider(req.llm_provider or cfg.get("llm_provider"))=="api"
    def configured(fn,cfg):
        if llm.normalize_llm_provider(cfg.get("llm_provider"))=="api" and exact(cfg.get("llm_api_base")):return True
        return fn(cfg)
    def private_get(s,path):
        return s.get(base+path,headers={"Content-Type":"application/json"},timeout=5,allow_redirects=False)
    def identify_models(req):
        cfg=a.load_config()
        if not (is_api(req,cfg) and exact(req.llm_api_base or cfg.get("llm_api_base"))):
            return original_models(req)
        try:
            with requests.Session() as s:
                s.trust_env=False
                r=private_get(s,"/models")
                if r.status_code!=200:raise HTTPException(502,"X99 model list returned "+str(r.status_code))
                data=r.json().get("data")
                if not isinstance(data,list):raise ValueError("Invalid model list")
                ids=sorted({str(x["id"]).strip() for x in data if isinstance(x,dict) and isinstance(x.get("id"),str) and x["id"].strip()})
                detail=private_get(s,"/models/"+alias)
                if detail.status_code==200:
                    d=detail.json()
                    if d.get("id")==alias and d.get("resident_only") is True and d.get("listed") is False:
                        ids=[alias]+[i for i in ids if i!=alias]
                return {"ok":True,"models":ids[:300]}
        except HTTPException:raise
        except (requests.RequestException,ValueError,TypeError,AttributeError) as e:
            raise HTTPException(502,"X99 model list unavailable: "+type(e).__name__) from e
    def response_error(message):
        r=requests.Response();r.status_code=400;r._content=json.dumps({"error":{"message":message}}).encode();r.encoding="utf-8"
        return r
    def guarded_completion(fn,url,*,headers,payload,timeout):
        if url!=base+"/chat/completions":return fn(url,headers=headers,payload=payload,timeout=timeout)
        # No external provider credential, cookies, netrc, proxy or redirects.
        # Explicit canonical names cannot switch weights; the hidden alias
        # already enforces resident-only at the gateway and rejects the header.
        model=payload.get("model")
        if not isinstance(model,str) or not model.strip():
            return response_error("Select an X99 model or local-resident")
        for msg in payload.get("messages",[]):
            content=msg.get("content") if isinstance(msg,dict) else None
            if isinstance(content,list) and any(not isinstance(part,dict) or part.get("type")!="text" for part in content):
                return response_error("X99 resident local models are text-only; use a vision-capable provider for image/video analysis")
        safe_headers={"Content-Type":"application/json"}
        if model!=alias:safe_headers["X-X99-Resident-Only"]="1"
        with requests.Session() as s:
            s.trust_env=False
            return s.post(url,headers=safe_headers,json=payload,timeout=timeout,allow_redirects=False)
    def test(req):
        cfg=a.load_config()
        if is_api(req,cfg) and exact(req.llm_api_base or cfg.get("llm_api_base")):
            # Satisfy only the official UI preflight; this sentinel never
            # leaves the process, nor is it saved. Wire transport strips keys.
            req=req.model_copy(update={"llm_api_base":base,"llm_api_key":"thor-private-no-auth"})
        return original_test(req)
    original_models=generation.run_llm_models
    original_test=generation.run_llm_test
    wrap(a,"_llm_configured",configured)
    wrap(a,"_post_chat_completion",guarded_completion)
    llm._llm_configured=a._llm_configured
    llm._post_chat_completion=a._post_chat_completion
    generation.run_llm_models=llm.run_llm_models=identify_models
    generation.run_llm_test=llm.run_llm_test=test
    if hasattr(a,"run_llm_models"):a.run_llm_models=identify_models
    if hasattr(a,"run_llm_test"):a.run_llm_test=test

def install_app(a):
    # Persistent state stays outside the official source checkout.
    state=Path(os.environ["THOR_STUDIO_STATE"])
    for attr,name in {"CONFIG_FILE":"studio_config.json","RECIPES_FILE":"studio_recipes.json","PROMPTS_FILE":"studio_prompts.json","TASK_HISTORY_FILE":"studio_task_history.json"}.items():
        setattr(a,attr,state/name)
    def config(fn,*args,**kwargs):
        cfg=m.config(fn(*args,**kwargs))
        if "extra_models_dirs" in cfg:
            dirs=[]
            for raw in cfg["extra_models_dirs"]:
                try:dirs.append(str(m.select_models(raw)))
                except (ValueError,OSError):pass
            cfg["extra_models_dirs"]=dirs
        return cfg
    wrap(a,"load_config",config)
    wrap(a,"save_config",lambda fn,cfg:fn(m.config(cfg)))
    install_x99_llm(a)
    def annotate(g):
        cc=int(g.get("gpu_cc") or 0)
        g.update(is_blackwell=cc==110 or cc>=120,hardware_capabilities=capabilities(cc),recommended_precision=capabilities(cc)["recommended_dit_precision"])
        return g
    wrap(a,"enumerate_nvidia_gpus",lambda fn,*args,**kwargs:[annotate(x) for x in fn(*args,**kwargs)])
    def probe(fn,*args,**kwargs):
        data,raw=fn(*args,**kwargs);record_native_report(data);return data,raw
    wrap(a,"_probe_tela_doctor_json",probe)
    def doctor(fn,*args,**kwargs):
        info=annotate(fn(*args,**kwargs))
        if info.get("gpu_cc")==110:info.get("tela_caps",{})["attn_fp4"]=False
        return info
    wrap(a,"run_tela_doctor",doctor)
    def memory(fn,*args,**kwargs):
        r=fn(*args,**kwargs)
        mem={x.split(":")[0]:int(x.split()[1]) for x in Path("/proc/meminfo").read_text().splitlines() if len(x.split())>1 and x.split()[1].isdigit()}
        r.update(ram_avail_gb=round(mem["MemAvailable"]/1048576,1),commit_total_gb=round(mem["CommitLimit"]/1048576,2),commit_avail_gb=round(max(0,mem["CommitLimit"]-mem["Committed_AS"])/1048576,2),pagefile_gb=round(mem.get("SwapTotal",0)/1048576,2),huge_pool_gib=round(mem.get("HugePages_Total",0)*mem.get("Hugepagesize",0)/1048576,2),huge_free_gib=round(mem.get("HugePages_Free",0)*mem.get("Hugepagesize",0)/1048576,2))
        return r
    wrap(a,"get_host_memory_info",memory)
    def presets(fn,*args,**kwargs):
        result=fn(*args,**kwargs)
        return m.features.presets(result,result["vram_total_gb"],a._format_vram_budget_gb)
    wrap(a,"compute_vram_budget_presets",presets)
    def audit(fn,extra_tokens,gpu_cc,tela_version=""):
        out=fn(extra_tokens,gpu_cc,tela_version)
        forbidden={"--models","--model-dir","--spill-dir","--ram-budget","--vram-budget","--preload-codecs","--device","--gpu","--output","-o","--checkpoint","--text-encoder","--video-vae","--audio-vae","--upscaler","--plato-key","--input","-i","--ref","--mask","--preset"}
        if any(x.lower().split("=",1)[0] in forbidden or x.startswith("@") for x in extra_tokens):
            out.append({"id":"managed_cli_boundary","layer":"L0","severity":"error","hard":True,"message":"Use native typed fields for protected paths and budgets"})
        return out
    wrap(a,"_audit_extra_cli_args",audit)
    def validate(fn,*args,**kwargs):
        conflicts,knots=fn(*args,**kwargs)
        if kwargs.get("gpu_cc")==110 and kwargs.get("text_quant")=="nvfp4" and supports_text_quant(110,"nvfp4"):
            conflicts=[x for x in conflicts if x["id"]!="text_nvfp4_requires_blackwell"]
        return conflicts,knots
    wrap(a,"_validate_l0_l2_l3_common",validate)
    def download(fn,model_ids,models_dir,gpu_cc=0,download_source="auto"):
        if download_source not in ("",None,"auto"):raise RuntimeError("Explicit download source needs separate managed-route validation")
        from studio import model_registry as reg
        def valid(p,category,gpu_cc=0,item=None):
            if not p.is_file() or p.stat().st_size<5*1024*1024:return False
            if item and item.get("role")=="upscaler":
                x=reg.inspect_upscaler_header(p);return x.get("valid") and x.get("family")==item.get("upscaler_family")
            if item and item.get("upscaler_family"):
                x=reg.inspect_upscaler_vae_header(p);return x.get("valid") and x.get("family")==item.get("upscaler_family")
            if category=="diffusion_models":return reg.inspect_safetensors_header(p,gpu_cc=gpu_cc).get("is_tela_compatible")
            return a._is_valid_downloaded_model(p,category,gpu_cc=gpu_cc)
        return m.download_models(model_ids,models_dir,gpu_cc,tasks=a.TASKS,find_tool=a.find_tool,model_catalog=a.MODEL_CATALOG,scan_models=a.scan_models_directory,tela_version=a.get_tela_version,validate_model=valid,program_root=a.ROOT_DIR)
    wrap(a,"_worker_download_models",download)
    def fix(fn,*args,**kwargs):
        m.foundation()
        if not(a.find_tool("ffmpeg") and a.find_tool("ffprobe")):raise RuntimeError("Managed FFmpeg missing")
        return {"ok":True}
    wrap(a,"_worker_fix_cublas",fix);wrap(a,"_worker_fix_ffmpeg",fix)
    def streaming(fn,*args,**kwargs):
        if kwargs.get("vram_budget_mode")=="high" and m.root():
            b=inspect.signature(fn).bind(*args,**kwargs);b.apply_defaults()
            p=a.compute_vram_budget_presets(b.arguments["vram_total_gb"],b.arguments["vram_free_gb"],tela_version=b.arguments["tela_version"])
            return p["high_flag"],float(p["high_gb"]),False,"high"
        return fn(*args,**kwargs)
    wrap(a,"_compute_streaming_budget",streaming)
    def evaluate(fn,*args,**kwargs):
        if not (m.root() and capabilities(110)["native_report_verified"]):return fn(*args,**kwargs)
        real=kwargs.get("commit_avail_gb",0)
        # Native planner uses zero as the explicit unknown/no-WDDM-constraint sentinel.
        out=fn(*args,**dict(kwargs,commit_avail_gb=0))
        out["commit_avail_gb"]=real
        return out
    wrap(a,"evaluate_vram_and_window",evaluate)
    def mcp(fn,cfg=None):
        result=fn(m.config(cfg) if cfg is not None else None)
        result.pop("token",None)
        return result
    wrap(a,"_build_mcp_status",mcp)


def check_native_integrity(a):
    verify=getattr(a,"verify_studio_integrity",None)
    if verify is not None:
        for line in a.format_anti_resale_banner_lines():print(line,flush=True)
        report=verify(trigger="startup")
        if not report.get("ok"):raise RuntimeError("Official Studio integrity verification failed")
    return True

def before_import():
    from studio import task_queue as q
    original=q.TaskHistoryStore.__init__
    @functools.wraps(original)
    def init(self,history_file,*args,**kwargs):
        if Path(history_file).name=="studio_task_history.json":
            history_file=Path(os.environ["THOR_STUDIO_STATE"])/"studio_task_history.json"
        original(self,history_file,*args,**kwargs)
    q.TaskHistoryStore.__init__=init
    from studio import model_registry
    install_registry(model_registry)

def install_routes(a):
    from fastapi import HTTPException,Request
    from fastapi.responses import HTMLResponse,JSONResponse
    from fastapi.routing import APIRoute
    from fastapi.dependencies.utils import get_dependant
    from fastapi.routing import request_response
    import json
    def replace(path,method,fn):
        # Native FastAPI releases may copy included routes or retain their APIRouter.
        owners=[a.app.router]
        matches=[(o,r) for o in owners for r in o.routes if isinstance(r,APIRoute) and r.path==path and method in r.methods]
        if not matches:
            owners=[getattr(a,k,None) for k in ("workspace_router","generation_router","system_ops_router")]
            matches=[(o,r) for o in owners if o is not None for r in o.routes if isinstance(r,APIRoute) and r.path==path and method in r.methods]
        if len(matches)!=1:raise RuntimeError("Unknown native route contract: "+method+" "+path)
        owner,r=matches[0]
        if set(r.methods)!={method}:raise RuntimeError("Unexpected native route methods: "+path)
        idx=owner.routes.index(r)
        owner.add_api_route(path,fn,methods=[method],name=r.name,include_in_schema=r.include_in_schema,dependencies=r.dependencies,tags=r.tags,status_code=r.status_code)
        owner.routes[idx]=owner.routes.pop()
        a.app.openapi_schema=None
    def idle():
        if a.TASKS.running or a.QUEUE_CTRL.is_any_busy() or a.QUEUE_CTRL.snapshot().get("pending_count",0):raise HTTPException(409,"Wait until tasks and queue are idle")
    def boundary(fn):
        @functools.wraps(fn)
        def f(req):
            try:
                b=req.model_dump(exclude_none=True)
                m.valid_settings(b)
                for x in b.get("extra_models_dirs",[]) or []:m.select_models(x)
                if b.get("models_dir") or b.get("spill_dir") or "extra_models_dirs" in b:idle()
            except (ValueError,RuntimeError,OSError,TypeError) as e:raise HTTPException(400,str(e))
            return fn(req)
        return f
    replace("/api/settings","POST",boundary(a.api_save_settings))
    def folder(request:Request,selection:dict|None=None):
        return m.browse_directory(selection) if selection and selection.get("browse") else {"path":str(m.root())}
    replace("/api/pick-folder","POST",folder)
    def setup(req:a.ComfySetupReq):
        idle()
        try:models=m.select_models(a._resolve_comfy_models_dir(req.path))
        except (OSError,ValueError) as e:raise HTTPException(400,str(e))
        doc=a.run_tela_doctor(str(models))
        scan=a.scan_models_directory(models,gpu_cc=doc.get("gpu_cc",0),tela_version=str(doc.get("tela_version") or ""))
        cfg=a.load_config();cfg["models_dir"]=str(models);a.set_persistent_env_models(str(models));a.save_config(cfg);a._invalidate_gpu_caches()
        return {"ok":True,"models_dir":str(models),"linked_count":0,"linked_files":[],"scan":scan}
    replace("/api/setup-comfyui","POST",setup)
    def newbie(req:a.NewbieSetupReq):
        idle()
        try:m.check_root(req.path.strip().strip('"'))
        except (ValueError,RuntimeError,OSError) as e:raise HTTPException(400,str(e))
        return a.api_setup_newbie(req)
    replace("/api/setup-newbie","POST",newbie)
    def bundle(req:a.DownloadBundleReq):
        idle()
        try:m.check_root(req.path.strip().strip('"') or str(m.root()))
        except (ValueError,RuntimeError,OSError) as e:raise HTTPException(400,str(e))
        return a.api_download_bundle(req)
    replace("/api/download-bundle","POST",bundle)
    def downloads(req:a.DownloadReq):
        idle()
        doc=a.run_tela_doctor(str(m.root()))
        m.preflight_models(req.model_ids,a.scan_models_directory(m.root(),gpu_cc=doc.get("gpu_cc",0),tela_version=str(doc.get("tela_version") or "")),doc.get("gpu_cc",0))
        return a.api_download_models(req)
    replace("/api/download-models","POST",downloads)
    def delete(req:a.DeleteGalleryReq):
        idle()
        folder={"video":"videos","image":"images","swap":"swaps","upscale":"upscales"}.get(req.kind)
        if not folder:raise HTTPException(400,"Invalid kind")
        base=Path(os.environ["THOR_OUTPUT_ROOT"]).resolve()/folder
        q=base/(req.rel or req.name or "")
        if not q.is_relative_to(base) or q.resolve()!=q or q.is_symlink():raise HTTPException(400,"Unsafe output")
        return a.api_gallery_delete(req)
    replace("/api/gallery/delete","POST",delete)
    def status():
        r=a.api_status();env=r["env"];doc=env["doctor"]
        root=m.root();usage=__import__("shutil").disk_usage(root)
        env.update(host_memory=a.get_host_memory_info(),model_path_locked=True,model_reserve_bytes=4*1024**3,function_support=m.function_support(r["models"],doc),drives=[{"drive":str(root),"default_dir":str(root),"free_gb":round(usage.free/1024**3,1),"free_bytes":usage.free,"total_gb":round(usage.total/1024**3,1),"locked":True}])
        return r
    replace("/api/status","GET",status)
    def check_prepared(result):
        if not result.get("ready_to_restart"):return result
        import json,subprocess,sys,tempfile,shutil
        paths=a.get_update_paths(a.ROOT_DIR)
        pending=json.loads(paths["pending_file"].read_bytes())
        try:
            staged=Path(pending["staging_dir"]).resolve()
            if staged!=paths["staging_dir"].resolve():raise RuntimeError("Unexpected native staging path")
            from thor_studio.dependency_gate import check_staged
            checked=check_staged(a.ROOT_DIR,staged,bool(pending.get("requirements_changed")))
            if checked:a.TASKS.log("Verified installed shared dependencies: "+json.dumps(checked))
            with tempfile.TemporaryDirectory(prefix="thor-native-check-") as td:
                d=Path(td);root=d/"source";root.mkdir()
                for name in ("studio","docs"):
                    q=a.ROOT_DIR/name
                    if q.is_dir():shutil.copytree(q,root/name)
                for q in staged.rglob("*"):
                    if q.is_file():
                        k=q.relative_to(staged);dest=root/k;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(q,dest)
                for q in (root/"studio").rglob("*.py"):compile(q.read_bytes(),str(q),"exec")
                # Native updates stage upstream source, not the existing external bridge.
                # Preserve that executable in the isolated preflight without changing upstream files.
                launcher=(a.ROOT_DIR/"bin"/"tela").resolve(strict=True)
                if not launcher.is_file() or not os.access(launcher,os.X_OK):raise RuntimeError("Existing external Tela launcher unavailable")
                (root/"bin").mkdir(exist_ok=True);shutil.copy2(launcher,root/"bin"/"tela")
                (d/"state").mkdir()
                env=os.environ.copy();env.update(THOR_STUDIO_STATE=str(d/"state"),PYTHONPATH=str(root)+os.pathsep+os.environ["PYTHONPATH"])
                code="from thor_studio import runtime_hooks as h; h.before_import(); from studio import app as a; h.install_app(a); h.install_routes(a); h.check_native_integrity(a); print(a.STUDIO_VERSION)"
                r=subprocess.run([sys.executable,"-B","-c",code],cwd=root,env=env,capture_output=True,text=True,timeout=45)
                if r.returncode:raise RuntimeError("External interface compatibility failed: "+r.stderr[-1400:])
                if r.stdout.strip().splitlines()[-1]!=str(pending["to_version"]):raise RuntimeError("Candidate version mismatch")
            a.TASKS.log("Thor external interface compatibility passed; native files unchanged by adapter")
            return result
        except Exception:
            paths["pending_file"].unlink(missing_ok=True)
            raise
    wrap(a,"_worker_prepare_studio_update",lambda fn,*args,**kwargs:check_prepared(fn(*args,**kwargs)))
    def rollback(req:a.UpdateRollbackReq):
        idle()
        try:return check_prepared(a.api_update_rollback(req))
        except (RuntimeError,ValueError,OSError) as e:raise HTTPException(400,str(e))
    replace("/api/update/rollback","POST",rollback)
    def index():
        # Compose the served document, never write or replace official HTML.
        raw=(a.STUDIO_DIR/"static/index.html").read_text(encoding="utf8")
        tag='<script src="/api/thor/extension.js"></script><script src="/api/thor/features.js" defer></script>'
        if raw.count("</body>")!=1:raise RuntimeError("Unknown native document contract")
        return HTMLResponse(raw.replace("</body>",tag+"</body>"))
    replace("/","GET",index)
    @a.app.get("/api/thor/extension.js")
    def extension():
        from fastapi.responses import FileResponse
        return FileResponse(Path(__file__).with_name("extension.js"),media_type="application/javascript")
    m.READ.add("/api/thor/extension.js")
    if hasattr(a,"api_integrity_status") and hasattr(a,"api_integrity_verify"):
        m.READ.add("/api/integrity/status")
        m.POST.add("/api/integrity/verify")
    # Additional native endpoints are enabled only after auditing their paths.
    if hasattr(a,"api_hw"):m.READ.add("/api/hw")
    if hasattr(a,"api_video_detect_cuts"):m.POST.add("/api/video/detect-cuts")
    if hasattr(a,"api_swap_watch_prompt"):m.POST.add("/api/swap/watch-prompt")
    if hasattr(a,"api_scan_model_directory"):
        def scan(req:a.ComfySetupReq):
            try:m.select_models(a._resolve_comfy_models_dir(req.path))
            except (ValueError,OSError) as e:raise HTTPException(400,str(e))
            return a.api_scan_model_directory(req)
        replace("/api/scan-model-directory","POST",scan)
        m.POST.add("/api/scan-model-directory")
    # Thor engine channel v1
    from thor_studio import engine_channel
    engine_channel.install(a,m)
