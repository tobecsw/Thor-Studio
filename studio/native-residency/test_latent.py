from test_config import install
install()
from request_mapper import *
import tempfile,json
n=0
def check(v):
 global n
 assert v
 n+=1
with tempfile.TemporaryDirectory(dir='/run') as td:
 r=Path(td);m=r/'models';o=r/'out'
 for sub in ('diffusion_models','text_encoders','latent_upscale_models','loras','refmods','vae'):(m/sub).mkdir(parents=True)
 (o/'videos').mkdir(parents=True);(o/'uploads').mkdir()
 for sub,name in (('diffusion_models',CHECKPOINT),('text_encoders',TEXT),('latent_upscale_models',LATENT_3DCONV),('latent_upscale_models','other.safetensors')):(m/sub/name).write_bytes(b'fixture')
 base=['render','--checkpoint',CHECKPOINT,'--text-encoder',TEXT]
 for q in QUANT:base+=['--quant',q]
 base+=['--cuda-graph','on','--vram-budget','40gb','--preload-codecs','off','--models',str(m),'--device','0','--size','640x640','--frames','124','--steps','8','--sampler','euler','--cfg','1','--shift','12/5','--seed','1','--audio','generate','--prompt','synthetic','-o',str(o/'videos/test.mp4')]
 def run(val,add=(),base2=None):
  a=(base2 or base)+['--latent-upscaler',val]+list(add)
  p=map_render(a,m,o)
  if p:check(p['output_size']==resident_output_size(a,m) and p['body']['size']==(base2 or base)[(base2 or base).index('--size')+1])
  return p
 name=LATENT_3DCONV
 def fake_asset(name,tao=False):
  req=('conv_in.weight','conv_in.bias','in_blocks.0.emb_layers.1.weight','in_blocks.1.dwconv.weight','conv_out.weight','conv_out.bias','embed.0.weight','embed.0.bias','embed.2.weight','embed.2.bias','norm_out.weight','norm_out.bias')
  if tao:req+=('spatial_residual.depthwise.weight','spatial_residual.depthwise.bias','spatial_residual.pointwise.weight','spatial_residual.pointwise.bias')
  h={k:{'dtype':'BF16','shape':[32,24,3,3,3] if k=='conv_in.weight' else [1],'data_offsets':[2*i,2*i+2]} for i,k in enumerate(req)}
  raw=json.dumps(h).encode();p=m/'latent_upscale_models'/name
  with p.open('wb') as ff:ff.write(struct.pack('<Q',len(raw))+raw+b'0'*(2*len(req)));ff.truncate(1024**2)
 fake_asset(name);fake_asset('h3_lms_v01.safetensors');fake_asset('taomate_refvsr_upsampler.safetensors',True)
 a=run(name+':6+2:x2');check(a and a['output_size']=='1280x1280' and 'latent-upscaler='+name+':6+2:x2' in a['body']['options'])
 b=run(str(m/'latent_upscale_models'/name)+':6+2:x1.5');check(b and b['output_size']=='960x960')
 c=run(name+':6+2:size=1280x640');check(c and c['output_size']=='1280x640')
 odd=base.copy();odd[odd.index('--size')+1]='672x704'
 check(run(name+':6+2:x1.5',base2=odd)['output_size']=='1024x1056') # nearbyint ties even
 knots='1,0.9,0.8,0.7,0.6,0.5,0.4,0.2,0'
 a=run(name+':6+2:x2:split=0.3:sampler=euler',['--knots',knots])
 check(a and 'knots='+knots in a['body']['options'] and 'steps=8' not in a['body']['options'])
 check(a['profile']==map_render(base,m,o)['profile'])
 for val,add in [(name+':6+1:x2',[]),(name+':6+2:x0.5',[]),(name+':6+2:x4.1',[]),(name+':6+2:size=1279x1280',[]),(name+':6+2:x2:x1.5',[]),(name+':6+2:x2:steps=2',[]),(name+':6+2:x2:split=0.9',['--knots',knots]),(name+':6+2:x2',['--upscaler','other']),(name+':6+2:x2',['--remake','on']),(name+':6+2:x2',['--facefix','on']),(name+':6+2:x2',['--denoise','0.8']),(name+':6+2:x2',['--knots','1,0.5,0']),(name+':6+2:x2:denoise=0.5',[]),(name+':6+2:x2:sampler=invalid',[]),('other.safetensors:6+2:x2',[]),('/tmp/other:6+2:x2',[])]:
  check(run(val,add) is None)
 check(run(name+':6+2')['output_size']=='1280x1280') # official compiler omits x2
 check(run(name+':denoise=0.45')['output_size']=='1280x1280')
 check(run(name+':denoise=0.45:steps=3:x3')['output_size']=='1920x1920')
 check(run(name)['output_size']=='1280x1280')
 check(run(name+':x4')['output_size']=='2560x2560')
 check(run(name+':size=224x512')['output_size']=='224x512')
 check(run('none:denoise=0.3')['output_size']=='640x640')
 check(run('h3_lms_v01.safetensors:6+2')['output_size']=='1280x1280')
 check(run('taomate_refvsr_upsampler.safetensors:steps=2:x2')['output_size']=='1280x1280')
 check(run('taomate_refvsr_upsampler.safetensors:6+2:x2') is None)
 check(run('taomate_refvsr_upsampler.safetensors:steps=3:x2') is None)
 check(run(name+':6+2:x2',['--window-frames','56']) is None)
 check(run(name+':denoise=0.45:x2',['--window-frames','56']) is not None)
 check(run(name+':6+2:x2',['--audio','none']) is None) # duplicate arg
 # No duplicate model option; no unmapped image postprocessing.
 still=base.copy();still[still.index('--frames')+1]='1';still[still.index('-o')+1]=str(o/'videos/test.png');still[still.index('--audio')+1]='none'
 check(run(name+':6+2:x2',base2=still) is None)
 check(map_render(base+['--latent-upscaler',name+':6+2:x2','--latent-upscaler',name+':6+2:x2'],m,o) is None)
 print(json.dumps({'checks':n,'native_started':False}))
