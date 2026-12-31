"""Managed local IPC and small admission gate; no network or arbitrary commands."""
from pathlib import Path
import contextlib,fcntl,json,os,socket,stat,struct,re,time
from profile_config import CFG
RUN=CFG.runtime_dir
SOCK=RUN/'broker.sock'
GATE=RUN/'admission.lock'
MODE=RUN/'admission.mode'
EXPECTED_UID=CFG.uid
EXPECTED_CGROUP=CFG.broker_service
def write_mode(mode):
 if mode not in ('open','drain','pico'):raise ValueError('invalid mode')
 tmp=MODE.with_name('.admission-'+str(os.getpid()))
 fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,'w') as f:f.write(mode)
  os.replace(tmp,MODE)
 finally:tmp.unlink(missing_ok=True)
class Cancelled(RuntimeError):pass
def read_exact(s,n,deadline=None,cancelled=None):
 out=bytearray()
 while len(out)<n:
  if cancelled and cancelled():raise Cancelled('Studio cancelled')
  if deadline is not None and time.monotonic()>=deadline:raise TimeoutError('IPC deadline')
  try:data=s.recv(n-len(out))
  except socket.timeout:
   if cancelled:continue
   raise
  if not data:raise EOFError('broker connection closed')
  out.extend(data)
 return bytes(out)
def peer_verified(s):
 pid,uid,_=struct.unpack('3i',s.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
 if uid!=EXPECTED_UID:raise PermissionError('Media broker peer UID')
 p=Path(f'/proc/{pid}')
 if p.stat().st_uid!=uid or not any(l.endswith('/'+EXPECTED_CGROUP) for l in (p/'cgroup').read_text().splitlines()):raise PermissionError('Media broker peer service identity')
def invoke(payload,timeout=7250,cancelled=None):
 st=RUN.lstat();sock=SOCK.lstat()
 if not stat.S_ISDIR(st.st_mode) or st.st_uid!=EXPECTED_UID or stat.S_IMODE(st.st_mode)!=0o700 or not stat.S_ISSOCK(sock.st_mode) or sock.st_uid!=EXPECTED_UID or stat.S_IMODE(sock.st_mode)!=0o600:raise PermissionError('Media broker socket identity')
 with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
  deadline=time.monotonic()+timeout
  s.settimeout(.25 if cancelled else timeout);s.connect(str(SOCK));peer_verified(s)
  raw=json.dumps(payload,separators=(',',':')).encode()
  if len(raw)>1024*1024:raise ValueError('IPC size')
  s.sendall(struct.pack('!I',len(raw))+raw)
  n=struct.unpack('!I',read_exact(s,4,deadline,cancelled))[0]
  if not 1<=n<=65536:raise ValueError('IPC reply bound')
  d=json.loads(read_exact(s,n,deadline,cancelled))
  if not isinstance(d,dict):raise ValueError('IPC reply invalid')
  return d
def is_gpu_admission(method,path):
 return method=='POST' and (path.startswith('/api/generate/') or path in ('/api/refmod','/api/quantize','/api/quantize-int4','/api/storyboard/concat','/api/update/prepare','/api/thor/engine','/api/thor/engine/install','/api/thor/engine/rollback','/api/thor/engine/upgrade') or bool(re.fullmatch(r'/api/history/[^/]+/rerun',path)))
@contextlib.contextmanager
def admission(method,path):
 if not is_gpu_admission(method,path) or not RUN.exists():
  yield True;return
 fd=None
 try:
  fd=os.open(GATE,os.O_RDONLY|os.O_NOFOLLOW)
  st=os.fstat(fd)
  if not stat.S_ISREG(st.st_mode) or stat.S_IMODE(st.st_mode)!=0o600 or st.st_uid!=os.geteuid():raise ValueError('gate identity')
  fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
  st=MODE.lstat()
  if not stat.S_ISREG(st.st_mode) or stat.S_IMODE(st.st_mode)!=0o600 or st.st_uid!=os.geteuid():raise ValueError('mode identity')
  opened=MODE.read_text()=='open'
 except (OSError,ValueError):opened=False
 try:yield opened
 finally:
  if fd is not None:os.close(fd)
