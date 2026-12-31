from test_config import install
install()

import tempfile,pathlib,base64,json,hashlib
from request_mapper import *
P=pathlib.Path;N=0
def yes(v):
 global N
 assert v;N+=1
with tempfile.TemporaryDirectory(dir='/run') as d:
 d=P(d);m=d/'models';o=d/'out';m.mkdir();o.mkdir()
 for k in ('diffusion_models','text_encoders','loras','refmods','vae'):(m/k).mkdir()
 for k in ('uploads','images','videos','cache'):(o/k).mkdir()
 for k,name in [('diffusion_models',CHECKPOINT),('text_encoders',TEXT),('loras','first.safetensors'),('loras','second.safetensors'),('refmods','ref.safetensors'),('vae','v.safetensors')]: (m/k/name).write_bytes(b'x')
 a=o/'uploads/a.png';b=o/'uploads/b.jpg';c=o/'uploads/c.webp';v=o/'uploads/clip.mp4';w=o/'uploads/sound.wav'
 for f,data in ((a,b'one'),(b,b'two'),(c,b'three'),(v,b'video'),(w,b'audio')):f.write_bytes(data)
 prompt=o/'cache/vid_123_prompt.txt';prompt.write_text('synthetic prompt',encoding='utf-8')
 neg=o/'cache/vid_neg_123_prompt.txt';neg.write_text('synthetic negative')
 other=d/'outside.png';other.write_bytes(b'private')
 link=o/'uploads/link.png';link.symlink_to(other)
 dst=o/'videos/test.mp4'
 base=['render','--checkpoint',CHECKPOINT,'--text-encoder',TEXT]
 for q in QUANT:base+=['--quant',q]
 base+=['--cuda-graph','on','--vram-budget','40gb','--preload-codecs','off','--models',str(m),'--device','0','--size','480x832','--frames','56','--steps','8','--sampler','euler','--cfg','1','--shift','12/3','--seed','64231','--audio','generate','--prompt','@'+str(prompt),'--prompt-neg','@'+str(neg),'-o',str(dst)]
 def run(extra=(),source=None,limit=8*1024**2):return map_render((source or base)+list(extra),m,o,limit)
 r=run();yes(r is not None);yes(r['body']['prompt']=='synthetic prompt' and r['body']['prompt_neg']=='synthetic negative');yes(r['endpoint']=='/v1/videos' and r['frames']==56 and r['output']==str(dst) and 'out' not in r['body'])
 # Actual Studio compiler quant order, exact independent groups and explicit VAE before decode quant.
 canonical=base.copy()
 for i,k in enumerate(canonical[:-1]):
  if k=='--quant':pass
 qidx=[i for i,x in enumerate(canonical) if x=='--quant']
 for idx,value in zip(qidx,('dit=int8','vae-video-dec=int8','attn=fp8','text=nvfp4')):canonical[idx+1]=value
 real=run(source=canonical);yes(real is not None and real['profile']==r['profile'])
 reordered=canonical.copy();position=reordered.index('vae-video-dec=int8')-1
 reordered[position:position]=['--video-vae','v.safetensors','--video-vae-decode','v.safetensors']
 vae=run(source=reordered);yes(vae is not None and vae['profile']!=real['profile'])
 start=vae['profile']['startup'];yes(start.index(['video-vae-decode','v.safetensors'])<start.index(['quant','vae-video-dec=int8']))
 yes(run(['--video-vae-decode','v.safetensors'],canonical) is None)
 yes(run(['--quant','attn=fp8'],canonical) is None)
 yes(run(['--quant','vae-video-enc=fp16'],canonical) is None)
 yes(run(['--video-codec','auto','--preview','off'],canonical)['body']['video_codec']=='auto')
 # At 32MiB encoded body limit, 24MiB raw binary cannot fit once JSON/ref overhead is counted.
 huge=o/'uploads/large.png'
 with huge.open('wb') as f:f.truncate(24*1024**2)
 yes(run(['--ref',str(huge)],canonical,32*1024**2) is None)
 r2=run(['--ref',str(a),'--ref',str(b)+':match:w0-2:prompt','--ref',str(a),'--ref',str(c)+':0.5mp','--ref',str(v)+':0.23mp:w1','--ref',str(w)])
 yes(r2 is not None and r2['profile']==r['profile'])
 rr=r2['body']['refs'];yes(len(rr)==6 and base64.b64decode(rr[0]['data'].split(',')[1])==b'one' and base64.b64decode(rr[1]['data'].split(',')[1])==b'two' and rr[2]==rr[0])
 yes(rr[1]['size']=='match' and rr[1]['window']=='0-2' and rr[1]['prompt_only'] is True and rr[3]['size']=='0.5mp' and rr[4]['window']=='1' and rr[5]['data'].startswith('data:audio/wav'))
 r3=run(['--ref',str(a),'--ref',str(b),'--ref',str(c),'--first-frame',str(a),'--last-frame',str(c),'--refmod','ref:0.8:2','--lora','first.safetensors:1:fold','--lora','second.safetensors:0.5:branch'])
 yes(r3 is not None and r3['profile']==r['profile'])
 opts=r3['body']['options'];yes(opts.index('lora=none')<opts.index('lora=first.safetensors:1:fold')<opts.index('lora=second.safetensors:0.5:branch'))
 yes('refmod=ref.safetensors:0.8:2' in opts and any(x.startswith('first-frame=data:image/png') for x in opts) and any(x.startswith('last-frame=data:image/webp') for x in opts))
 r4=run(['--knots','1,0.5,0','--crf','19','--pix-fmt','yuv444p','--window-frames','56','--window-overlap','5','--window-blend','cosine','--window-rope','off'])
 yes(r4 is not None and 'steps=8' not in r4['body']['options'] and 'knots=1,0.5,0' in r4['body']['options'])
 yes(r4['body']['crf']==19 and r4['body']['pix_fmt']=='yuv444p' and 'window-frames=56' in r4['body']['options'])
 # video -> still -> same video: explicit lora clear each request, same startup profile.
 still=base.copy()
 for k,value in [('--frames','1'),('--size','1024x1024'),('--steps','2'),('--audio','none'),('-o',str(o/'images/still.png'))]:still[still.index(k)+1]=value
 im=run(['--lora','none'],still);yes(im is not None and im['profile']==r['profile'] and im['endpoint']=='/v1/images/generations' and im['body']['output_format']=='png' and im['frames']==1)
 yes(im['body']['options'][0]=='lora=none' and 'audio=none' in im['body']['options'])
 again=run(['--lora','first.safetensors:1:fold']);yes(again['profile']==im['profile'] and again['body']['options'][0]=='lora=none' and 'lora=first.safetensors:1:fold' in again['body']['options'])
 # Negative conditions: unknown/malformed/unauthorized/budget fallback before submit.
 for extra in (['--ref',str(link)],['--ref',str(other)],['--ref',str(a)+':bogus'],['--ref',str(a)+':match:0.5mp'],['--ref',str(v)+':480x832'],['--ref',str(w)+':prompt'],['--refmod','ref:1.1:2'],['--refmod','ref:0.5:11'],['--lora','first.safetensors:1:wrong'],['--refmod','missing'],['--unknown','on'],['--ram-budget','2500mb'],['--canvas',str(a)],['--quant','dit=fp16'],['--prompt','duplicate'],['--audio',str(w)],['--output',str(dst)],['--first-frame',str(other)]):
  yes(run(extra) is None)
 y=base.copy();y[y.index('--prompt')+1]='@'+str(other);yes(run(source=y) is None)
 y=base.copy();y[y.index('-o')+1]=str(d/'forbidden.mp4');yes(run(source=y) is None)
 y=base.copy();y[y.index('--size')+1]='512x224';yes(run(source=y) is not None)
 y=base.copy();y[y.index('--size')+1]='33x480';yes(run(source=y) is None)
 big=o/'uploads/big.png';big.write_bytes(b'x'*4096);yes(run(['--ref',str(big)],limit=1024) is None)
 yes(run(['--ref',str(big)],limit=8192) is not None)
 # Multiple upload cap is cumulative, not one per file.
 big2=o/'uploads/big2.png';big2.write_bytes(b'y'*4096);yes(run(['--ref',str(big),'--ref',str(big2)],limit=8192) is None)
 # Native 0.6.3 MIME dictionary does not support Matroska data URI, so original path remains.
 mkv=o/'uploads/test.mkv';mkv.write_bytes(b'x');yes(run(['--ref',str(mkv)]) is None)
 print(json.dumps({'checks':N,'scope':'synthetic CPU request mapping, path/size/LoRA/order/fallback','native_started':False}))
