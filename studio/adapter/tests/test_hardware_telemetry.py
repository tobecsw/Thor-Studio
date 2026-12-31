import importlib.util,pathlib,time,json
p=pathlib.Path(__file__).resolve().parents[1]/'thor_studio/hardware_telemetry.py'
spec=importlib.util.spec_from_file_location('hw',p);hw=importlib.util.module_from_spec(spec);spec.loader.exec_module(hw)
def fixture(total=61551276,avail=5815368,pages=23040,free=23040,rsvd=0,size=2048,huge=47185920):
 return f"MemTotal: {total} kB\nMemAvailable: {avail} kB\nHugetlb: {huge} kB\nHugepagesize: {size} kB\nHugePages_Total: {pages}\nHugePages_Free: {free}\nHugePages_Rsvd: {rsvd}\n"
idle=hw.mem_values(fixture());assert idle['pool_total_gb']==45 and idle['pool_used_gb']==0 and 13.6<idle['ram_total_gb']<13.8 and 5.5<idle['ram_available_gb']<5.6
used=hw.mem_values(fixture(free=11520,rsvd=512));assert used['pool_used_gb']==22.5 and used['pool_reserved_gb']==1 and used['ram_total_gb']==idle['ram_total_gb']
assert hw.mem_values(fixture(huge=1))['pool_total_gb'] is None
assert hw.mem_values(fixture(free=23041))['pool_used_gb'] is None
assert hw.mem_values(fixture(avail=60000000))['ram_available_gb'] is None
assert hw.mem_values('MemTotal: 1 kB')['ram_total_gb'] is None
assert hw.cpu_ticks('cpu 10 0 20 50 10 0 0 0 3 1\ncpu0')==(90,60)
assert hw.cpu_percent((100,50),(200,140))==10
assert hw.cpu_percent((100,50),(100,50)) is None
assert hw.cpu_percent((100,50),(110,70)) is None
assert hw.cpu_percent((100,50),(200,150))==0
assert hw.gpu_percent('GR3D_FREQ 0%')==0
assert hw.gpu_percent('GR3D_FREQ 7%@1530\nGR3D_FREQ 83%@1530')==83
assert hw.gpu_percent('GR3D_FREQ 1530MHz') is None
assert hw.gpu_percent('GR3D_FREQ 101%') is None
clock=[0];count=[0]
def read():
 count[0]+=1
 return {'n':count[0]}
c=hw.Cache(read=read,clock=lambda:clock[0]);assert c.get()['n']==1
clock[0]=1.5;v=c.get();assert v['n']==1 and v['sample_age_ms']==1500
clock[0]=2.1;v=c.get();assert v['n']==2 and v['sample_age_ms']==0
values=dict(idle,cpu_pct=None,gpu_pct=None,gpu_temp=41.625,cpu_temp=None,tj_temp=None,sample_age_ms=0)
native={'task':{'running':False},'run':{'text':'native'},'gpu':{'power':123},'cpu':{'pct':0},'ram':{'used_gb':53.2}}
out=hw.adapt(native,values)
assert out['cpu']['pct'] is None and out['gpu']['util'] is None and out['gpu']['power'] is None and out['gpu']['temp']==41.625 and out['gpu']['mem_total_gb']==45
assert out['run']==native['run'] and out['task']==native['task'] and out['thor_hardware']['kind']=='shared_dram_hugetlb_pool' and out['ram']['pct']<70
assert native['gpu']['power']==123
print('21 isolated telemetry assertions passed')
