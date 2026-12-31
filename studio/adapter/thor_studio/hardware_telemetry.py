"""THOR-only display telemetry for Studio. No CUDA/Doctor or scheduler changes."""
import math
import platform
import re
import subprocess
import threading
import time
from pathlib import Path

def is_thor():
    try:
        return platform.machine() == "aarch64" and b"nvidia,tegra264" in Path("/proc/device-tree/compatible").read_bytes().split(b"\0")
    except OSError:
        return False

def mem_values(raw):
    m={}
    for line in raw.splitlines():
        key,sep,val=line.partition(":")
        if sep:
            try: m[key]=int(val.strip().split()[0])
            except (ValueError,IndexError): pass
    required=("MemTotal","MemAvailable","Hugetlb","Hugepagesize","HugePages_Total","HugePages_Free","HugePages_Rsvd")
    if any(k not in m or m[k]<0 for k in required):
        return dict(shared_total_gb=None,ram_total_gb=None,ram_available_gb=None,ram_used_gb=None,pool_total_gb=None,pool_used_gb=None,pool_reserved_gb=None)
    total,avail,huge,size,pages,free,rsvd=(m[k] for k in required)
    normal=total-huge
    if not (size>0 and huge==pages*size and 0<=rsvd<=free<=pages and 0<=avail<=normal and normal>0):
        return dict(shared_total_gb=None,ram_total_gb=None,ram_available_gb=None,ram_used_gb=None,pool_total_gb=None,pool_used_gb=None,pool_reserved_gb=None)
    gb=lambda k:round(k/1048576,3)
    return dict(shared_total_gb=gb(total),ram_total_gb=gb(normal),ram_available_gb=gb(avail),ram_used_gb=gb(normal-avail),pool_total_gb=gb(huge),pool_used_gb=gb((pages-free)*size),pool_reserved_gb=gb(rsvd*size))

def cpu_ticks(raw):
    try:
        f=raw.splitlines()[0].split()
        if f[0]!="cpu" or len(f)<9:return None
        vals=list(map(int,f[1:9]))
        return (sum(vals),vals[3]+vals[4]) if min(vals)>=0 else None
    except (IndexError,ValueError): return None

def cpu_percent(a,b):
    if a is None or b is None:return None
    total=b[0]-a[0];idle=b[1]-a[1]
    return round(100*(total-idle)/total,1) if total>0 and 0<=idle<=total else None

def gpu_percent(raw):
    # A clock is not a utilization metric. Use the actual activation percentage only.
    found=re.findall(r"\bGR3D(?:_FREQ)?\s+(\d{1,3})%",raw)
    if not found:return None
    p=int(found[-1]);return p if 0<=p<=100 else None

def thermal():
    values={"gpu-thermal":[],"cpu-thermal":[],"tj-thermal":[]}
    for zone in Path("/sys/class/thermal").glob("thermal_zone*"):
        try:
            key=(zone/"type").read_text().strip().lower()
            if key in values:
                n=int((zone/"temp").read_text().strip())/1000
                if -40<=n<=150:values[key].append(n)
        except (OSError,ValueError):pass
    return {k:round(max(v),2) if v else None for k,v in values.items()}

def _read(path):
    try:return Path(path).read_text()
    except OSError:return ""

def _tegrastats():
    try:
        r=subprocess.run(["/usr/bin/timeout","0.85","/usr/bin/tegrastats","--interval","300"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=1.2,check=False,text=True,errors="replace")
        return r.stdout if r.returncode in (0,124) else ""
    except (OSError,subprocess.TimeoutExpired):return ""

def sample(read=_read,stats=_tegrastats,sensors=thermal):
    started=time.monotonic()
    before=cpu_ticks(read("/proc/stat"))
    raw=stats()
    after=cpu_ticks(read("/proc/stat"))
    cpu=cpu_percent(before,after) if time.monotonic()-started>=0.1 else None
    # If tegrastats fails too quickly, report unknown CPU rather than invent an idle value.
    values=mem_values(read("/proc/meminfo"))
    t=sensors()
    return dict(values,cpu_pct=cpu,gpu_pct=gpu_percent(raw),gpu_temp=t.get("gpu-thermal"),cpu_temp=t.get("cpu-thermal"),tj_temp=t.get("tj-thermal"))

class Cache:
    def __init__(self,read=sample,clock=time.monotonic):
        self.read=read;self.clock=clock;self.lock=threading.Lock();self.at=None;self.value=None
    def get(self):
        with self.lock:
            now=self.clock()
            if self.at is None or now-self.at>=2.0:
                self.value=self.read();self.at=self.clock()
            return dict(self.value,sample_age_ms=max(0,round((self.clock()-self.at)*1000)))

def adapt(native,values):
    # Preserve task and run fingerprint, and keep telemetry distinct from engine resource budgets.
    d=dict(native)
    ram_total=values["ram_total_gb"];ram_used=values["ram_used_gb"]
    g=dict(d.get("gpu") or {})
    g.update(ok=values["gpu_pct"] is not None or values["gpu_temp"] is not None,
             device="THOR integrated GPU",util=values["gpu_pct"],temp=values["gpu_temp"],power=None,power_limit=None,
             mem_used_gb=values["pool_used_gb"],mem_total_gb=values["pool_total_gb"])
    d.update(gpu=g,cpu={"pct":values["cpu_pct"]},
             ram={"total_gb":ram_total,"used_gb":ram_used,"pct":round(100*ram_used/ram_total,1) if ram_total and ram_used is not None else None},
             thor_hardware=dict(values,kind="shared_dram_hugetlb_pool",gpu_source="tegrastats.GR3D",cpu_source="/proc/stat delta",temperature_source="thermal zones"))
    return d
