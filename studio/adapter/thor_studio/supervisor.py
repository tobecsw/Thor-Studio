"""Run the official Studio updater and keep the external bridge outside updates."""
import os,sys,subprocess,time,json,signal,hashlib
from pathlib import Path

def start():
    return subprocess.Popen([sys.executable,"-B","-m","thor_studio.external_entry"],cwd=Path.cwd())

def health(child,expected=None):
    import urllib.request
    port=os.environ["THOR_STUDIO_PORT"]
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(30):
        if child.poll() is not None:return False
        try:
            with opener.open("http://127.0.0.1:"+port+"/api/status",timeout=5) as f:d=json.load(f)
            if not (d.get("models",{}).get("core_ready") and (expected is None or str(d.get("version"))==str(expected))):continue
            if (Path.cwd()/"studio/core/integrity_guard.py").is_file():
                with opener.open("http://127.0.0.1:"+port+"/api/integrity/status",timeout=5) as f:
                    if not json.load(f).get("ok"):return False
            return True
        except Exception:pass
        time.sleep(1)
    return False

def terminate(p):
    if p.poll() is None:
        p.terminate()
        try:p.wait(timeout=15)
        except subprocess.TimeoutExpired:p.kill();p.wait()

def write_result(updater,root,payload):
    # Use the upstream cache contract; no changes to official source files.
    p=updater.get_update_paths(root)["last_result_file"]
    p.parent.mkdir(parents=True,exist_ok=True)
    q=p.with_suffix(".thor-tmp")
    q.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf8")
    q.replace(p)

def apply_and_restart(root,updater,start_child=start,check_health=health,stop_child=terminate):
    paths=updater.get_update_paths(root)
    pending=json.loads(paths["pending_file"].read_bytes())
    old=pending["from_version"];new=pending["to_version"]
    backup=Path(pending["backup_zip"]).resolve()
    staged=Path(pending["staging_dir"]).resolve()
    if staged!=paths["staging_dir"].resolve() or not backup.is_relative_to(paths["backups_dir"].resolve()) or not backup.is_file():
        raise RuntimeError("Invalid official update staging or backup")
    updater.validate_update_archive(backup,require_core_files=True)
    try:
        from thor_studio.dependency_gate import check_staged
        check_staged(root,staged,bool(pending.get("requirements_changed")))
    except (ValueError,RuntimeError,OSError) as e:
        paths["pending_file"].unlink()
        write_result(updater,root,{"ok":False,"from_version":old,"to_version":new,"error":str(e),"rolled_back":False,"seen":False})
        child=start_child()
        if not check_health(child,old):stop_child(child);raise RuntimeError("Current Studio failed health check")
        return child
    # Track only previously absent files from the upstream's allowed update tree.
    created=[]
    for p in staged.rglob("*"):
        if p.is_symlink():raise RuntimeError("Unexpected staging symlink")
        if p.is_file():
            rel=p.relative_to(staged).as_posix();dst=root/rel
            if not updater.is_allowed_update_relpath(rel) or not dst.resolve().is_relative_to(root.resolve()):raise RuntimeError("Invalid update target")
            if not dst.exists():created.append(dst)
    result=updater.apply_pending_update(root,skip_pip=True)
    child=start_child()
    if result.get("ok") and check_health(child,new):return child
    if not result.get("ok") and check_health(child,old):return child
    stop_child(child)
    safety=updater.create_backup(root,new,protect={backup.name})
    updater.stage_archive_for_apply(root,backup,action="rollback",from_version=new,to_version=old,backup_zip=safety)
    result=updater.apply_pending_update(root,skip_pip=True)
    if not result.get("ok"):raise RuntimeError("Native rollback failed")
    # The upstream rollback overlays existing files. Remove only the files
    # introduced by this failed candidate, after restoring the verified backup.
    for p in created:
        if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()):p.unlink()
    child=start_child()
    if not check_health(child,old):
        stop_child(child);raise RuntimeError("Previous Studio failed health check")
    write_result(updater,root,{"ok":False,"rolled_back":True,"action":"apply_update","from_version":old,"to_version":new,"error":"Candidate failed health check; previous official release restored.","seen":False})
    return child

def run(check_health=health):
    root=Path.cwd();os.environ["TELA_SUPERVISED"]="1"
    child=start();stopping=False
    def stop(sig,frame):
        nonlocal stopping
        stopping=True
        if child.poll() is None:child.terminate()
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    try:
        while True:
            code=child.wait()
            if stopping or code!=42:return code
            from studio import updater
            child=apply_and_restart(root,updater,check_health=check_health)
            if stopping:return 0
    finally:terminate(child)
if __name__=="__main__":raise SystemExit(run())
