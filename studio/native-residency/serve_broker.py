from __future__ import annotations
import contextlib,fcntl,hashlib,json,os,pathlib,re,secrets,signal,socket,socketserver,stat,struct,subprocess,threading,time,urllib.parse,tempfile,shutil
import http.client as http_client
from profile_config import CFG
from residency_policy import budget,guarded_sample,own_lock_proof
from serve_ipc import GATE,MODE,write_mode
from serve_safety import lock_snapshot,pid_start,port_refused,mem,disk,http,getjson,validate_health
P=pathlib.Path
ENGINE_ROOT=CFG.engine_root
ENGINE_RELEASE_DIR=CFG.release_dir
DATA_VOLUME=CFG.data_volume
OUTPUT_VOLUME=CFG.output_volume
RUN=CFG.runtime_dir
SOCK=RUN/'broker.sock'
PORT=18765
BODY_LIMIT=32*1024**2
STUDIO=CFG.studio_service
ENGINE_SHA=CFG.engine_sha
LOCKS=(CFG.gpu_lock,CFG.pipeline_lock)
SPILL=CFG.spill_dir
WORK_ROOT=CFG.work_root
ALLOWED_ENV=('PATH','HOME','USER','LOGNAME','LANG','LC_ALL','THOR_CUDA_ROOT','THOR_STUDIO_MODELS','THOR_FFPROBE','TELA_CACHE','THOR_STUDIO_STATE','THOR_OUTPUT_ROOT','THOR_STAGING_ROOT','THOR_LIFECYCLE_MODULE','THOR_HOST_MIN_KIB','THOR_TELA_BINARY','THOR_STUDIO_SPILL','THOR_GPU_LOCK','THOR_PIPELINE_LOCK','THOR_STUDIO_FOUNDATION','THOR_ENABLE_REFMOD','THOR_ENABLE_QUANTIZE','THOR_ENABLE_UPSCALE','PYTHONPATH','TELA_THOR_ELASTIC_TEXT_CACHE_MIB')
def read_exact(s,n):
 out=bytearray()
 while len(out)<n:
  v=s.recv(n-len(out))
  if not v:raise EOFError('closed')
  out.extend(v)
 return bytes(out)
def recv(s,limit=1024*1024):
 n=struct.unpack('!I',read_exact(s,4))[0]
 if not 1<=n<=limit:raise ValueError('message size')
 d=json.loads(read_exact(s,n))
 if not isinstance(d,dict):raise ValueError('message object')
 return d
def send(s,d):
 raw=json.dumps(d,separators=(',',':')).encode()
 s.sendall(struct.pack('!I',len(raw))+raw)
def proc_studio(pid):
 try:
  return any(x.endswith('/'+STUDIO) for x in P(f'/proc/{pid}/cgroup').read_text().splitlines()) and P(f'/proc/{pid}').stat().st_uid==os.geteuid()
 except OSError:return False
def exact_child(ch,identity):
 return ch is not None and ch.poll() is None and pid_start(ch.pid)==identity
def env_read():
 pid=int(subprocess.check_output(['systemctl','show',STUDIO,'-p','MainPID','--value'],timeout=3))
 if not proc_studio(pid):raise RuntimeError('Studio identity')
 # systemd root-owned unit supplies only the audited allowlisted environment.
 # Reading another process's environ is deliberately not required (nvidia cannot, and it may contain credentials).
 e={k:os.environ[k] for k in ALLOWED_ENV if k in os.environ}
 required=('PATH','THOR_CUDA_ROOT','THOR_STUDIO_MODELS','THOR_FFPROBE','TELA_CACHE','THOR_STUDIO_STATE','THOR_OUTPUT_ROOT','THOR_STAGING_ROOT','THOR_STUDIO_SPILL','THOR_GPU_LOCK','THOR_PIPELINE_LOCK')
 if any(not e.get(k) for k in required) or tuple(P(e[k]).resolve(strict=True) for k in ('THOR_GPU_LOCK','THOR_PIPELINE_LOCK'))!=LOCKS:raise RuntimeError('service environment not qualified')
 r=P(e['THOR_CUDA_ROOT']);e['LD_LIBRARY_PATH']=':'.join(str(r/x) for x in ('cuda13/compat','cuda13/toolkit/lib','cuda13/cublas/lib','toolchains/gcc13/usr/lib/aarch64-linux-gnu','cudnn/lib','cuda13/toolkit/nvvm/lib64','link-libs'))
 e['PATH']=str(P(e['THOR_FFPROBE']).parent)+':'+e['PATH']
 e.update(TELA_THOR_NVFP4='1',TELA_MODELS=e['THOR_STUDIO_MODELS'],TELA_THOR_RESERVED_POOL='1',TELA_THOR_ALGO_MODE='off',COMFYUI_MODELS='off',CUDA_DEVICE_ORDER='PCI_BUS_ID',TMPDIR=str(SPILL),TELA_SPILL_DIR=str(SPILL))
 return e
def engine_verify(e):
 from thor_studio.engine_channel import signed,QUALIFIED_RELEASES,sha
 root=ENGINE_ROOT
 p=(root/'current').resolve(strict=True)
 if not p.is_relative_to(root) or p.name!='tela-native':raise RuntimeError('engine path')
 doc=signed((p.parents[1]/'release.json').read_bytes())
 q=QUALIFIED_RELEASES.get(doc['version'],{})
 if doc['version']!='0.6.3' or doc['engine']!=ENGINE_SHA or sha(p)!=ENGINE_SHA or q.get('engine')!=ENGINE_SHA or sha(CFG.launcher) not in q.get('launchers',()):raise RuntimeError('signed engine mismatch')
 return p
def body_cap(available_kib,minimum_kib=2500*1024):
 if type(available_kib) is not int or type(minimum_kib) is not int or minimum_kib<2500*1024:raise ValueError('host guard input')
 if available_kib<3500*1024:return 0
 return min(BODY_LIMIT,max(0,(available_kib-minimum_kib-512*1024)*1024//8))
class ThermalReadError(RuntimeError):pass
def thermal_guard_detail(temps,stamp=None,read_error=None):
 reasons=[]
 for k in ('cpu','gpu','tj'):
  vv=temps.get(k,[])
  if not vv:reasons.append('missing '+k)
  elif any(type(v) is not int or not -30000<=v<85000 for v in vv):reasons.append('threshold/range '+k)
 if read_error:reasons.insert(0,read_error)
 if not reasons:return None
 return 'thermal protection '+','.join(reasons)+' mC cpu='+str(temps.get('cpu',[]))+' gpu='+str(temps.get('gpu',[]))+' tj='+str(temps.get('tj',[]))+' mono='+str(round(time.monotonic() if stamp is None else stamp,3))
def snapshot(owned=False,low=0,minimum=2500*1024):
 pid=os.getpid();before=lock_snapshot(LOCKS);m=mem();temps={k:[] for k in ('cpu','gpu','tj')}
 for p in P('/sys/class/thermal').glob('thermal_zone*/temp'):
  try:
   k=(p.parent/'type').read_text().strip().removesuffix('-thermal')
   if k in temps:temps[k].append(int(p.read_text()))
  except (OSError,ValueError) as ex:
   raise ThermalReadError(thermal_guard_detail(temps,read_error=p.parent.name+' '+type(ex).__name__)) from ex
 h=getjson(8081,'/health');q=getjson(8902,'/api/queue')
 own=own_lock_proof(before,lock_snapshot(LOCKS),pid,pid_start(pid),pid_start(pid))
 media=(h.get('status')!='ok' or h.get('queued')!=0 or h.get('external_tasks')!=[] or h.get('current') not in ((None,'tela-external') if owned and own else (None,)))
 return {'temps':temps,'pages_total':m['HugePages_Total'],'pages_free':m['HugePages_Free'],'rsvd':m['HugePages_Rsvd'],'swap':m['SwapTotal'],'ram_mib':m['MemAvailable']//1024,'low_count':low+1 if m['MemAvailable']<minimum else 0,'data_free':disk(DATA_VOLUME),'hd_free':disk(OUTPUT_VOLUME),'real_media_busy':media,'pico_running':not port_refused(8080),'own_locks':own,'studio_empty':q.get('active') is None and q.get('pending_count')==0 and q.get('system_busy') is False,'studio_known': set(('active','pending_count','system_busy'))<=set(q)}

def stream_artifact(path,out,key):
 if not re.fullmatch(r'/v1/(videos/vid_[A-Za-z0-9_-]+|images/img_[A-Za-z0-9_-]+)/content',path):raise ValueError('artifact path')
 conn=http_client.HTTPConnection('127.0.0.1',PORT,timeout=60);fd=None
 try:
  conn.request('GET',path,headers={'Authorization':'Bearer '+key})
  response=conn.getresponse()
  if response.status!=200:raise RuntimeError('native artifact unavailable')
  rawlen=response.getheader('Content-Length')
  if rawlen is not None and (not rawlen.isdigit() or not 1<=int(rawlen)<=512*1024**2):raise RuntimeError('artifact bound')
  fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
  total=0
  with os.fdopen(fd,'wb') as f:
   fd=None
   while (part:=response.read(256*1024)):
    total+=len(part)
    if total>512*1024**2 or disk(OUTPUT_VOLUME)<6*1024**3 or disk(DATA_VOLUME)<8*1024**3:raise RuntimeError('artifact guard')
    f.write(part)
   if not total or rawlen is not None and total!=int(rawlen):raise RuntimeError('artifact incomplete')
   f.flush();os.fsync(f.fileno())
 except BaseException:
  if fd is not None:os.close(fd)
  raise
 finally:conn.close()
class Broker:
 def __init__(self):
  self.mu=threading.RLock();self.serial=threading.Lock();self.enabled=False;self.draining=False;self.active=False;self.uncertain=False;self.fault=None;self.last_failure=None;self.guard_detail=None;self.held=contextlib.ExitStack();self.ch=None;self.identity=None;self.profile=None;self.peer=None;self.work=None;self.work_identity=None;self.key=None;self.keyfile=RUN/'native.key';self.low=0;self.minimum=2500*1024;self.stop_ev=threading.Event()
 def state(self):
  with self.mu:
   alive=exact_child(self.ch,self.identity)
   d={'enabled':self.enabled,'draining':self.draining,'active':self.active,'uncertain':self.uncertain,'fault':self.fault,'last_failure':self.last_failure,'resident_process':alive,'vram_loaded':None,'native_renders':None,'pool_used_pages':None,'aux_tier':None}
   if alive:
    try:
     h=validate_health(getjson(PORT,'/health'),expected_idle=False);m=mem()
     if m['HugePages_Total']==23040:d['pool_used_pages']=23040-m['HugePages_Free']
     d.update(vram_loaded=h['vram_loaded'],native_renders=h['renders'],aux_tier=h['residency'].get('aux_tier') if h['residency'].get('aux_tier') in ('disk','host','gpu','none') else None)
    except Exception:pass
   return d
 def arm(self):
  with self.mu:
   if self.active or self.draining or self.uncertain or self.fault or self.ch:return {'ok':False,'reason':'occupied or fault'}
   try:s=snapshot()
   except Exception:return {'ok':False,'reason':'guard status unavailable'}
   if not s['studio_empty'] or not s['studio_known'] or s['real_media_busy'] or s['pico_running'] or s['data_free']<8*1024**3 or s['hd_free']<6*1024**3 or s['pages_free']!=23040 or s['rsvd']!=0 or s['swap']!=0 or s['ram_mib']<3500 or any(not v or max(v)>=75000 for v in s['temps'].values()):return {'ok':False,'reason':'Pico/Studio/guard not idle'}
   self.enabled=True;self.guard_detail=None;write_mode('open')
   return {'ok':True,'reason':'Media armed'}
 def release(self,emergency=False):
  # Caller holds serial; no new admission. Normal release only native queue idle, local lease idle.
  if self.ch:
   if not exact_child(self.ch,self.identity):
    if self.ch.poll() is None:raise RuntimeError('native identity changed')
   else:
    if not emergency:
     h=validate_health(getjson(PORT,'/health'))
     if self.active or self.uncertain or h['jobs_queued']!=0 or h['jobs_in_progress']!=0:raise RuntimeError('native/local busy')
    os.killpg(self.ch.pid,signal.SIGTERM)
    try:self.ch.wait(timeout=35)
    except subprocess.TimeoutExpired:
     if not emergency:raise RuntimeError('native drain not proved')
     if not exact_child(self.ch,self.identity):raise RuntimeError('native identity changed')
     os.killpg(self.ch.pid,signal.SIGKILL);self.ch.wait(timeout=8)
   if not emergency and self.ch.returncode!=0:raise RuntimeError('native stop nonzero')
   try:os.killpg(self.ch.pid,0)
   except ProcessLookupError:pass
   else:raise RuntimeError('native process group still exists')
  if not port_refused(PORT):raise RuntimeError('native port not released')
  for _ in range(10):
   m=mem()
   if m['HugePages_Total']==23040 and m['HugePages_Free']==23040 and m['HugePages_Rsvd']==0 and m['SwapTotal']==0 and m['MemAvailable']>=3500*1024:break
   time.sleep(.5)
  else:raise RuntimeError('full release not proved')
  if list(SPILL.iterdir()):raise RuntimeError('original spill not clear')
  if self.work is not None:
   st=self.work.lstat()
   if self.work.parent!=WORK_ROOT or not self.work.name.startswith('session-') or not stat.S_ISDIR(st.st_mode) or (st.st_dev,st.st_ino)!=self.work_identity or st.st_uid!=os.geteuid():raise RuntimeError('work identity changed')
   shutil.rmtree(self.work);self.work=None;self.work_identity=None
  self.keyfile.unlink(missing_ok=True);self.key=None;self.ch=None;self.identity=None;self.profile=None;self.held.close();self.held=contextlib.ExitStack();self.low=0
 def drain(self,pico=False):
  try:
   if snapshot(bool(self.ch))['pico_running']:return {'ok':False,'reason':'Pico is active; stop Pico manually first'}
  except Exception:return {'ok':False,'reason':'Media status unavailable'}
  # Atomically close new managed HTTP admissions; already queued jobs may finish naturally.
  with self.mu:
   if self.draining:return {'ok':False,'reason':'another drain ongoing'}
   self.draining=True
  try:
   with GATE.open('rb') as gate:
    deadline=time.monotonic()+30
    while True:
     try:fcntl.flock(gate,fcntl.LOCK_EX|fcntl.LOCK_NB);break
     except BlockingIOError:
      if time.monotonic()>=deadline:raise RuntimeError('admission gate busy')
      time.sleep(.1)
    write_mode('drain')
   deadline=time.monotonic()+7200
   while time.monotonic()<deadline:
    if self.uncertain:return {'ok':False,'reason':'admitted task outcome uncertain'}
    s=snapshot(bool(self.ch))
    if s['studio_empty'] and not s['real_media_busy'] and self.serial.acquire(False):
     try:
      with self.mu:
       self.enabled=False
       if self.active or self.uncertain:raise RuntimeError('local lease unresolved')
       s=snapshot(bool(self.ch))
       if not s['studio_empty'] or s['real_media_busy']:continue
       self.release()
       write_mode('pico' if pico else 'open')
       return {'ok':True,'reason':'Media stopped, full pool released'}
     finally:self.serial.release()
    time.sleep(.5)
   raise RuntimeError('queue drain deadline')
  except Exception:
   self.fault='release_unproved';return {'ok':False,'reason':'native release unproved; new jobs closed'}
  finally:
   with self.mu:self.draining=False
 def start(self,plan,e,expected_engine=None):
  # Caller serial; Studio owns exactly this live local launch lease.
  engine=engine_verify(e) if expected_engine is None else None
  if not port_refused(PORT) or not port_refused(8080):raise RuntimeError('port occupied')
  st=SPILL.stat()
  if SPILL.is_symlink() or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700 or st.st_dev!=P(DATA_VOLUME).stat().st_dev or list(SPILL.iterdir()):raise RuntimeError('spill unqualified')
  for p in LOCKS:
   f=self.held.enter_context(p.open('r'));fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  if expected_engine is not None:
   engine=engine_verify(e)
   if engine!=expected_engine or not port_refused(PORT) or not port_refused(8080):raise RuntimeError('profile switch engine or port changed')
  s=snapshot(True)
  if not guarded_sample(s,True) or not s['studio_known']:raise RuntimeError('admission guard')
  m=mem();minimum=max(2500*1024,int(e.get('THOR_HOST_MIN_KIB',str(2500*1024)) or 2500*1024));self.minimum=minimum
  e['TELA_RAM_BUDGET']=str(budget(m['MemTotal'],m['MemAvailable'],m['HugePages_Total'],m['Hugepagesize'],m['Hugetlb'],minimum))+'mb'
  self.key=secrets.token_urlsafe(32)
  fd=os.open(self.keyfile,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,'w') as f:f.write(self.key)
  wst=WORK_ROOT.lstat()
  if not stat.S_ISDIR(wst.st_mode) or wst.st_uid!=os.geteuid() or stat.S_IMODE(wst.st_mode)!=0o700 or wst.st_dev!=P(DATA_VOLUME).stat().st_dev or list(WORK_ROOT.iterdir()):raise RuntimeError('work root unqualified or stale')
  work=P(tempfile.mkdtemp(prefix='session-',dir=WORK_ROOT));wst=work.lstat();self.work=work;self.work_identity=(wst.st_dev,wst.st_ino)
  session_spill=work/'spill';session_spill.mkdir(mode=0o700);session_work=work/'native';session_work.mkdir(mode=0o700)
  e.update(TMPDIR=str(session_spill),TELA_SPILL_DIR=str(session_spill))
  argv=[str(engine),'serve','--listen','127.0.0.1:18765','--api-key-file',str(self.keyfile),'--start-free','--idle-unload-seconds','0','--drain-timeout-s','30','--max-connections','16','--reactor-shards','1','--parse-threads','1','--io-threads','1','--max-body-mb','32','--max-queue','2','--job-ttl-s','600','--max-work-mb','512','--work-dir',str(session_work),'--models',e['THOR_STUDIO_MODELS'],'--spill-dir',str(session_spill)]
  for k,v in plan['profile']['startup']:argv.extend(['--'+k,str(v)] if k!='offline' else ['--offline='+str(v)])
  # Native logs may contain prompts, so use /dev/null; status proof via bounded health.
  self.ch=subprocess.Popen(argv,env=e,cwd=str(CFG.studio_root),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True);self.identity=pid_start(self.ch.pid);self.profile=plan['profile']
  for _ in range(30):
   if not exact_child(self.ch,self.identity):raise RuntimeError('native exited')
   try:
    h=validate_health(getjson(PORT,'/health'))
    if h.get('ready') is True and h['vram_loaded'] is False:return
   except Exception:pass
   time.sleep(1)
  raise RuntimeError('native readiness')
 def invoke(self,argv,peer,requested_engine=None):
  # Strictly before submission, unsupported can drain and return fallback; no silent rerun after submission.
  if not self.serial.acquire(False):return {'kind':'error','reason':'native broker busy'}
  sent=False;completed=False;artifact_written=False;phase='pre_admission'
  try:
   with self.mu:
    if not self.enabled:
     if self.ch or self.uncertain or self.fault:return {'kind':'error','reason':'Media draining or unavailable'}
     return {'kind':'fallback','reason':'Media residency is off'}
    if self.uncertain or self.fault:return {'kind':'error','reason':'Media unavailable'}
   if not proc_studio(peer):return {'kind':'error','reason':'invalid Studio launcher'}
   e=env_read()
   from request_mapper import map_render
   current=(ENGINE_ROOT/'current').resolve(strict=True)
   use_engine=requested_engine is not None and P(requested_engine).is_absolute() and P(requested_engine).resolve(strict=True)==current and current.name=='tela-native' and current.parents[1].name==ENGINE_RELEASE_DIR
   reason='exact native mapping/profile unavailable; safe original path'
   if '--upscaler' in argv:reason='pixel post-processing requires releasing main weights; original CLI preserved'
   elif '--latent-upscaler' in argv:reason='latent options outside the resident-qualified native mapping; original CLI preserved'
   if not use_engine:reason='selected engine not the resident-qualified R6; original CLI preserved'
   minimum=max(2500*1024,int(e.get('THOR_HOST_MIN_KIB',str(2500*1024)) or 2500*1024))
   cap=body_cap(mem()['MemAvailable'],minimum)
   if cap<1024:reason='ordinary RAM admission unavailable; original CLI preserved'
   elif '--ref' in argv and reason.startswith('exact native'):reason='reference parameter or upload exceeds resident-qualified mapping/budget; original CLI preserved'
   plan=map_render(argv,P(e['THOR_STUDIO_MODELS']),P(e['THOR_OUTPUT_ROOT']),body_limit_bytes=cap) if use_engine and cap>=1024 else None
   if plan is not None:
    exact_bytes=len(json.dumps(plan['body'],separators=(',',':')).encode())
    if exact_bytes>body_cap(mem()['MemAvailable'],minimum):
     plan=None;reason='reference/body memory admission limit; original CLI preserved'
   if plan is not None:
    out=P(plan['output']);stage=P(e['THOR_STAGING_ROOT']).resolve(strict=True)
    if out.parent.resolve()!=stage or out.exists() or out.is_symlink() or not out.name.startswith('thor-render-'):raise RuntimeError('invalid staging target')
   if plan is None:
    self.release()
    return {'kind':'fallback','reason':reason}
   transition=bool(self.ch and self.profile!=plan['profile'])
   peer_before=None
   if transition:
    peer_before=pid_start(peer)
    if peer_before is None:return {'kind':'error','reason':'launcher identity unavailable; not submitted'}
    try:self.release()
    except Exception as exc:
     # Old native release may still be in flight. Do not force-stop or replay it.
     with self.mu:self.enabled=False;self.uncertain=True;self.last_failure='profile_release:'+type(exc).__name__
     return {'kind':'error','reason':'native profile release unproved; task not submitted'}
    with self.mu:
     if self.ch is not None or self.profile is not None or self.identity is not None:
      self.enabled=False;self.uncertain=True;self.last_failure='profile_release:state_not_cleared'
      return {'kind':'error','reason':'native profile release state unproved; task not submitted'}
     if not self.enabled or self.uncertain or self.fault:return {'kind':'error','reason':'profile transition unavailable; not submitted'}
    if not proc_studio(peer) or pid_start(peer)!=peer_before:return {'kind':'error','reason':'launcher identity changed; not submitted'}
    if (ENGINE_ROOT/'current').resolve(strict=True)!=current or P(requested_engine).resolve(strict=True)!=current:raise RuntimeError('profile switch engine changed')
    if len(json.dumps(plan['body'],separators=(',',':')).encode())>body_cap(mem()['MemAvailable'],minimum):return {'kind':'error','reason':'profile transition body admission blocked; not submitted'}
    self.start(plan,e,expected_engine=current)
   elif not self.ch:self.start(plan,e)
   if e.get('THOR_LIFECYCLE_MODULE'):
    import sys
    sys.path.insert(0,e['THOR_LIFECYCLE_MODULE'])
    from product_lifecycle import Lifecycle
    Lifecycle().preflight(frames=plan['frames'],kind='video' if plan['frames']>1 else 'image')
   s=snapshot(True)
   if not guarded_sample(s) or s['ram_mib']<3500 or not s['studio_known'] or not exact_child(self.ch,self.identity) or not proc_studio(peer) or transition and pid_start(peer)!=peer_before:raise RuntimeError('guard or launcher identity')
   endpoint=plan['endpoint'];body=plan['body']
   if endpoint not in ('/v1/videos','/v1/images/generations'):raise RuntimeError('native route bound')
   if len(json.dumps(body,separators=(',',':')).encode())>body_cap(mem()['MemAvailable'],minimum):
    if transition:raise RuntimeError('profile transition body admission blocked')
    self.release();return {'kind':'fallback','reason':'reference/body memory admission limit; original CLI preserved'}
   with self.mu:
    if not self.enabled or transition and (self.uncertain or self.fault):return {'kind':'error','reason':'new admissions closed'}
    self.active=True;self.peer=(peer,pid_start(peer))
   # Execute only once even if timeout/disconnect. Image API synchronous and local lease remains active.
   sent=True;phase='submit'
   code,raw=http(PORT,'POST',endpoint,body,self.key,timeout=7200 if endpoint=='/v1/images/generations' else 15)
   d=json.loads(raw)
   if endpoint=='/v1/videos':
    job=d.get('id')
    if code!=202 or not isinstance(job,str) or not re.fullmatch(r'vid_[A-Za-z0-9_-]+',job):raise RuntimeError('video submit outcome')
    path='/v1/videos/'+job;phase='poll_video'
    start=time.monotonic()
    while True:
     if not exact_child(self.ch,self.identity) or self.fault or not proc_studio(peer):raise RuntimeError('native guard, cancellation, or launcher ended')
     code,raw=http(PORT,'GET',path,key=self.key);d=json.loads(raw)
     if code!=200:raise RuntimeError('native status')
     if d.get('status')=='completed':completed=True;break
     if d.get('status') not in ('queued','in_progress') or time.monotonic()-start>7200:raise RuntimeError('native terminal failure or timeout')
     time.sleep(.25)
    path+='/content'
   elif endpoint=='/v1/images/generations':
    phase='parse_still'
    if code!=200 or not isinstance(d.get('data'),list) or len(d['data'])!=1:raise RuntimeError('native still outcome')
    u=urllib.parse.urlsplit(d['data'][0].get('url',''))
    if u.scheme!='http' or u.netloc!='127.0.0.1:18765' or u.query or u.fragment or not re.fullmatch(r'/v1/images/img_[A-Za-z0-9_-]+/content',u.path):raise RuntimeError('native artifact identity')
    path=u.path;completed=True
   else:raise RuntimeError('unknown endpoint')
   if not proc_studio(peer) or self.fault:raise RuntimeError('cancelled or guard stopped')
   phase='artifact_download';stream_artifact(path,out,self.key);artifact_written=True
   if endpoint=='/v1/videos':
    phase='artifact_delete'
    code,_=http(PORT,'DELETE',path.removesuffix('/content'),key=self.key)
    if code not in (200,204):raise RuntimeError('native artifact delete unproved')
   phase='resident_health'
   h=None
   for _ in range(6):
    try:
     h=validate_health(getjson(PORT,'/health'))
     if h['vram_loaded']:break
    except (ValueError,OSError,TimeoutError):h=None
    time.sleep(.5)
   if h is None or not h['vram_loaded']:raise RuntimeError('native loaded state unavailable')
   return {'kind':'ok','resident':True,'native_renders':h['renders'],'output_size':plan['output_size']}
  except Exception as exc:
   if sent:
    detail=phase+':'+type(exc).__name__
    if self.guard_detail:detail+='; '+self.guard_detail
    with self.mu:self.uncertain=not completed;self.enabled=False;self.fault='native_outcome_unproved';self.last_failure=detail
    # A complete downloaded artifact belongs to this exact native job. Preserve it for original launcher ffprobe,
    # but close residence and stop own process safely if cleanup/health wasn't proved. Never resubmit.
    if completed and artifact_written:
     return {'kind':'ok','resident':False,'cleanup_pending':True,'reason':'native artifact copied; '+detail+'; residency unproved','output_size':plan['output_size']}
    return {'kind':'error','reason':('native render completed; ' if completed else 'native submitted; ')+detail+'; not replayed'}
   with self.mu:self.enabled=False
   try:self.release(emergency=True)
   except Exception:self.fault='release_unproved'
   return {'kind':'error','reason':'resident admission blocked; original task not replayed'}
  finally:
   with self.mu:self.active=False;self.peer=None
   self.serial.release()
 def monitor(self):
  guard_since=None
  while not self.stop_ev.wait(1):
   if not self.ch:
    guard_since=None
    continue
   s=None
   try:
    s=snapshot(True,self.low,self.minimum);self.low=s['low_count']
    if self.fault or not guarded_sample(s) or not s['studio_known'] or not exact_child(self.ch,self.identity) or self.peer and (pid_start(self.peer[0])!=self.peer[1] or not proc_studio(self.peer[0])):raise RuntimeError('guard')
    guard_since=None
   except Exception as ex:
    with self.mu:
     note=str(ex) if isinstance(ex,ThermalReadError) else thermal_guard_detail(s['temps']) if s is not None else None
     if note and self.guard_detail is None:
      self.guard_detail=note;self.last_failure=note
      print('Thor guard: '+note+' epoch='+str(round(time.time(),3)),flush=True)
     self.fault=self.fault or 'resource_guard';self.enabled=False
     if guard_since is None:guard_since=time.monotonic()
    # Original guard semantics: signal only the exact managed native process.
    if exact_child(self.ch,self.identity):
     try:os.killpg(self.ch.pid,signal.SIGKILL if time.monotonic()-guard_since>15 else signal.SIGTERM)
     except ProcessLookupError:pass
    elif not self.active and self.serial.acquire(False):
     try:
      with self.mu:
       note=self.fault
       self.release(emergency=True)
       self.last_failure=self.guard_detail or note;self.guard_detail=None;self.fault=None;self.uncertain=False;self.enabled=False
       if not self.draining:write_mode('open')
     except Exception:
      self.fault='release_unproved'
     finally:self.serial.release()
class Handler(socketserver.BaseRequestHandler):
 def handle(self):
  try:
   pid,uid,gid=struct.unpack('3i',self.request.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
   self.request.settimeout(15);d=recv(self.request);op=d.get('op');b=self.server.broker
   if uid==0 and set(d)=={'op'} and op in ('status','arm','drain','drain_for_pico'):
    result=b.state() if op=='status' else b.drain(True) if op=='drain_for_pico' else getattr(b,op)()
   elif uid==os.geteuid() and proc_studio(pid) and set(d)=={'op','argv','engine'} and isinstance(d['engine'],str) and op=='render' and isinstance(d['argv'],list) and len(d['argv'])<=256 and all(isinstance(x,str) for x in d['argv']):
    result=b.invoke(d['argv'],pid,d['engine'])
   else:result={'kind':'error','reason':'IPC denied'}
   send(self.request,result)
  except (OSError,ValueError,EOFError):pass
class Server(socketserver.ThreadingUnixStreamServer):
 daemon_threads=True
def main():
 if os.geteuid()==0 or not RUN.is_dir() or RUN.is_symlink() or RUN.stat().st_uid!=os.geteuid() or stat.S_IMODE(RUN.stat().st_mode)!=0o700:raise RuntimeError('invalid service identity')
 fd=os.open(GATE,os.O_CREAT|os.O_NOFOLLOW|os.O_RDWR,0o600);os.close(fd)
 write_mode('pico' if not port_refused(8080) else 'open')
 b=Broker()
 with Server(str(SOCK),Handler) as s:
  s.broker=b;os.chmod(SOCK,0o600)
  t=threading.Thread(target=b.monitor,daemon=True);t.start()
  s.serve_forever()
if __name__=='__main__':main()
