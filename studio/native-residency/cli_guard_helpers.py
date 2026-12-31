"""Portable reference for an already-qualified managed native CLI launcher. No machine paths or credentials."""
import os,stat,tempfile,re,time
from pathlib import Path
from serve_safety import mem
def begin_owned_spill(root):
 # The original native spill scanner sweeps run_<pid>_*; isolate each new CLI invocation.
 # Unknown pre-existing debris must not be hidden or swept by this new task.
 if list(root.iterdir()):raise RuntimeError('Protected DATA spill root has unresolved prior entries')
 path=Path(tempfile.mkdtemp(prefix='cli-job-',dir=root))
 st=path.lstat()
 return path,(st.st_dev,st.st_ino,st.st_uid)
def reap_owned_spill(path,identity,child,read_mem=mem,delay=time.sleep,group_probe=os.killpg):
 if path is None:return True
 if path.is_symlink() or not path.is_dir():return False
 st=path.lstat()
 if (st.st_dev,st.st_ino,st.st_uid)!=identity or st.st_uid!=os.geteuid() or st.st_mode&0o777!=0o700:return False
 # Wait only for proven native process-group exit and complete pool return. Never sweep a live/unknown PID.
 for _ in range(10):
  gone=child is None or child.poll() is not None
  if gone and child is not None:
   try:group_probe(child.pid,0);gone=False
   except ProcessLookupError:pass
   except OSError:return False
  m=read_mem()
  if gone and m.get('HugePages_Total')==23040 and m.get('HugePages_Free')==23040 and m.get('HugePages_Rsvd')==0 and m.get('SwapTotal')==0:break
  delay(.5)
 else:return False
 # Native SpillSession uses run_<pid>_<seq>_<ns>/shard_<n>.spill and an empty .writable probe.
 # Only the current child and its private lease are eligible. No traversal, symlinks or hard-links.
 entries=[]
 for d in path.iterdir():
  if child is None or not re.fullmatch(r'run_'+str(child.pid)+r'_[0-9]+_[0-9]+',d.name):return False
  ds=d.lstat()
  if d.is_symlink() or not d.is_dir() or ds.st_uid!=st.st_uid or ds.st_dev!=st.st_dev:return False
  files=[]
  for f in d.iterdir():
   fs=f.lstat()
   if not (re.fullmatch(r'shard_[0-9]+[.]spill',f.name) or f.name=='.writable' and fs.st_size==0):return False
   if not stat.S_ISREG(fs.st_mode) or fs.st_nlink!=1 or fs.st_uid!=st.st_uid or fs.st_dev!=st.st_dev:return False
   files.append((f,fs.st_ino))
  entries.append((d,ds.st_ino,files))
 # Guard against late mutation after validation. These are the same reproducible native temporary shards.
 if path.lstat().st_ino!=identity[1]:return False
 for d,inode,files in entries:
  if d.lstat().st_ino!=inode or any(f.lstat().st_ino!=i for f,i in files):return False
 for d,inode,files in entries:
  for f,i in files:f.unlink()
  d.rmdir()
 path.rmdir()
 return True
def managed_temperature_status(root=Path('/sys/class/thermal'),limit=85000):
 required={'tj-thermal','cpu-thermal','gpu-thermal'};values={k:[] for k in sorted(required)}
 reason='';sensor='';sample=time.monotonic()
 try:
  for p in sorted(root.glob('thermal_zone*/temp')):
   sensor=p.parent.name
   kind=(p.parent/'type').read_text().strip()
   if kind in required:values[kind].append(int(p.read_text()))
 except (OSError,ValueError) as e:reason='sensor read '+sensor+' '+type(e).__name__
 if not reason and not all(values.values()):reason='sensor missing '+','.join(k for k,v in values.items() if not v)
 if not reason and any(v>=limit for g in values.values() for v in g):reason='threshold >='+str(limit)+'mC'
 return not reason,{'reason':reason,'milli_c':values,'monotonic_s':round(sample,3),'epoch_s':round(time.time(),3)}
def managed_temperature_safe(root=Path('/sys/class/thermal')):
 return managed_temperature_status(root)[0]
