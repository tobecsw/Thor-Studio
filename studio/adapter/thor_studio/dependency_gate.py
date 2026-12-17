"""Read-only incremental dependency validation; never install shared packages."""
from importlib import metadata
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

def read_requirements(path):
    if not path.is_file():raise RuntimeError("Missing requirements file: "+path.name)
    result=[]
    for i,raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(),1):
        text=raw.strip()
        if not text or text.startswith("#"):continue
        if " #" in text:text=text.split(" #",1)[0].rstrip()
        try:result.append(Requirement(text))
        except Exception as e:raise RuntimeError("Unverified dependency syntax at line "+str(i)) from e
    return result

def validate_incremental(current,staged):
    old=read_requirements(current);new=read_requirements(staged);checked=[]
    for req in new:
        if req in old:continue
        if req.marker is not None and not req.marker.evaluate():continue
        if req.url or req.extras:raise RuntimeError("Dependency requires separate provenance/extra validation: "+str(req))
        try:version=metadata.version(canonicalize_name(req.name))
        except metadata.PackageNotFoundError as e:raise RuntimeError("Shared dependency missing: "+str(req)) from e
        if not req.specifier.contains(version,prereleases=None):raise RuntimeError("Shared dependency incompatible: "+str(req)+" (installed "+version+")")
        checked.append({"requirement":str(req),"installed":version})
    return checked

def check_staged(root,staged,changed=False):
    p=staged/"requirements.txt"
    if not p.is_file() and not changed:return []
    return validate_incremental(root/"requirements.txt",p)
