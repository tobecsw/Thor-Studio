
from __future__ import annotations
import base64,hashlib,json,math,os,re,stat,struct
from pathlib import Path
from profile_config import CFG
ENGINE=CFG.engine_sha
CHECKPOINT=CFG.checkpoint
TEXT=CFG.text_encoder
QUANT=('dit=int8','attn=fp8','text=nvfp4','vae-video-dec=int8')
MIME={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.mp4':'video/mp4','.mov':'video/quicktime','.wav':'audio/wav','.mp3':'audio/mpeg','.flac':'audio/flac'}
# Native engine/options.cpp 512-554 and models/h3/options.cpp 667-730: H::allow.
# Conservative subset; options that require separate media semantics or unqualified modes fall back.
SCALARS={'sampler','steps','knots','shift','window-frames','window-overlap','window-rope','window-blend','prefix-noise-aug','guide-megapixels','sheet-megapixels','ref-tokens','ref-vlm-drop','remake','pins','keyframe-until','denoise','diff-diffusion','facefix','guidance','slg','spark','spark-warmup','spark-min-rows','spark-topk','spark-tau','spark-reblock-reuse','step-cache','step-cache-thresh','step-cache-alpha','swiglu-quant','reuse-schedule','reuse','reuse-blocks','reuse-anchor','ref-cache','spectral'}
GLOBALS={'checkpoint','models','text-encoder','quant','device','vram-budget','cuda-graph','preload-codecs','image-vae','video-vae','video-vae-decode','audio-vae','gpu-limit','qkv-chunk','refiner-residency'}
TOP={'prompt','prompt-neg','size','frames','seed','cfg','crf','pix-fmt','video-codec','video-preset','preview'}
REPEAT={'ref','lora','refmod','quant'}
ALLOWED=GLOBALS|SCALARS|TOP|REPEAT|{'-o','audio','first-frame','last-frame','latent-upscaler'}
MAX_PROMPT=1024*1024
class Unsupported(ValueError):pass
def need(v):
 if not v:raise Unsupported()
def inside(raw,root):
 root=Path(root).resolve(strict=True);p=Path(raw)
 if not p.is_absolute():p=root/p
 p=p.resolve(strict=True);need(p!=root and p.is_relative_to(root));return p
def media_path(raw,root):
 p=inside(raw,root);rel=p.relative_to(Path(root).resolve())
 need(rel.parts[0] in ('uploads','images','videos','swaps','upscales','cache'))
 need(p.suffix.lower() in MIME);return p
def read_file(p,limit):
 st=p.stat();need(stat.S_ISREG(st.st_mode) and 0<st.st_size<=limit)
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 try:
  after=os.fstat(fd);need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns))
  with os.fdopen(fd,'rb',closefd=False) as f:data=f.read(limit+1)
  check=os.fstat(fd);need((after.st_size,after.st_mtime_ns)==(check.st_size,check.st_mtime_ns) and len(data)==st.st_size)
  return data
 finally:os.close(fd)
def prompt_arg(raw,root):
 if raw.startswith('@'):
  p=inside(raw[1:],root);rel=p.relative_to(Path(root).resolve())
  need(rel.parts[0]=='cache' and p.name.endswith('_prompt.txt'))
  raw=read_file(p,MAX_PROMPT).decode('utf-8-sig')
 need(not raw.startswith('@') and len(raw.encode())<=MAX_PROMPT and '\x00' not in raw)
 return raw
def media_uri(raw,root,remaining):
 p=media_path(raw,root);mime=MIME[p.suffix.lower()]
 need(remaining>128 and ((p.stat().st_size+2)//3)*4+len(mime)+20<=remaining)
 data=read_file(p,min(remaining*3//4,p.stat().st_size))
 return 'data:'+mime+';base64,'+base64.b64encode(data).decode('ascii'),mime
def reference(raw,root,remaining):
 # Match native parse_ref_entry reverse suffix parse, preserve ordinal/type order.
 suffix={};base=raw
 while ':' in base:
  left,right=base.rsplit(':',1);low=right.lower()
  if low=='prompt':k,v='prompt_only',True
  elif low in ('match','max') or re.fullmatch(r'(?:[1-9]\d*x[1-9]\d*|(?:\d+(?:\.\d+)?|\.\d+)mp)',low):
   if low.endswith('mp'):need(float(low[:-2])>0)
   k,v='size',right
  elif re.fullmatch(r'[wW][0-9,-]+',right):k,v='window',right[1:]
  else:break
  need(k not in suffix);suffix[k]=v;base=left
 # Never let an unparsed colon modifier become a local path alias.
 need(':' not in Path(base).name)
 data,mime=media_uri(base,root,remaining)
 if mime.startswith('audio/'):need(not suffix)
 if mime.startswith('video/') and 'size' in suffix:need(suffix['size'].lower().endswith('mp'))
 return dict(data=data,**suffix)
def asset(raw,models,folder,exact=None,allow_alias=False):
 # Native HTTP bare IDs are safe only after exact model-root identity check.
 base=Path(raw)
 if base.is_absolute():
  p=inside(raw,Path(models)/folder);need(p.parent==Path(models,folder).resolve())
 else:
  need(base.name==raw and '/' not in raw and '\\' not in raw)
  p=Path(models,folder,raw)
  if allow_alias and not p.exists() and not raw.endswith('.safetensors'):p=Path(models,folder,raw+'.safetensors')
  p=p.resolve(strict=True);need(p.parent==Path(models,folder).resolve())
 need(p.is_file() and (exact is None or p.name==exact))
 return p.name
def suffixed_asset(raw,models,folder):
 if raw.lower() in ('none','off'):return raw.lower()
 # Linux paths contain no drive prefix; reject malformed suffix and keep actual ordered values verbatim.
 parts=raw.split(':');need(1<=len(parts)<=3)
 name=asset(parts[0],models,folder,allow_alias=True)
 if len(parts)>1:
  f=float(parts[1]);need(math.isfinite(f))
  if folder=='refmods':need(0<=f<=1)
 if len(parts)>2:
  if folder=='loras':need(parts[2] in ('fold','branch','ref'))
  else:need(parts[2].isdigit() and 1<=int(parts[2])<=10)
 return ':'.join([name,*parts[1:]])
LATENT_3DCONV='minimax_h3_latent_upscaler_3d_conv_v1_bf16.safetensors'
def float32(v):
 return struct.unpack('f',struct.pack('f',float(v)))[0]
def latent_model(raw,models):
 name=asset(raw,models,'latent_upscale_models',allow_alias=True)
 p=Path(models,'latent_upscale_models',name)
 check=p.stat();need(check.st_size>=1024*1024)
 with p.open('rb') as f:
  n=struct.unpack('<Q',f.read(8))[0];need(0<n<=2*1024*1024 and 8+n<=check.st_size)
 # Reuse Studio upstream weights metadata validation, not a parallel scanner.
 from studio.catalog.headers import inspect_latent_upscaler_header,_read_safetensors_header
 info=inspect_latent_upscaler_header(p);need(info.get('valid') is True and info.get('is_latent_upscaler') is True)
 header,_=_read_safetensors_header(p);need(isinstance(header,dict))
 after=p.stat();need((check.st_dev,check.st_ino,check.st_size,check.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns))
 residual=('spatial_residual.depthwise.weight','spatial_residual.depthwise.bias','spatial_residual.pointwise.weight','spatial_residual.pointwise.bias')
 tao=any(k in header for k in residual);need(not tao or all(k in header for k in residual))
 return name,tao
def latent_mapping(opts,models,size):
 if 'latent-upscaler' not in opts:return None,size
 need(not any(k in opts for k in ('remake','facefix','canvas','mask','extend','resume-step','stop-after-step','controlnet','upscaler')))
 need(int(opts.get('frames',['1'])[0])>1)
 need('audio' not in opts or opts['audio'][0] in ('generate','none','forced'))
 raw=opts['latent-upscaler'][0];parts=raw.split(':');same=parts[0].lower() in ('none','off')
 name,tao=(parts[0].lower(),False) if same else latent_model(parts[0],models)
 split=None;target=None;sigma=None;denoise=None;steps=None;sampler=None;spark=None
 w,h=map(int,size.split('x'))
 for tok in parts[1:]:
  low=tok.lower()
  if re.fullmatch(r'[1-9]\d*\+[1-9]\d*',tok):
   need(split is None and not same and not tao);split=tuple(map(int,tok.split('+')));need(all(1<=x<=1000 for x in split))
  elif re.fullmatch(r'x(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)',low):
   need(target is None and not same);scale=float32(tok[1:]);need(math.isfinite(scale) and 1<scale<=4)
   target=tuple(max(32,round(v*scale/32)*32) for v in (w,h))
  elif re.fullmatch(r'size=[1-9]\d*x[1-9]\d*',low):
   need(target is None and not same);target=tuple(map(int,low[5:].split('x')));need(all(0<v<=2147483616 and v%32==0 for v in target))
  elif re.fullmatch(r'split=(?:0?\.[0-9]+)',low):
   need(sigma is None);sigma=float32(tok[6:]);need(0<sigma<1)
  elif re.fullmatch(r'denoise=(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)',low):
   need(denoise is None);denoise=float32(tok[8:]);need(0<denoise<=1)
  elif re.fullmatch(r'steps=[1-9]\d*',low):
   need(steps is None);steps=int(tok[6:]);need(1<=steps<=1000)
  elif low in ('sampler=euler','sampler=heun'):
   need(sampler is None);sampler=low
  elif re.fullmatch(r'spark[-_]warmup=(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)',low):
   need(spark is None);spark=float32(tok.split('=')[1]);need(0<=spark<=1)
  else:raise Unsupported()
 if target is None:target=(w,h) if same else (w*2,h*2) # current signed R6 default scale=2; Studio omits :x2.
 need(all(0<v<=2147483616 for v in target))
 need(not same or denoise is not None)
 need(sigma is None or split is not None)
 need(not (split and (denoise is not None or steps is not None)))
 if tao:need(split is None and (steps is None or steps in (1,2)))
 elif steps is not None:need(denoise is not None)
 need((sampler is None and spark is None) or split is not None or denoise is not None)
 if split is not None:
  need('denoise' not in opts or float32(opts['denoise'][0])>=1-1e-6)
  if 'knots' in opts:
   knots=[float32(x) for x in opts['knots'][0].split(',')]
   need(len(knots)==sum(split)+1 and all(math.isfinite(x) for x in knots) and 0<=knots[-1]<knots[0]<=1 and all(a>b for a,b in zip(knots,knots[1:])))
   if sigma is not None:need(sigma<knots[split[0]-1])
  else:
   need(int(opts.get('steps',['0'])[0])==sum(split) and sigma is None)
  need('window-frames' not in opts or int(opts['window-frames'][0])<=0)
 return ':'.join([name,*parts[1:]]),'x'.join(map(str,target))
def resident_output_size(cmd,models):
 opts,_=parse(cmd);size=opts['size'][0]
 return latent_mapping(opts,models,size)[1]
def parse(cmd):
 need(isinstance(cmd,(list,tuple)) and cmd and cmd[0]=='render')
 opts={};ordered=[]
 for i in range(1,len(cmd),2):
  need(i+1<len(cmd) and isinstance(cmd[i],str) and isinstance(cmd[i+1],str))
  k=cmd[i]
  if k!='-o':need(k.startswith('--') and '=' not in k);k=k[2:]
  need(k in ALLOWED and (k in REPEAT or k not in opts))
  v=cmd[i+1];need((v or k=='prompt-neg') and '\x00' not in v)
  opts.setdefault(k,[]).append(v);ordered.append((k,v))
 return opts,ordered
def map_render(cmd,models,output_root,body_limit_bytes=8*1024*1024):
 try:
  opts,ordered=parse(cmd);one=lambda k,d=None:opts[k][0] if k in opts else d
  models=Path(models).resolve(strict=True);outroot=Path(output_root).resolve(strict=True)
  need(isinstance(body_limit_bytes,int) and 1024<=body_limit_bytes<=64*1024*1024)
  raw=one('-o');need(raw is not None)
  out=Path(raw)
  if not out.is_absolute():out=outroot/out
  out=out.parent.resolve(strict=True)/out.name
  need(out.is_relative_to(outroot) and out!=outroot and not out.exists() and not out.is_symlink())
  size=one('size','');need(re.fullmatch(r'[1-9]\d*x[1-9]\d*',size) and all(int(n)%32==0 for n in size.split('x')))
  frames=int(one('frames','1'));need(frames>=1)
  latent,output_size=latent_mapping(opts,models,size)
  image=frames==1
  need(out.suffix.lower() in (('.png',) if image else ('.mp4',)))
  need(asset(one('checkpoint',''),models,'diffusion_models',CHECKPOINT)==CHECKPOINT)
  if one('models'):need(Path(one('models')).resolve(strict=True)==models)
  need(asset(one('text-encoder',''),models,'text_encoders',TEXT)==TEXT)
  quant=opts.get('quant',[]);need(len(quant)==len(QUANT) and set(quant)==set(QUANT) and one('device','0')=='0' and one('vram-budget','').lower()=='40gb' and one('cuda-graph','') in ('on','auto') and one('preload-codecs','off')=='off')
  need(one('image-vae','auto')=='auto') # tested signed FL2VA profile
  # Exact startup profile: optional denied HTTP flags are included, never passed via HTTP.
  # Studio emits dit first, explicit VAE paths before VAE quant, then independent attention/text groups.
  # Do not canonicalize a late explicit VAE: native h3 options parsing can change decode precision.
  dec_index=next(i for i,(k,v) in enumerate(ordered) if k=='quant' and v=='vae-video-dec=int8')
  startup=[['checkpoint',CHECKPOINT],['quant','dit=int8'],['text-encoder',TEXT]]
  for k in ('video-vae','video-vae-decode','audio-vae'):
   if one(k):
    if k in ('video-vae','video-vae-decode'):need(next(i for i,(name,_) in enumerate(ordered) if name==k)<dec_index)
    name=asset(one(k),models,'vae')
    startup.append([k,name])
  startup += [['quant','vae-video-dec=int8'],['quant','attn=fp8'],['quant','text=nvfp4'],['device','0'],['vram-budget','40gb'],['cuda-graph',one('cuda-graph')],['preload-codecs','off'],['image-vae','auto'],['offline','on']]
  for k in ('gpu-limit','qkv-chunk','refiner-residency'):
   if one(k):startup.append([k,one(k)])
  profile={'engine':ENGINE,'startup':startup}
  profile['sha']=hashlib.sha256(json.dumps(profile,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  # startup LoRA deliberately absent; clear before each request then exact ordered explicit list.
  options=['lora=none']
  body={'model':CHECKPOINT,'prompt':prompt_arg(one('prompt',''),outroot),'size':size}
  need(bool(body['prompt']))
  if one('prompt-neg') is not None:body['prompt_neg']=prompt_arg(one('prompt-neg'),outroot)
  seed=one('seed');need(seed is not None and re.fullmatch(r'-1|[0-9]+',seed))
  body['seed']=int(seed)
  cfg=one('cfg');need(cfg is not None)
  body['cfg']=float(cfg);need(math.isfinite(body['cfg']) and body['cfg']>=0)
  if not image:
   body['frames']=frames
   body['preview']=False if one('preview','off')=='off' else one('preview')
   need(body['preview'] is False or isinstance(body['preview'],str))
   if one('crf') is not None:body['crf']=int(one('crf'));need(0<=body['crf']<=51)
   for key in ('pix-fmt','video-codec','video-preset'):
    if one(key) is not None:body[key.replace('-','_')]=one(key)
  else:
   need(one('preview','off')=='off' and not any(k in opts for k in ('crf','pix-fmt','video-codec','video-preset')))
   body.update(n=1,stream=False,response_format='url',output_format={'.png':'png','.jpg':'jpeg','.jpeg':'jpeg','.webp':'webp'}[out.suffix.lower()])
  # Original launcher removes steps when knots present. No other overrides are synthesized.
  need('sampler' in opts and ('steps' in opts or 'knots' in opts))
  refs=[]
  def remaining():return body_limit_bytes-len(json.dumps(dict(body,options=options,refs=refs),ensure_ascii=False,separators=(',',':')).encode())
  for k,v in ordered:
   if k=='ref':refs.append(reference(v,outroot,remaining()))
   elif k=='lora':options.append(k+'='+suffixed_asset(v,models,'loras'))
   elif k=='refmod':options.append(k+'='+suffixed_asset(v,models,'refmods'))
   elif k=='latent-upscaler':options.append(k+'='+latent)
   elif k in ('first-frame','last-frame'):
    need(not image)
    uri,mime=media_uri(v,outroot,remaining());need(mime.startswith('image/'))
    options.append(k+'='+uri)
   elif k=='audio':
    # audio path/time tricks are not mapped without dedicated proof.
    need(v in ('generate','none','forced') or re.fullmatch(r'forced:[0-9.ms]+-[0-9.ms]+',v))
    if image:need(v=='none')
    options.append('audio='+v)
   elif k in SCALARS:
    if not (k=='steps' and 'knots' in opts):options.append(k+'='+v)
  if image and 'audio' not in opts:options.append('audio=none')
  if not image:need('audio' in opts)
  if refs:body['refs']=refs
  body['options']=options
  need(len(json.dumps(body,ensure_ascii=False,separators=(',',':')).encode())<=body_limit_bytes)
  return {'profile':profile,'body':body,'endpoint':'/v1/images/generations' if image else '/v1/videos','size':size,'output_size':output_size,'frames':frames,'format':out.suffix.lower().lstrip('.'),'output':str(out),'required_body_bytes':len(json.dumps(body,ensure_ascii=False,separators=(',',':')).encode())}
 except (Unsupported,ValueError,TypeError,AttributeError,KeyError,OSError,OverflowError,UnicodeError,struct.error,ImportError):
  return None
