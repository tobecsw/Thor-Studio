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
    from studio.catalog import scanner
    local_names=frozenset(("qwen3vl_32b_minimax_h3_nvfp4.safetensors","qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors"))
    awq_name="qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
    legacy_id="qwen3vl_nvfp4_awq"  # Existing Thor callers used this ID for local non-AWQ; preserve it.
    official_id="qwen3vl_nvfp4_awq_official"
    def encoder(fn,p,gpu_cc=0,*,allow_ampere_nvfp4=False):
        p=Path(p)
        if gpu_cc!=110:return fn(p,gpu_cc,allow_ampere_nvfp4=allow_ampere_nvfp4)
        try:real=p.resolve(strict=True)
        except (OSError,RuntimeError):return {"valid":False,"is_h3":True,"precision":"other","reason":"Missing or broken text encoder link"}
        result=fn(real,gpu_cc,allow_ampere_nvfp4=True)
        if result.get("precision") in ("nvfp4","nvfp4_awq"):
            hdr,err=reg._read_safetensors_header(real);keys=[k for k in (hdr or {}) if k!="__metadata__"]
            # The real tested non-AWQ format lacks AWQ pre-quant scales; reject renamed AWQ, corrupt headers,
            # or an untested layout. Native doctor and upstream header both remain mandatory.
            if (not result.get("valid") or not hdr or not any("weight_scale_2" in k for k in keys)
                or any("pre_quant_scale" in k or ".qzeros" in k for k in keys)
                or not supports_text_checkpoint(gpu_cc,result["precision"],real.name)):
                result.update(valid=False,reason="Thor: NVFP4 checkpoint/layout not verified for SM110a")
        return result
    wrap(reg,"inspect_text_encoder_header",encoder)
    wrap(scanner,"inspect_text_encoder_header",encoder)
    def safe_files(fn,cat):
        # Upstream scanner stats every returned text path; a dangling symlink must not crash status.
        return [p for p in fn(cat) if p.is_file() or "qwen3" not in p.name.lower()]
    wrap(scanner,"_iter_category_safetensors",safe_files)
    def local_present(root):
        if not root or not thor_text_nvfp4(110):return False
        return any(p.name.lower() in local_names and reg.inspect_text_encoder_header(p,110,allow_ampere_nvfp4=True).get("valid")
                   for p in scanner._iter_category_safetensors(Path(root)/"text_encoders"))
    def bundle(fn,precision,playstyles,gpu_cc=0):
        if gpu_cc!=110:return fn(precision,playstyles,gpu_cc)
        ids=fn("int8" if precision not in ("int4","int8") else precision,playstyles,gpu_cc)
        if local_present(m.root()):
            ids=[legacy_id if i in ("qwen3vl_int4","qwen3vl_int8") else i for i in ids]
        # A blank install keeps the upstream official INT4/INT8 candidate, not an unofficial default.
        if "image" not in playstyles:ids=[i for i in ids if i!="image_vae_2d"]
        return list(dict.fromkeys(ids))
    wrap(reg,"build_bundle_model_ids",bundle)
    def scan(fn,models_dir,gpu_cc=0,extra_roots=None,*,tela_version=""):
        if m.root():
            extra_roots=[m.select_models(p) for p in (extra_roots or [])]
        r=fn(models_dir,gpu_cc,extra_roots=extra_roots,tela_version=tela_version)
        if gpu_cc!=110:return r
        local=[]
        for t in r.get("available_text_encoders",[]):
            q=Path(t.get("abs_path") or Path(models_dir)/"text_encoders"/t["filename"])
            real=q.resolve();t.update(resolved_file=real.name,alias=q.is_symlink())
            if t.get("precision")=="nvfp4" and real.name.lower() in local_names:
                t.update(is_official=False,source_type="user_supplied_non_awq",compatible=True,physical_id=f"{real.stat().st_dev}:{real.stat().st_ino}",
                         label=("Local third-party Heretic NVFP4 (non-AWQ)" if "heretic" in real.name.lower() else "Local supplied NVFP4 (non-AWQ)") + (" [alias]" if q.is_symlink() else ""))
                local.append(t)
            else:
                # A catalog filename describes the intended source, but is not proof of a local file's provenance.
                t.update(source_type="upstream_compatible_file",provenance_verified=False)
        for c in r.get("catalog",[]):
            p=c.get("abs_path")
            if p:
                q=Path(p);c.update(resolved_file=q.resolve().name,alias=q.is_symlink(),validation="header_checked")
            if c["id"] in ("qwen3vl_int4","qwen3vl_int8"):
                c.update(source_type="official_catalog_candidate",provenance_verified=False,
                         compatibility="native_header_checked" if c["installed"] else "official_candidate_not_installed")
        old=next(c for c in r["catalog"] if c["id"]==legacy_id)
        official=dict(old)
        official.update(id=official_id,name="Official Qwen3-VL 32B NVFP4 AWQ (SM110a not qualified)",
                        filename=awq_name,alt_filenames=[],precision="nvfp4_awq",installed=False,matched_file="",abs_path="",
                        resolved_file="",alias=False,validation="not_runtime_qualified",compatible=False,downloadable=False,
                        source_type="official_catalog_candidate",official_repo=old.get("hf_repo"),official_path=old.get("hf_path"),
                        ms_repo=None,hf_repo=None,ms_path=None,hf_path=None,has_download_cache=False)
        # Metadata/header-only check of exact official-named local/cache files; do not activate or move them.
        # Only bounded known cache layouts are searched; private paths never enter the download/source fields.
        present=[];cached=[];base=Path(models_dir) if models_dir else None
        def awq_present(p):
            try:
                if not p.is_file() or p.resolve().name.lower()!=awq_name:return False
                hdr,_=reg._read_safetensors_header(p.resolve())
                keys=[k for k in (hdr or {}) if k!="__metadata__"]
                return bool(hdr and any("weight_scale_2" in k for k in keys) and any("pre_quant_scale" in k for k in keys))
            except (OSError,RuntimeError):return False
        if base and base.is_dir():
            present=[p for p in scanner._iter_category_safetensors(base/"text_encoders") if p.name.lower()==awq_name and awq_present(p)]
            cache=base/".studio-download"
            patterns=("*"+"/"+awq_name,"*/*/"+awq_name,"*/*/text_encoders/"+awq_name)
            seen=set()
            for pattern in patterns:
                for p in cache.glob(pattern):
                    if p.is_symlink() or not awq_present(p):continue
                    st=p.stat();identity=(st.st_dev,st.st_ino)
                    if identity not in seen:seen.add(identity);cached.append(p)
        official.update(present_in_model_library=bool(present),has_download_cache=bool(cached),
                        cache_only=bool(cached and not present),cache_distinct_files=len(cached),
                        availability="present_not_qualified" if present else ("cached_not_activated" if cached else "not_installed"))
        official["name"]+=(" [present, not enabled]" if present else (" [cached, not activated]" if cached else ""))
        legacy_name="qwen3vl_32b_minimax_h3_nvfp4.safetensors"
        # Choose old exact active filename if valid; otherwise accept the direct compatible file without requiring a symlink.
        pick=next((t for t in local if Path(t["filename"]).name.lower()==legacy_name),local[0] if local else None)
        old.update(name="Local supplied Qwen3-VL 32B NVFP4 non-AWQ (legacy catalog ID)",filename=pick["filename"] if pick else legacy_name,
                   alt_filenames=sorted(local_names-{legacy_name}),precision="nvfp4",ms_repo=None,hf_repo=None,ms_path=None,hf_path=None,
                   installed=bool(pick),matched_file=pick["filename"] if pick else "",abs_path=pick["abs_path"] if pick else "",
                   resolved_file=pick["resolved_file"] if pick else "",alias=pick["alias"] if pick else False,
                   validation="native_header_checked" if pick else "missing_or_incompatible",source_type="user_supplied_non_awq",
                   physical_count=len({t["physical_id"] for t in local}),downloadable=False,compatible=bool(pick),
                   provenance_verified=False,has_download_cache=False)
        if pick and "heretic" in pick["resolved_file"].lower():old["name"]="Local third-party Heretic NVFP4 non-AWQ (legacy catalog ID)"
        r["catalog"].insert(r["catalog"].index(old)+1,official)
        if base:
            for fnm in local_names|{awq_name}:
                p=base/"text_encoders"/fnm
                if p.is_symlink() and not p.is_file():
                    r["incompatible_dit"].append({"filename":"text_encoders/"+fnm,"size_gb":0,"role":"text_encoder","precision":"other","compatible":False,"reason":"Broken text encoder link"})
        r.get("available_dit",[]).sort(key=lambda d:({"ref2va":0,"fl2va":1,"remake_swap":2,"remake_edit":3,"general":4,"image":5}.get(d["role"],9),{"int8":0,"int4":1,"bf16":2,"nvfp4":9}.get(d["precision"],9),d["filename"].lower()))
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
        # Studio supplies bounded inline JPEG/PNG/WebP reference data. No remote URLs or unknown modalities.
        import base64, binascii, io
        from PIL import Image
        images=0; total=0
        for msg in payload.get("messages",[]):
            content=msg.get("content") if isinstance(msg,dict) else None
            if not isinstance(content,list):continue
            for part in content:
                if not isinstance(part,dict):
                    return response_error("Unsupported X99 content part")
                if part.get("type")=="text":continue
                if part.get("type")!="image_url" or not isinstance(part.get("image_url"),dict):
                    return response_error("Only text and inline reference images are supported")
                raw=part["image_url"].get("url")
                if not isinstance(raw,str) or len(raw)>2796300:
                    return response_error("Reference image exceeds 2 MiB or is invalid")
                prefix,sep,encoded=raw.partition(",")
                allowed={"data:image/jpeg;base64":"JPEG","data:image/png;base64":"PNG","data:image/webp;base64":"WEBP"}
                if not sep or prefix not in allowed:
                    return response_error("Only inline JPEG/PNG/WebP reference images are supported")
                try:
                    body=base64.b64decode(encoded,validate=True)
                    with Image.open(io.BytesIO(body)) as im:
                        if im.format!=allowed[prefix] or im.width*im.height>16777216 or max(im.size)>8192 or getattr(im,"n_frames",1)!=1:
                            raise ValueError("Invalid reference image format/dimensions")
                        im.verify()
                except (ValueError,OSError,TypeError,binascii.Error,Image.DecompressionBombError):
                    return response_error("Invalid or oversized reference image")
                images+=1;total+=len(body)
                if len(body)>2097152 or total>12582912 or images>11:
                    return response_error("Reference image input exceeds safe limits")
        safe_headers={"Content-Type":"application/json"}
        with requests.Session() as s:
            s.trust_env=False
            if images:
                # Resolve alias only for this request. The gateway's canonical resident-only header
                # atomically refuses a model switch; no Pico fallback, weight load or external transport.
                try:
                    h=s.get(base[:-3]+"/health",headers=safe_headers,timeout=5,allow_redirects=False)
                    v=private_get(s,"/status")
                    registry=private_get(s,"/models")
                    if any(r.status_code!=200 for r in (h,v,registry)):raise ValueError("unavailable")
                    h,v,registry=h.json(),v.json(),registry.json()
                    active=h.get("model")
                    vis=v.get("vision") or {}
                    if not (isinstance(active,str) and active and h.get("status")=="ok" and h.get("loaded") is True and h.get("loading") is False and h.get("images") is True
                        and v.get("model")==active and v.get("loaded") is True and v.get("loading") is False and v.get("asleep") is False
                        and vis.get("enabled") is True and vis.get("available") is True and not vis.get("error")
                        and any(isinstance(x,dict) and x.get("id")==active and x.get("images") is True and "image" in (x.get("architecture") or {}).get("input_modalities",[]) for x in registry.get("data",[]))
                        and model in (alias,active)):
                        raise ValueError("unknown, non-resident or unsupported vision")
                except (requests.RequestException,ValueError,TypeError,AttributeError):
                    return response_error("Current X99 resident model is not verified for vision; choose a supported resident model")
                payload=dict(payload,model=active)
                model=active
            if model!=alias:safe_headers["X-X99-Resident-Only"]="1"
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
    from thor_studio import task_diagnostics
    task_diagnostics.install(a)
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


def thor_native_driver_status(env):
    """Use the real Tegra native doctor only for the desktop nvidia-smi absence false negative."""
    driver=env.get("driver",{});doc=env.get("doctor",{});cap=doc.get("hardware_capabilities",{})
    if not (driver.get("driver_ok") is False and driver.get("has_gpu") is False
            and driver.get("gpu_count")==0 and not driver.get("driver_version")
            and not driver.get("driver_warn")
            and driver.get("message","").startswith("\u672a\u68c0\u6d4b\u5230 NVIDIA \u663e\u5361\u9a71\u52a8")):
        return
    if not (doc.get("gpu_name")=="Thor" and doc.get("gpu_cc")==110
            and doc.get("gpu_unified") is True and doc.get("gpu_support")=="supported"
            and doc.get("cc_supported") is True and doc.get("kernel_image_ok") is True
            and not doc.get("kernel_image_error") and cap.get("native_report_verified") is True
            and cap.get("is_thor_blackwell") is True and cap.get("thor_arch")=="sm_110a"
            and env.get("tela_exe_ok") is True and env.get("cublas_ok") is True
            and env.get("cuda_missing_dlls")==[] and env.get("ffmpeg_ok") is True
            and env.get("ffmpeg_full_build") is True and env.get("ffmpeg_in_path") is True
            and env.get("ffmpeg_needs_upgrade") is False and env.get("ffmpeg_has_libx264") is True
            and env.get("ffmpeg_path") and env.get("ffprobe_path")):
        return
    import json
    try:
        raw=json.loads(doc["raw_output"]);gpu=raw["gpu"];build=raw["build"];media=raw["media"]
        drv=gpu["driver_version"];rt=gpu["runtime_version"];vram=gpu["vram_total_mb"]
        if not (raw.get("ok") is True and gpu.get("ok") is True
                and gpu.get("name")=="Thor" and gpu.get("cc")==110 and gpu.get("unified") is True
                and gpu.get("support")=="supported" and gpu.get("kernel_image_ok") is True
                and not gpu.get("kernel_image_error") and build.get("cuda_arch_target")=="sm_110a"
                and media.get("ffmpeg") is True and media.get("ffprobe") is True
                and type(drv) is int and drv>0 and drv==doc.get("cuda_driver_version")
                and type(rt) is int and rt>0 and rt==doc.get("cuda_runtime_version")
                and type(vram) is int and vram>0 and doc.get("gpu_count")>=1):
            return
    except (KeyError,TypeError,ValueError,AttributeError):
        return
    version=lambda n: f"{n//1000}.{(n%1000)//10}"
    # CUDA driver API version is not a desktop NVIDIA package version.
    env["driver"]={**driver,"has_gpu":True,"gpu_name":"Thor","gpu_count":doc["gpu_count"],
                   "driver_ok":True,"vram_total_gb":vram/1024,
                   "native_driver_verified":True,"detection_source":"tela-native-doctor",
                   "cuda_driver_version":drv,"cuda_runtime_version":rt,
                   "message":f"Thor native CUDA driver API {version(drv)} / runtime {version(rt)}; kernel image verified"}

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
        thor_native_driver_status(env)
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
    # THOR optional light-preview guard. Official media_gallery and its cache remain unchanged.
    from studio.services import media_gallery as thumb_native
    import hashlib as thumb_hashlib, threading as thumb_threading, time as thumb_time
    from pathlib import Path as ThumbPath
    thumb_slot=thumb_threading.Lock()
    thumb_failures={}
    def safe_thumb(src:str,w:int=360,v:str=""):
        target=thumb_native._resolve_thumb_source(src)
        out_root=ThumbPath(thumb_native.app_attr("OUTPUT_DIR",thumb_native.OUTPUT_DIR)).resolve()
        st=target.stat()
        # All passive previews share the gallery's single 360px cache representation.
        width=360
        seed=f"{target.relative_to(out_root).as_posix()}|{st.st_mtime_ns}|{st.st_size}|{width}"
        key=thumb_hashlib.sha1(seed.encode("utf-8",errors="replace")).hexdigest()[:24]
        cache=(out_root/"cache"/"thumbs"/(key+".jpg"))
        def verified_cached():
            try:
                return cache.is_file() and not cache.is_symlink() and cache.resolve()==cache and 0<cache.stat().st_size<=1024*1024
            except OSError:return False
        def cached_response():
            from fastapi.responses import FileResponse
            if not verified_cached():raise HTTPException(404,"Lightweight preview unavailable")
            return FileResponse(cache,media_type="image/jpeg",headers={"Cache-Control":"private, max-age=86400"})
        if verified_cached():return cached_response()
        if not thumb_slot.acquire(blocking=False):raise HTTPException(429,"Preview worker busy")
        try:
            if verified_cached():return cached_response()
            if thumb_failures.get(key,0)>thumb_time.monotonic():raise HTTPException(404,"Preview temporarily unavailable")
            # Cached hits avoid decoding. On a miss, never compete with active generation or low ordinary RAM.
            if a.TASKS.running or a.QUEUE_CTRL.is_any_busy() or a.QUEUE_CTRL.snapshot().get("pending_count",0):
                raise HTTPException(429,"Preview delayed during media task")
            mem_kb=int(next(x.split()[1] for x in ThumbPath("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))
            if mem_kb<3500*1024 or st.st_size>128*1024*1024:
                raise HTTPException(429,"Preview resource limit")
            try:
                result=thumb_native.generate_media_thumbnail_service(src=src,w=width,v=v)
                # Native upstream may fall back to its original FileResponse. Reject before any original body is sent.
                if ThumbPath(result.path).resolve()!=cache or not verified_cached():
                    raise HTTPException(404,"Lightweight preview unavailable; open original explicitly")
                return cached_response()
            except Exception:
                if len(thumb_failures)>=256:thumb_failures.clear()
                thumb_failures[key]=thumb_time.monotonic()+300
                raise
        finally:thumb_slot.release()
    replace("/api/thumb","GET",safe_thumb)
    m.READ.add("/api/thumb")

    # Private Studio 0.5.9 legacy-preset compatibility. Serve only this audited module;
    # never edit the vendor's original bytes, and fall back to official source on other versions.
    from starlette.routing import Mount
    from fastapi.responses import Response
    import hashlib as preset_hashlib
    preset_source=a.STUDIO_DIR/"static/js/workspaces/preset-workshop.js"
    if getattr(a,"STUDIO_VERSION",None)=="0.5.9" and preset_source.is_file():
        preset_bytes=preset_source.read_bytes()
        if preset_hashlib.sha256(preset_bytes).hexdigest()=='081c1663b75085efd6214bcab0c7b4eabdf06fafa97769ce4c2a1bc20d15b650':
            preset_text=preset_bytes.decode("utf-8")
            preset_replacements=[('const sl = presetObj.slots?.base ? _pwMakeSlots(presetObj.slots) : null;', 'const sl = _pwSlotsFromRecipe(presetObj);'), ("const loras = (st.models.available_loras || []).map(l => String(l.filename || '').toLowerCase());", "const modelBase = v => String(v || '').replace(/\\\\/g, '/').split('/').pop().toLowerCase();\n  const present = new Set();\n  const addFile = v => { const base = modelBase(v); if (base) present.add(base); };\n  Object.entries(st.models).forEach(([k, rows]) => {\n    if (!k.startsWith('available_') || !Array.isArray(rows)) return;\n    rows.forEach(x => { if (x && x.compatible !== false) { addFile(x.filename); addFile(x.resolved_file); } });\n  });\n  cat.filter(x => x.installed).forEach(x => { addFile(x.filename); addFile(x.matched_file); });"), ('const reqs = Array.isArray(presetObj?.required_models) ? presetObj.required_models : (presetObj?.params?.referenced_models || []);', 'const reqs = new Set([..._pwCollectRequiredModels(s), ...(Array.isArray(presetObj?.required_models) ? presetObj.required_models : (presetObj?.params?.referenced_models || []))]);'), ('!loras.some(fn => fn.includes(String(r).toLowerCase()))', '!present.has(modelBase(r))')]
            for before,after in preset_replacements:
                if preset_text.count(before)!=1:raise RuntimeError("Unexpected legacy-preset source context")
                preset_text=preset_text.replace(before,after)
            preset_path="/static/js/workspaces/preset-workshop.js"
            def legacy_preset_module():
                return Response(preset_text,media_type="application/javascript",headers={"Cache-Control":"no-cache"})
            routes=a.app.router.routes
            indexes=[i for i,r in enumerate(routes) if isinstance(r,Mount) and r.path=="/static"]
            if len(indexes)==1:
                a.app.add_api_route(preset_path,legacy_preset_module,methods=["GET"],include_in_schema=False)
                routes.insert(indexes[0],routes.pop())

    # Keep native UI intact on disk; only adapt this precise official model-manager module.
    text_ui=a.STUDIO_DIR/"static/js/modals/system-modals.js"
    if getattr(a,"STUDIO_VERSION",None)=="0.5.9" and text_ui.is_file():
        ui_bytes=text_ui.read_bytes()
        if preset_hashlib.sha256(ui_bytes).hexdigest()=="ac542c1e87ec6548a1d5d72a959d5e74ae5bd30158b680418d184c6666cab015":
            ui_text=ui_bytes.decode("utf-8")
            for before,after in [("const teId = (store.mgrPrec === 'nvfp4' && teNvfp4Ok) ? 'qwen3vl_nvfp4_awq' : (store.mgrPrec === 'int4' ? 'qwen3vl_int4' : 'qwen3vl_int8');", "const teId = doc.gpu_cc === 110 ? (catById.qwen3vl_nvfp4_awq?.installed ? 'qwen3vl_nvfp4_awq' : (store.mgrPrec === 'int4' ? 'qwen3vl_int4' : 'qwen3vl_int8')) : ((store.mgrPrec === 'nvfp4' && teNvfp4Ok) ? 'qwen3vl_nvfp4_awq' : (store.mgrPrec === 'int4' ? 'qwen3vl_int4' : 'qwen3vl_int8'));"), ("c.installed || dlActive ? ''", "c.installed || dlActive || c.downloadable === false ? ''"), ('const label = c.installed ? ', "const label = c.availability === 'cached_not_activated' ? 'Cached / not enabled' : c.availability === 'present_not_qualified' ? 'Present / not qualified' : c.installed ? ")]:
                if ui_text.count(before)!=1:raise RuntimeError("Unexpected text model manager source context")
                ui_text=ui_text.replace(before,after)
            def thor_text_manager_module():
                return Response(ui_text,media_type="application/javascript",headers={"Cache-Control":"no-cache"})
            routes=a.app.router.routes
            indexes=[i for i,r in enumerate(routes) if isinstance(r,Mount) and r.path=="/static"]
            if len(indexes)==1:
                a.app.add_api_route("/static/js/modals/system-modals.js",thor_text_manager_module,methods=["GET"],include_in_schema=False)
                routes.insert(indexes[0],routes.pop())

    # Exact native Studio hardware strip, THOR only. Leave official disk files and budgets untouched.
    from thor_studio import hardware_telemetry as hw
    hw_source=a.STUDIO_DIR/"static/js/core/binding-actions.js"
    if hw.is_thor() and getattr(a,"STUDIO_VERSION",None)=="0.5.9" and hw_source.is_file():
        raw_hw=hw_source.read_bytes()
        if preset_hashlib.sha256(raw_hw).hexdigest()=="b66217e9c1777785770da10b4d1668172e5c5149ae8283ce568b679d670bc32f":
            hw_text=raw_hw.decode("utf-8")
            marker="    if (runEl) {"
            if hw_text.count(marker)!=1:raise RuntimeError("Unexpected native hardware-strip context")
            hw_text=hw_text.replace(marker,"    // THOR display semantics. Physical shared DRAM and the hugetlb pool are not independent VRAM.\n    if (d.thor_hardware?.kind === 'shared_dram_hugetlb_pool') {\n      const t = d.thor_hardware;\n      const valid = v => typeof v === 'number' && Number.isFinite(v);\n      const fmt = v => valid(v) ? v.toFixed(1) : '--';\n      const mark = (el, name, value, hint) => {\n        if (!el) return;\n        const label = el.parentElement?.querySelector('.hw-k');\n        if (label && name) label.textContent = name;\n        el.textContent = value;\n        el.title = hint;\n      };\n      const metricBar = (id, used, total) => {\n        const bar = document.getElementById(id);\n        if (!valid(used) || !valid(total) || total <= 0) {\n          if (bar) {bar.style.width = '0%';bar.dataset.lvl = 'unknown';}\n          return null;\n        }\n        return setBar(id, 100 * used / total);\n      };\n      const gpuLoad = valid(t.gpu_pct) ? Math.round(t.gpu_pct) + '%' : '--';\n      mark(gpuEl, 'GPU', gpuLoad + (valid(t.gpu_temp) ? ' · ' + fmt(t.gpu_temp) + '°C' : ''), 'THOR GR3D activation / GPU thermal zone; unknown values are not zero');\n      mark(cpuEl, 'CPU', valid(t.cpu_pct) ? Math.round(t.cpu_pct) + '%' : '--', 'CPU /proc/stat interval; CPU ' + fmt(t.cpu_temp) + '°C · TJ ' + fmt(t.tj_temp) + '°C');\n      mark(vramEl, 'GPU Pool', valid(t.pool_total_gb) && valid(t.pool_used_gb) ? fmt(t.pool_used_gb) + '/' + fmt(t.pool_total_gb) + ' GiB' : '--', 'Allocated huge pages / configured shared-DRAM pool; reserved ' + fmt(t.pool_reserved_gb) + ' GiB; not discrete VRAM or GPU utilization');\n      mark(ramEl, 'Host RAM', valid(t.ram_total_gb) && valid(t.ram_used_gb) ? fmt(t.ram_used_gb) + '/' + fmt(t.ram_total_gb) + ' GiB' : '--', 'Ordinary RAM excluding hugepage pool; available ' + fmt(t.ram_available_gb) + ' GiB; total shared DRAM ' + fmt(t.shared_total_gb) + ' GiB');\n      const poolPct = metricBar('hwVramBar', t.pool_used_gb, t.pool_total_gb);\n      metricBar('hwRamBar', t.ram_used_gb, t.ram_total_gb);\n      metricBar('hwGpuBar', t.gpu_pct, 100);\n      metricBar('hwCpuBar', t.cpu_pct, 100);\n      if (miniEl) miniEl.textContent = gpuLoad;\n      if (dotEl) dotEl.classList?.toggle('warn', (poolPct != null && poolPct >= 85) || (valid(t.gpu_pct) && t.gpu_pct >= 90));\n    }\n"+marker)
            routes=a.app.router.routes
            indexes=[i for i,r in enumerate(routes) if isinstance(r,Mount) and r.path=="/static"]
            if len(indexes)==1:
                from studio.services.media_gallery import get_hw_telemetry
                hw_cache=hw.Cache()
                def thor_hw():
                    return hw.adapt(get_hw_telemetry(),hw_cache.get())
                def thor_hw_module():
                    return Response(hw_text,media_type="application/javascript",headers={"Cache-Control":"no-cache"})
                replace("/api/hw","GET",thor_hw)
                a.app.add_api_route("/static/js/core/binding-actions.js",thor_hw_module,methods=["GET"],include_in_schema=False)
                routes.insert(next(i for i,r in enumerate(routes) if isinstance(r,Mount) and r.path=="/static"),routes.pop())

    # Thor engine channel v1
    from thor_studio import engine_channel
    engine_channel.install(a,m)
