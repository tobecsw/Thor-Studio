"""THOR Studio display-only terminal guard diagnostics and current attempt labels."""
import functools
import hashlib
import re
from pathlib import Path

def _int(v,limit):
    if type(v) is int:n=v
    elif isinstance(v,str) and re.fullmatch(r"[0-9]{1,8}",v):n=int(v)
    else:return None
    return n if 0<n<=limit else None

def _size(v):
    if not isinstance(v,str):return None
    m=re.fullmatch(r"([1-9][0-9]{0,4})[xX×]([1-9][0-9]{0,4})",v.strip())
    if not m:return None
    w,h=map(int,m.groups())
    return f"{w}×{h}" if w<=32768 and h<=32768 else None

def is_tela(cmd):
    return isinstance(cmd,(list,tuple)) and len(cmd)>=2 and Path(str(cmd[0])).name.lower() in ("tela","tela.exe") and cmd[1] in ("render","refmod","quantize")

def actual_render(cmd):
    if not is_tela(cmd) or cmd[1]!="render":return None
    names={"--size":"size","-s":"size","--frames":"frames","-f":"frames","--steps":"steps"}
    protected={"-p","--prompt","--prompt-file","--prompt-neg","--negative-prompt","--negative-prompt-file","--prompt-negative","--output","-o","--reference","--ref-image"}
    out={};i=2
    while i<len(cmd):
        token=cmd[i]
        if not isinstance(token,str):i+=1;continue
        name,eq,v=token.partition("=")
        if name in protected:
            i+=1 if eq else 2;continue
        if name in names:
            if not eq:
                if i+1>=len(cmd):return None
                i+=1;v=cmd[i]
            k=names[name];value=_size(v) if k=="size" else _int(v,1000000 if k=="frames" else 100000)
            if k in out and out[k]!=value:return None
            out[k]=value
        i+=1
    return out

def terminal_guard(message):
    if not isinstance(message,str):return None
    m=re.fullmatch(r"Thor guard:\s*([^\r\n]{1,1024})",message.strip())
    if not m:return None
    text=m.group(1).strip()
    if not text or text.lower().startswith("output verified"):return None
    return "Thor guard: "+text

def _bits(rec):
    return " · ".join(x for x in (rec.get("size"),f"{rec['frames']} frames" if rec.get("frames") else None,f"{rec['steps']} steps" if rec.get("steps") else None) if x)

def history_request(item):
    if not isinstance(item,dict) or item.get("status") not in ("failed","canceled"):return None
    p=item.get("params")
    if not isinstance(p,dict):p={}
    rec={"size":_size(p.get("size")),"frames":_int(p.get("frames"),1000000),"steps":_int(p.get("steps"),100000)}
    return dict(rec,status=item["status"],source="requested_history")

def fingerprint(native,running,attempt,last_error,canceled,latest=None):
    base=dict(native or {})
    historic=base.get("text") if base.get("has_run") else ""
    detail="Previous successful: "+historic if historic else "Previous successful: unknown"
    if running:
        bits=_bits(attempt or {})
        text="Current render · "+bits if bits else "Current task · dimensions pending"
        return dict(base,text=text,detail="Actual current Tela command; "+detail,thor_attempt={"kind":"current","actual":dict(attempt or {})})
    if attempt is not None:
        status="canceled" if canceled else "failed" if last_error else "completed"
        text="Last attempt "+status+" · "+(_bits(attempt) or "dimensions unknown")
        return dict(base,text=text,detail="Actual last Tela render command; "+detail,thor_attempt={"kind":status,"actual":dict(attempt)})
    rec=history_request(latest)
    if rec is not None:
        text="Last attempt "+rec["status"]+" (requested) · "+(_bits(rec) or "dimensions unknown")
        return dict(base,text=text,detail="Requested history only; actual aligned dimensions unknown after restart. "+detail,thor_attempt={"kind":rec["status"],"requested":{k:v for k,v in rec.items() if k in ("size","frames","steps")}})
    if historic:
        return dict(base,text=detail,detail="Historical successful output, not current render",thor_attempt={"kind":"successful_history"})
    return dict(base,text="Ready · no current render",detail="Current dimensions unknown",thor_attempt={"kind":"ready"})

def install_class(cls):
    if getattr(cls,"_thor_diagnostics_installed",False):return
    begin,run,log,last=cls._begin_task_runtime,cls.run_cmd,cls.log,cls.last_tela_error
    @functools.wraps(begin)
    def begin_task(self,*args,**kwargs):
        with self.lock:
            self._thor_attempt=None
            self._thor_cmd_ctx=None
            self._thor_last_guard=None
        return begin(self,*args,**kwargs)
    @functools.wraps(log)
    def log_message(self,msg,*args,**kwargs):
        # No history/prompt parsing. Capture only the final launcher-emitted terminal line for this call.
        with self.lock:
            ctx=getattr(self,"_thor_cmd_ctx",None)
            if ctx is not None and isinstance(msg,str):
                if re.fullmatch(r"\[EXIT\]\s*子进程退出码:\s*-?\d+",msg.strip()):
                    ctx["terminal"]=ctx.get("last")
                elif msg.strip():
                    ctx["last"]=terminal_guard(msg)
        return log(self,msg,*args,**kwargs)
    @functools.wraps(run)
    def run_cmd(self,cmd,*args,**kwargs):
        ctx={"last":None,"terminal":None} if is_tela(cmd) else None
        actual=actual_render(cmd)
        with self.lock:
            self._thor_cmd_ctx=ctx
            self._thor_last_guard=None
            if actual is not None:self._thor_attempt=actual
        try:
            rc=run(self,cmd,*args,**kwargs)
            if rc==3 and ctx is not None and ctx.get("terminal") and not self.cancel_flag:
                with self.lock:self._thor_last_guard=ctx["terminal"]
            return rc
        finally:
            with self.lock:self._thor_cmd_ctx=None
    @functools.wraps(last)
    def last_tela_error(self):
        with self.lock:guard=getattr(self,"_thor_last_guard",None);cancel=self.cancel_flag
        return guard if guard and not cancel else last(self)
    cls._begin_task_runtime=begin_task
    cls.log=log_message
    cls.run_cmd=run_cmd
    cls.last_tela_error=last_tela_error
    cls._thor_diagnostics_installed=True

def install(a):
    from thor_studio import hardware_telemetry
    if not hardware_telemetry.is_thor() or getattr(a,"STUDIO_VERSION",None)!="0.5.9":return False
    expected={"runtime.py":"c15d5528b703827765373cd1cf2f654c871a5a3e84a24f5b1ec58d6a195df2b9","services/media_gallery.py":"6858f18a7b74ef137e8a550fb5a1f0dd9416937da73d7d9ebde30af73e377015"}
    try:
        if any(hashlib.sha256((a.STUDIO_DIR/p).read_bytes()).hexdigest()!=h for p,h in expected.items()):return False
    except OSError:return False
    from studio.runtime import TaskManager
    install_class(TaskManager)
    original=a._run_fingerprint
    @functools.wraps(original)
    def current(cfg):
        native=original(cfg);tasks=a.TASKS
        with tasks.lock:
            running=tasks.running;attempt=getattr(tasks,"_thor_attempt",None);attempt=dict(attempt) if isinstance(attempt,dict) else None
            failed=bool(tasks.last_error);canceled=tasks.cancel_flag
        latest=None
        if not running and attempt is None:
            try:
                items=a.QUEUE_CTRL.history_store.list_items(limit=1)
                latest=items[0] if items else None
            except (AttributeError,TypeError):pass
        # Only dimension/status fields are projected. Never output prompt, filenames or raw history.
        return fingerprint(native,running,attempt,failed,canceled,latest)
    a._run_fingerprint=current
    return True
