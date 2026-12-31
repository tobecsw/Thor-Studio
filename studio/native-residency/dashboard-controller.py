"""Optional controller bridge; preserve the existing HTTPS/CSRF and Pico source guard."""
import hashlib,importlib.util,stat
from pathlib import Path
MEDIA_ACTIONS={'media_on','media_off'}
def media_rpc(op,module_file,expected_sha,timeout=7250):
    if op not in ('status','arm','drain','drain_for_pico'):raise ValueError('fixed action')
    p=Path(module_file);root=p.parent;st=root.lstat();fst=p.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=0 or st.st_mode&0o022 or not stat.S_ISREG(fst.st_mode) or fst.st_uid!=0 or fst.st_mode&0o022:
        raise PermissionError('Media bridge source permissions')
    if hashlib.sha256(p.read_bytes()).hexdigest()!=expected_sha:raise PermissionError('Media bridge source integrity')
    spec=importlib.util.spec_from_file_location('thor_media_fixed_ipc',p)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.invoke({'op':op},timeout=timeout)
def before_pico_start(media_status,media_call,pico_already_active):
    """Caller retains all original queue/lock/temp/Pico admission checks, including complete pool proof."""
    if media_status.get('available') is False:return False
    if media_status.get('enabled') or media_status.get('resident_process') or not pico_already_active:
        return media_call('drain_for_pico').get('ok') is True
    return True
