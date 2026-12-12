import os,sys,subprocess,time,json,signal
from pathlib import Path
def start():
    return subprocess.Popen([sys.executable,"-B","-m","thor_studio.external_entry"],cwd=Path.cwd())
def stop(sig,frame):
    if child.poll() is None:child.terminate()
signal.signal(signal.SIGTERM,stop)
signal.signal(signal.SIGINT,stop)
def health(child):
    import urllib.request
    port=os.environ["THOR_STUDIO_PORT"]
    for _ in range(30):
        if child.poll() is not None:return False
        try:
            with urllib.request.urlopen("http://127.0.0.1:"+port+"/api/status",timeout=5) as f:
                d=json.load(f)
                if d.get("models",{}).get("core_ready"):return True
        except Exception:pass
        time.sleep(1)
    return False
def terminate(p):
    if p.poll() is None:
        p.terminate()
        try:p.wait(timeout=15)
        except subprocess.TimeoutExpired:p.kill();p.wait()
root=Path.cwd();os.environ["TELA_SUPERVISED"]="1"
child=start()
while True:
    code=child.wait()
    if code!=42:sys.exit(code)
    from studio.updater import get_update_paths,apply_pending_update,stage_archive_for_apply,create_backup
    paths=get_update_paths(root)
    pending=json.loads(paths["pending_file"].read_bytes())
    if pending.get("requirements_changed"):
        paths["pending_file"].unlink(missing_ok=True)
        child=start();continue
    backup=Path(pending["backup_zip"])
    old=pending["from_version"];new=pending["to_version"]
    result=apply_pending_update(root,skip_pip=True)
    child=start()
    if not result.get("ok"):continue
    if health(child):continue
    terminate(child)
    safety=create_backup(root,new,protect={backup.name})
    stage_archive_for_apply(root,backup,action="rollback",from_version=new,to_version=old,backup_zip=safety)
    result=apply_pending_update(root,skip_pip=True)
    if not result.get("ok"):raise RuntimeError("Native rollback failed")
    child=start()
    if not health(child):raise RuntimeError("Previous Studio failed health check")
