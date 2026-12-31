"""Root-owned manual qualification for the optional native Serve bridge.
No deployment-specific identity, model name, credential or path is bundled.
"""
import json,os,re,stat
from pathlib import Path
from types import SimpleNamespace
PATH_KEYS={'engine_root','launcher','studio_root','runtime_dir','data_volume','output_volume','spill_dir','work_root','gpu_lock','pipeline_lock'}
TEXT_KEYS={'engine_sha','checkpoint','text_encoder','release_dir','studio_service','broker_service'}
def load():
 p=Path(os.environ['THOR_RESIDENT_CONFIG'])
 if not p.is_absolute():raise ValueError('qualification path must be absolute')
 for q in (p,*p.parents):
  st=q.lstat()
  if q.is_symlink() or st.st_uid!=0 or st.st_mode&0o022:raise PermissionError('qualification owner/mode')
 if not stat.S_ISREG(p.lstat().st_mode) or p.stat().st_size>16384:raise ValueError('qualification file')
 d=json.loads(p.read_text())
 if set(d)!=PATH_KEYS|TEXT_KEYS|{'uid'}:raise ValueError('qualification schema')
 for k in PATH_KEYS:
  v=Path(d[k])
  if not v.is_absolute() or '..' in v.parts:raise ValueError('absolute path required')
  d[k]=v
 if not re.fullmatch('[a-f0-9]{64}',d['engine_sha']):raise ValueError('signed engine SHA required')
 for k in ('checkpoint','text_encoder'):
  if not re.fullmatch(r'[A-Za-z0-9_.-]+\.safetensors',d[k]):raise ValueError('qualified model basename required')
 for k in ('release_dir','studio_service','broker_service'):
  if not re.fullmatch(r'[A-Za-z0-9_.-]+',d[k]):raise ValueError('invalid fixed identity')
 if type(d['uid']) is not int or d['uid']<=0 or d['gpu_lock']==d['pipeline_lock']:raise ValueError('identity or shared locks')
 return SimpleNamespace(**d)
CFG=load()
