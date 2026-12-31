import sys,types,pathlib
def install():
 p=pathlib.Path('/srv/thor-fixture')
 m=types.ModuleType('profile_config');m.CFG=types.SimpleNamespace(engine_sha='a'*64,checkpoint='qualified-model.safetensors',text_encoder='qualified-text.safetensors',engine_root=p/'engine',release_dir='qualified-r6-fixture',data_volume=p/'data',output_volume=p/'out',runtime_dir=p/'runtime',studio_service='thor-h3-studio.service',broker_service='thor-tela-resident.service',gpu_lock=p/'gpu.lock',pipeline_lock=p/'pipeline.lock',spill_dir=p/'spill',work_root=p/'work',launcher=p/'launcher',studio_root=p/'studio',uid=1000)
 sys.modules['profile_config']=m
