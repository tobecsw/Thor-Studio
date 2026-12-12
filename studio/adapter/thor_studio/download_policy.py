"""Verified public model downloads. No account credentials or mutable mirror metadata are trusted."""
import json,hashlib,os,re,shutil
from pathlib import Path
from urllib.parse import quote
def identity(repo,filename,endpoint):
    from huggingface_hub import HfApi
    from huggingface_hub.errors import HfHubHTTPError
    try:
        info=HfApi(endpoint="https://huggingface.co",token=False).model_info(repo,files_metadata=True,token=False,timeout=12)
    except (OSError,TimeoutError,HfHubHTTPError) as exc:
        # Never turn authentication, missing repository or missing revision into an old-file fallback.
        status=getattr(getattr(exc,"response",None),"status_code",None)
        if status is not None and status<500:raise
        if endpoint!="https://hf-mirror.com":raise
        known=json.loads(Path(__file__).with_name("verified_public_models.json").read_bytes()).get(repo+"/"+filename)
        if not known:raise RuntimeError("Official model identity unavailable; no trusted cached receipt") from exc
        print("Official metadata unavailable; using previously verified pinned revision",known["revision"],flush=True)
        return dict(known)
    match=next((x for x in info.siblings if x.rfilename==filename),None)
    if not match or not match.lfs:raise RuntimeError("Missing authoritative LFS metadata")
    meta=match.lfs;h=meta.get("sha256") if isinstance(meta,dict) else meta.sha256;size=meta.get("size") if isinstance(meta,dict) else meta.size
    return dict(repo=repo,filename=filename,revision=info.sha,sha256=h,bytes=size,source="official HF metadata")
def verified_download(repo,filename,stage,endpoint):
    import requests
    from huggingface_hub import hf_hub_download
    ident=identity(repo,filename,endpoint)
    if not re.fullmatch(r"[0-9a-f]{40}",str(ident["revision"])) or not re.fullmatch(r"[0-9a-f]{64}",str(ident["sha256"])) or type(ident["bytes"])!=int or ident["bytes"]<=0:raise RuntimeError("Invalid authoritative identity")
    if ident["repo"]!=repo or ident["filename"]!=filename:raise RuntimeError("Identity mismatch")
    p=stage/filename
    if not p.resolve().is_relative_to(stage):raise RuntimeError("Invalid model filename")
    p.parent.mkdir(parents=True,exist_ok=True)
    size=ident["bytes"];h=ident["sha256"];rev=ident["revision"]
    if endpoint=="https://huggingface.co":
        p=Path(hf_hub_download(repo_id=repo,filename=filename,revision=rev,local_dir=stage,endpoint=endpoint,token=False,etag_timeout=12)).resolve()
        if not p.is_relative_to(stage):raise RuntimeError("SDK returned an unexpected path")
    else:
        # Use the mirror as a byte transport for the exact official revision. Resumable, verified, no token.
        if endpoint!="https://hf-mirror.com":raise RuntimeError("Unknown mirror")
        part=p.with_name(p.name+".partial");meta=part.with_name(part.name+".json")
        if p.exists():
            if p.is_symlink():raise RuntimeError("Unexpected staged symlink")
        else:
            if part.is_symlink() or meta.is_symlink():raise RuntimeError("Unexpected partial symlink")
            if part.exists() and (not meta.is_file() or json.loads(meta.read_bytes())!=ident):raise RuntimeError("Partial identity differs; preserved")
            meta.write_text(json.dumps(ident,sort_keys=True))
            offset=part.stat().st_size if part.exists() else 0
            if offset>size or shutil.disk_usage(stage).free<size-offset+4*1024**3:raise RuntimeError("Invalid partial or insufficient disk")
            if offset<size:
                url=endpoint+"/"+quote(repo,safe="/")+"/resolve/"+rev+"/"+quote(filename,safe="/")
                headers={"Range":f"bytes={offset}-"} if offset else {}
                with requests.get(url,headers=headers,stream=True,timeout=(12,60)) as r:
                    r.raise_for_status()
                    if offset and (r.status_code!=206 or r.headers.get("Content-Range","")!=f"bytes {offset}-{size-1}/{size}"):raise RuntimeError("Mirror did not confirm exact range")
                    with part.open("ab" if offset else "wb") as f:
                        for chunk in r.iter_content(1024*1024):
                            if chunk:f.write(chunk)
                            if f.tell()>size:raise RuntimeError("Response exceeds authoritative size")
                        f.flush();os.fsync(f.fileno())
            with part.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
            if digest!=h or part.stat().st_size!=size:raise RuntimeError("Mirror bytes differ from authoritative model; not activated")
            os.replace(part,p);meta.unlink(missing_ok=True)
    with p.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    if digest!=h or p.stat().st_size!=size:raise RuntimeError("Model SHA256/size mismatch")
    (stage/"verified.json").write_text(json.dumps({**ident,"transport":endpoint},indent=2))
    print("Verified model",h,"transport",endpoint,flush=True)
