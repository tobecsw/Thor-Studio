from pathlib import Path as P
import socket,os,json,re,http.client as http_client
from pathlib import Path
PORT=18765
HOST="127.0.0.1"
from profile_config import CFG
LOCKS=(CFG.gpu_lock,CFG.pipeline_lock)
def pid_start(pid):
 try:return P(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]
 except OSError:return None

def lock_snapshot(paths=LOCKS):
 rows=P('/proc/locks').read_text().splitlines();out=[]
 for p in paths:
  st=p.stat();k=(os.major(st.st_dev),os.minor(st.st_dev),st.st_ino);owners=[]
  for l in rows:
   a=l.split()
   if len(a)>=8 and a[1:4]==['FLOCK','ADVISORY','WRITE']:
    d=a[5].split(':')
    if (int(d[0],16),int(d[1],16),int(d[2]))==k:owners.append(int(a[4]))
  out.append((k,tuple(owners)))
 return tuple(out)

def port_refused(port):
 with socket.socket() as s:
  s.settimeout(.5);return s.connect_ex((HOST,port))==111

def http(port,method,path,body=None,key=None,max_bytes=1024**2,timeout=3):
 # No external hosts, DNS, proxies, redirects or retries; only direct loopback.
 if port not in (PORT,8081,8902):raise ValueError('forbidden port')
 if not (path.startswith('/') and not path.startswith('//') and '\r' not in path and '\n' not in path):raise ValueError('bad path')
 if port==PORT and not (path in ('/health','/readyz','/livez','/v1/videos','/v1/images/generations') or re.fullmatch(r'/v1/videos/vid_[A-Za-z0-9_-]+(?:/content)?|/v1/images/img_[A-Za-z0-9_-]+/content',path)):raise ValueError('forbidden native route')
 if port in (8081,8902) and (method!='GET' or path not in ('/health','/api/queue')):raise ValueError('forbidden health route')
 headers={'Content-Type':'application/json'} if body is not None else {}
 if key:headers['Authorization']='Bearer '+key
 raw=None if body is None else json.dumps(body,separators=(',',':')).encode()
 conn=http_client.HTTPConnection(HOST,port,timeout=timeout)
 try:
  conn.request(method,path,body=raw,headers=headers)
  r=conn.getresponse();data=r.read(max_bytes+1)
  if len(data)>max_bytes:raise ValueError('response limit')
  return r.status,data
 finally:conn.close()

def getjson(port,path):
 code,raw=http(port,'GET',path)
 if code!=200:raise ValueError('health unknown')
 return json.loads(raw)

def mem():
 return {x.split(':')[0]:int(x.split()[1]) for x in P('/proc/meminfo').read_text().splitlines() if len(x.split())>1 and x.split()[1].isdigit()}

def disk(p):
 z=os.statvfs(p);return z.f_bavail*z.f_frsize

def validate_health(h,expected_idle=True):
 if h.get('ok') is not True or h.get('version')!='0.6.3' or h.get('idle_unload_seconds')!=0 or not isinstance(h.get('residency'),dict) or h['residency'].get('preload_requested') is not False or type(h.get('vram_loaded')) is not bool or type(h.get('renders')) is not int:raise ValueError('native health unknown')
 if expected_idle and (h.get('jobs_queued')!=0 or h.get('jobs_in_progress')!=0):raise ValueError('native queue busy')
 return h
