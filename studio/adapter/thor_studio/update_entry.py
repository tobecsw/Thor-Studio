# Unprivileged official update preparation. No program overwrite.
from pathlib import Path
import os,sys,json,uuid
def prepare(upstream):
    stage=Path(os.environ["THOR_STUDIO_UPDATE_STAGE"]).resolve()
    package=Path(os.environ["THOR_MAINTENANCE_PACKAGE"]).resolve()
    live=Path(upstream.ROOT_DIR).resolve()
    if not stage.is_dir() or stage.is_symlink():raise RuntimeError("Update staging unavailable")
    d=stage/("studio-"+uuid.uuid4().hex);d.mkdir(mode=0o700)
    cfg=upstream.load_config()
    env={"THOR_UPDATE_MIRROR":str(cfg.get("update_mirror") or "")}
    rc=upstream.TASKS.run_cmd([sys.executable,"-B","-u",str(package/"studio/native_update.py"),str(live),str(package),str(d)],cwd=live,env=env)
    if rc:raise RuntimeError("Official update preparation failed; current program preserved")
    r=json.loads((d/"receipt.json").read_bytes())
    if r.get("no_update"):return {"ok":True,"kind":"update","no_update":True,"version":r["version"]}
    if not r.get("source_replay") or not r.get("upstream_tests_passed"):raise RuntimeError("Incomplete candidate")
    return {"ok":True,"kind":"update","candidate_only":True,"version":r["version"],"ready_to_restart":False,"requires_runtime_validation":True}
