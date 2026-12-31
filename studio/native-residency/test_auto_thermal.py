from test_config import install
install()
from request_mapper import *
import tempfile,ast,time
n=0
def ck(v):
 global n
 assert v;n+=1
with tempfile.TemporaryDirectory(dir='/run') as td:
 r=Path(td);m=r/'models';o=r/'out'
 for sub in ('diffusion_models','text_encoders','loras','refmods','vae'):(m/sub).mkdir(parents=True)
 (o/'videos').mkdir(parents=True)
 for sub,name in [('diffusion_models',CHECKPOINT),('text_encoders',TEXT)]:(m/sub/name).write_bytes(b'fixture')
 cmd=['render','--checkpoint',CHECKPOINT,'--text-encoder',TEXT]
 for q in QUANT:cmd+=['--quant',q]
 cmd+=['--cuda-graph','auto','--vram-budget','40gb','--preload-codecs','off','--models',str(m),'--device','0','--size','480x832','--frames','124','--knots','1,0.994988,0.982512,0.960745,0.92336,0.855292,0.720733,0.424908,0','--sampler','euler','--cfg','1','--shift','12/5','--seed','123','--audio','generate','--prompt','synthetic','--qkv-chunk','auto','--spark','off','--window-frames','124','--pix-fmt','yuv420p','--crf','16','--video-codec','auto','--preview','off','-o',str(o/'videos/test.mp4')]
 a=map_render(cmd,m,o);ck(a is not None);ck(['cuda-graph','auto'] in a['profile']['startup']);ck(['qkv-chunk','auto'] in a['profile']['startup']);ck('window-frames=124' in a['body']['options']);ck('spark=off' in a['body']['options']);ck(a['frames']==124 and a['output_size']=='480x832')
 b=cmd.copy();b[b.index('--cuda-graph')+1]='on';ck(map_render(b,m,o)['profile']['sha']!=a['profile']['sha'])
 b[b.index('--cuda-graph')+1]='off';ck(map_render(b,m,o) is None)
 ck(map_render(cmd+['--spill-dir','/tmp/arbitrary'],m,o) is None)
hook=Path(__file__).with_name('launcher-hook.py.txt').read_text();src=Path(__file__).with_name('cli_guard_helpers.py').read_text();tree=ast.parse(src)
ck('Only after the original launcher validates' in hook and "if '--spill-dir' in resident_cmd" in hook)
ck('resident_output_size(resident_cmd,' in hook)
f=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in ('managed_temperature_safe','managed_temperature_status')]
e=globals().copy();exec(compile(ast.Module(body=f,type_ignores=[]),'fixture','exec'),e);sample=e['managed_temperature_status']
with tempfile.TemporaryDirectory(dir='/run') as td:
 root=Path(td)
 for i,k in enumerate(('tj-thermal','cpu-thermal','gpu-thermal')):
  z=root/f'thermal_zone{i}';z.mkdir();(z/'type').write_text(k);(z/'temp').write_text('44000')
 ok,x=sample(root);ck(ok and x['milli_c']['gpu-thermal']==[44000] and x['epoch_s']>0 and x['monotonic_s']>0)
 z=root/'thermal_zone2'/'temp';z.write_text('75000');ok,x=sample(root);ck(ok);ok,x=sample(root,limit=75000);ck(not ok and x['reason']=='threshold >=75000mC');z.write_text('80000');ok,x=sample(root);ck(ok);z.write_text('84999');ok,x=sample(root);ck(ok);z.write_text('85000');ok,x=sample(root);ck(not ok and x['reason']=='threshold >=85000mC' and x['milli_c']['gpu-thermal']==[85000])
 z.write_text('bad');ok,x=sample(root);ck(not ok and 'ValueError' in x['reason'])
 z.unlink();ok,x=sample(root);ck(not ok and 'missing gpu' in x['reason'])
print(json.dumps({'checks':n,'native_started':False}))
