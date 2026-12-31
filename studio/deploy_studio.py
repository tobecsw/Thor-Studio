#!/usr/bin/env python3
"""Configure a fresh, private, local Studio checkout. No model copies or network downloads."""
import argparse,json,os,shutil,stat,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser()
for name in ('studio','runtime','engine','models','ffprobe','gpu-lock','pipeline-lock','state','output','staging','spill','cache'):
 p.add_argument('--'+name,type=Path,required=True)
p.add_argument('--foundation',type=Path,required=True)
p.add_argument('--tela-launcher',type=Path,required=True)
p.add_argument('--python',default=sys.executable)
p.add_argument('--port',type=int,default=18902)
p.add_argument('--pool-pages',type=int)
p.add_argument('--serve',action='store_true')
a=p.parse_args()
a.foundation=a.foundation.resolve();a.tela_launcher=a.tela_launcher.resolve()
assert (a.foundation/'foundation/resource_pool.py').is_file() and a.tela_launcher.is_file()
sys.path.insert(0,str(a.foundation/'foundation'))
from resource_pool import snapshot
if a.pool_pages is None:a.pool_pages=snapshot()['pages']
for k in ('studio','runtime','engine','models','ffprobe','gpu_lock','pipeline_lock','state','output','staging','spill','cache'):setattr(a,k,getattr(a,k).expanduser().resolve())
assert 1024<=a.port<=65535 and a.pool_pages>0
assert (a.studio/'studio/app.py').is_file()
adapter_root=Path(__file__).resolve().parent/'adapter'
assert (adapter_root/'thor_studio/capabilities.py').is_file()
import hashlib
expected=json.loads((adapter_root.parent/'adapter-manifest.json').read_bytes())
actual={}
for p in adapter_root.rglob('*'):
 assert not p.is_symlink()
 if p.is_file():actual[p.relative_to(adapter_root).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
assert actual==expected,'External Studio adapter changed'
for q in (a.runtime,a.models):assert q.is_dir(),q
for q in (a.engine,a.ffprobe,a.gpu_lock,a.pipeline_lock):assert q.is_file(),q
# Exact accepted R3-R6 binary/paired guard compatibility for a new installation.
qualified={
 "4d865e84eadb85fea7517b60aafc8d021d568cdec149d0f6af80ba7e0d8c7818":(47986712,('f70acc62c69b133023f530cf42b7638076a2484ecd1c6931dbf047afb2282de4',)),
 "4937d5f4a5479d4ef43707c2ceee3558f3e4e6c849f8b6e56d43d404f1fd1f9d":(47859552,('582d191bb9728d51bdfa8f6d73899decb2faa5eedbcaac96a32cc08c8ec4251b','ac0af59df768b750c3842650d823ebcba0d693ac7d3c922e40d3b57d8339e65f','4adbdf9d2cce8aac85830929dac854e25710835a1525cc4f5ee2adc6f73505ec','091432dacec538c71a8a0adf325d75b56ecbfbd39a14aba24bae9c4ae1b9967a','1632cd6232031242ea5fc07ef87cee433f19319fb9e2cd858b05011fd4a3c5aa','f70acc62c69b133023f530cf42b7638076a2484ecd1c6931dbf047afb2282de4')),
 "de8b823dc72316800ad51cecc6d2964ca9eb0a4ee54c14728204a5a622819f6f":(47792608,('4adbdf9d2cce8aac85830929dac854e25710835a1525cc4f5ee2adc6f73505ec','091432dacec538c71a8a0adf325d75b56ecbfbd39a14aba24bae9c4ae1b9967a','1632cd6232031242ea5fc07ef87cee433f19319fb9e2cd858b05011fd4a3c5aa','f70acc62c69b133023f530cf42b7638076a2484ecd1c6931dbf047afb2282de4')),
}
engine_hash=hashlib.file_digest(a.engine.open('rb'),'sha256').hexdigest()
matched=qualified.get(engine_hash)
r3=matched is not None
if matched:
 assert a.engine.stat().st_size==matched[0] and hashlib.sha256(a.tela_launcher.read_bytes()).hexdigest() in matched[1],"Update paired Thor-Tela launcher before selecting signed R3-R6"
assert a.gpu_lock!=a.pipeline_lock and a.state!=a.output
for q in (a.state,a.output,a.staging):q.mkdir(parents=True,exist_ok=True)
assert a.staging.is_relative_to(a.output) and a.staging!=a.output, 'Use output/.thor-staging within the same writable mount'
assert a.output.stat().st_dev==a.staging.stat().st_dev
spill=a.spill;spill.mkdir(parents=True,exist_ok=True);a.cache.mkdir(parents=True,exist_ok=True)
for name in ('images','videos','swaps','upscales','uploads','cache'):(a.output/name).mkdir(exist_ok=True)
# No version pin is required for native Studio updates. Existing provenance
# records, if any, are left untouched and never gate this installation.
bin=a.studio/'bin';bin.mkdir(exist_ok=True)
dest=bin/'tela';out=a.studio/'outputs'
adapter=Path(__file__).resolve().parent/'thor_launch.py'
if dest.exists() or dest.is_symlink():
 assert dest.is_file() and not dest.is_symlink() and dest.read_bytes()==adapter.read_bytes(),'Existing adapter mismatch'
else:
 shutil.copyfile(adapter,dest);dest.chmod(0o755)
if out.exists() or out.is_symlink():
 assert out.is_symlink() and out.resolve()==a.output,'Existing output link mismatch'
else:out.symlink_to(a.output,target_is_directory=True)
cfg=a.state/'studio_config.json'
if cfg.exists():
 assert Path(json.loads(cfg.read_text())['models_dir']).resolve()==a.models,'Existing model root mismatch'
else:
 daily40=r3 and snapshot()['pool_gib']==45.0
 cfg.write_text(json.dumps({'models_dir':str(a.models),'text_quant':'auto','preview_mode':'off','vram_policy':'auto','vram_budget_mode':'custom' if daily40 else 'recommended','vram_budget_custom_gb':40 if daily40 else 0,'auto_check_update':False,'comfyui_fallback':False,'mcp_lan_enabled':False},indent=2))
 cfg.chmod(0o600)
env=os.environ.copy()
env.update(THOR_CUDA_ROOT=str(a.runtime),THOR_STUDIO_MODELS=str(a.models),THOR_STUDIO_FOUNDATION=str(a.runtime),THOR_STUDIO_SPILL=str(spill),TELA_CACHE=str(a.cache),TELA_OUTPUT_DIR=str(a.output),TMPDIR=str(spill),THOR_STUDIO_BIND='127.0.0.1',THOR_STUDIO_PEERS='127.0.0.1',THOR_STUDIO_PORT=str(a.port),THOR_TELA_BINARY=str(a.engine),THOR_FFPROBE=str(a.ffprobe),THOR_GPU_LOCK=str(a.gpu_lock),THOR_PIPELINE_LOCK=str(a.pipeline_lock),THOR_STUDIO_STATE=str(a.state),THOR_OUTPUT_ROOT=str(a.output),THOR_STAGING_ROOT=str(a.staging),THOR_POOL_PAGES=str(a.pool_pages),TELA_THOR_NVFP4='1',PYTHONDONTWRITEBYTECODE='1')
env['THOR_TELA_LAUNCHER']=str(a.tela_launcher)
env['PATH']=str(a.ffprobe.parent)+':'+env.get('PATH','')
env['PYTHONPATH']=os.pathsep.join([str(a.studio),str(adapter_root),str(a.foundation/"foundation")]+([env['PYTHONPATH']] if env.get('PYTHONPATH') else []))
# exec into the independent local Studio server so the supervisor can terminate it reliably.
if a.serve:
 assert os.access(a.studio,os.W_OK),'Studio directory must be writable by the service account'
 env.pop('THOR_STUDIO_UPDATE_STAGE',None)
 os.chdir(a.studio)
 os.execvpe(a.python,[a.python,'-m','thor_studio.supervisor'],env)
else:
 subprocess.run([str(dest),'doctor','--json','--models',str(a.models)],env=env,check=True,timeout=60)
 print('Prepared isolated Studio checkout; use a fresh checkout and --serve to start.')
