"""Thor SM110a engine channel. External Studio adapter, Linux only."""
import base64, contextlib, fcntl, hashlib, json, os, platform, re, shutil
import subprocess, tarfile, tempfile, threading, time, urllib.request, uuid
from pathlib import Path
BASE = "https://github.com/tobecsw/Thor-Tela/releases/"
KEY = b"""-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEA5ANoTyiDA9AtgS5+ANpNXzfegZsgnjEUdd+BXPuPcKY=
-----END PUBLIC KEY-----
"""
API = "/api/thor/engine"
QUALIFIED_RELEASES = {
    '0.6.3': {'tag':'v0.6.3-r6','engine':'4d865e84eadb85fea7517b60aafc8d021d568cdec149d0f6af80ba7e0d8c7818','launchers':('f70acc62c69b133023f530cf42b7638076a2484ecd1c6931dbf047afb2282de4',)},
    '0.6.1': {'tag':'v0.6.1-r3','engine':'4937d5f4a5479d4ef43707c2ceee3558f3e4e6c849f8b6e56d43d404f1fd1f9d','launchers':('582d191bb9728d51bdfa8f6d73899decb2faa5eedbcaac96a32cc08c8ec4251b','ac0af59df768b750c3842650d823ebcba0d693ac7d3c922e40d3b57d8339e65f','4adbdf9d2cce8aac85830929dac854e25710835a1525cc4f5ee2adc6f73505ec','091432dacec538c71a8a0adf325d75b56ecbfbd39a14aba24bae9c4ae1b9967a','1632cd6232031242ea5fc07ef87cee433f19319fb9e2cd858b05011fd4a3c5aa','f70acc62c69b133023f530cf42b7638076a2484ecd1c6931dbf047afb2282de4')},
    '0.6.2': {'tag':'v0.6.2-r4','engine':'de8b823dc72316800ad51cecc6d2964ca9eb0a4ee54c14728204a5a622819f6f','launchers':('4adbdf9d2cce8aac85830929dac854e25710835a1525cc4f5ee2adc6f73505ec','091432dacec538c71a8a0adf325d75b56ecbfbd39a14aba24bae9c4ae1b9967a','1632cd6232031242ea5fc07ef87cee433f19319fb9e2cd858b05011fd4a3c5aa','f70acc62c69b133023f530cf42b7638076a2484ecd1c6931dbf047afb2282de4')},
}
def require(test, message):
    if not test:
        raise ValueError(message)
def ver(s):
    require(isinstance(s,str) and re.fullmatch(r'[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}',s),'版本格式无效')
    return tuple(map(int,s.split('.')))
def release_tag(version):
    ver(version)
    return QUALIFIED_RELEASES.get(version,{}).get('tag','v'+version)
def release_version(tag):
    for version,qualified in QUALIFIED_RELEASES.items():
        if tag==qualified['tag']:return version
    if isinstance(tag,str) and re.fullmatch(r'v[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}',tag) and tag[1:] not in QUALIFIED_RELEASES:
        return tag[1:]
    return None
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(p,data):
    t=p.with_name('.tmp-'+uuid.uuid4().hex)
    try:
        with t.open('xb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(t,p)
    finally:t.unlink(missing_ok=True)
def signed(raw):
    require(len(raw)<8192,'清单过大')
    doc=json.loads(raw)
    body=base64.b64decode(doc['payload'],validate=True)
    sig=base64.b64decode(doc['signature'],validate=True)
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        for k,b in [('key',KEY),('signature',sig),('body',body)]:(d/k).write_bytes(b)
        ret=subprocess.run(['openssl','pkeyutl','-verify','-pubin','-inkey','key','-rawin','-in','body','-sigfile','signature'],cwd=d,capture_output=True,timeout=10)
        require(ret.returncode==0,'发布签名校验失败')
    m=json.loads(body);ver(m['version'])
    require(m['schema']==1 and m['arch']=='linux-aarch64-sm110a' and m['abi']==5,'目标平台或 ABI 不兼容')
    require(0<m['size']<=256*1024**2 and all(re.fullmatch('[a-f0-9]{64}',m[k]) for k in ('sha256','engine')),'清单字段错误')
    if m['version'] in QUALIFIED_RELEASES:require(m['engine']==QUALIFIED_RELEASES[m['version']]['engine'],'已验引擎不匹配')
    return m
def fetch(url,limit,timeout):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Thor-Studio/1'}),timeout=timeout) as r:
        require(r.geturl().startswith('https://'),'下载必须使用 HTTPS')
        b=r.read(limit+1);require(len(b)<=limit,'下载超出大小限制');return b
def unpack(archive,d,m):
    require(archive.stat().st_size==m['size'] and sha(archive)==m['sha256'],'安装包哈希校验失败')
    top='Thor-Tela-v'+m['version']+'-'+m['arch']+'/'
    total=0
    with tarfile.open(archive,'r:gz') as tf:
        for i,f in enumerate(tf):
            total+=f.size
            require(i<2048 and total<512*1024**2 and f.isfile() and f.name.startswith(top),'安装包结构错误')
            rel=f.name[len(top):]
            require(rel and not set(rel.split('/')).intersection(('', '.', '..')) and '\\' not in rel,'包内路径错误')
            p=d/rel;p.parent.mkdir(exist_ok=True,parents=True)
            with tf.extractfile(f) as src,p.open('xb') as out:shutil.copyfileobj(src,out)
            p.chmod(0o755 if rel in ('bin/tela','bin/tela-native') else 0o644)
    engine=d/'bin/tela-native'
    require(sha(engine)==m['engine'] and (d/'LICENSE').is_file() and (d/'presets/default.txt').is_file(),'引擎或运行资源无效')
    return engine
class Channel:
    def __init__(self,a,root,base,launcher):
        self.a=a;self.root=Path(root);self.base=Path(base).resolve(strict=True);self.launch=Path(launcher)
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.current=self.root/'current';self.prev=self.root/'previous'
        self.mu=threading.Lock();self.state={'phase':'idle','message':'等待检查'};self.manifest=None
        self.cache=self.root/'thor-channel.json'
        if self.cache.exists():
            try:self.manifest=signed(self.cache.read_bytes())
            except Exception:pass
        self.recover()
        self.version=self.probe(self.current,False)
    def point(self,target):
        t=self.root/('.link-'+uuid.uuid4().hex)
        t.symlink_to(target);os.replace(t,self.current)
    def valid(self,p):
        p=Path(p).resolve(strict=True)
        if p==self.base:return p
        require(p.is_relative_to(self.root) and p.name=='tela-native','版本路径不可信')
        m=signed((p.parents[1]/'release.json').read_bytes())
        require(sha(p)==m['engine'],'引擎内容已改变')
        # Both R3 and R4 must use their explicitly qualified guarded launchers.
        if qualified:=QUALIFIED_RELEASES.get(m['version']):
            require(m['engine']==qualified['engine'],'已验引擎不匹配')
            paired=Path(os.environ.get('THOR_TELA_LAUNCHER') or self.launch).resolve()
            require(paired.is_file() and sha(paired) in qualified['launchers'],'先手动更新Thor外置启动器，再安装配套Tela版本')
        return p
    def recover(self):
        journal=self.root/'pending'
        if journal.exists():
            self.point(self.valid(journal.read_text()));journal.unlink()
        if not self.current.is_symlink():self.point(self.base)
        try:self.valid(self.current)
        except Exception:self.point(self.base)
    def probe(self,path,full):
        env=dict(os.environ,THOR_TELA_BINARY=str(path))
        def execute(*args):
            p=subprocess.run([str(self.launch),*args],env=env,capture_output=True,timeout=60)
            require(p.returncode==0,'引擎自检失败，请检查运行库、模型和可写目录')
            return p.stdout.decode()
        match=re.search(r'tela (\d+\.\d+\.\d+) \(abi v5\)',execute('--version'),re.I)
        require(match,'引擎版本或 ABI 不兼容')
        if full:
            report=json.loads(execute('doctor','--json'))
            require(report['ok'] and report['gpu'].get('kernel_image_ok',Path(path).resolve()==self.base and report['gpu'].get('ok') and report['gpu'].get('support')=='supported') and report['gpu']['cc']==110 and report['version']==match[1],'Thor 运行环境检查失败')
        return match[1]
    def update(self,phase,message):self.state=dict(phase=phase,message=message)
    def info(self):
        m=self.manifest
        return dict(self.state,current=self.version,target=m['version'] if m else None,
            upgrade=bool(m and ver(m['version'])>ver(self.version)),rollback=self.prev.is_file(),busy=self.mu.locked())
    def refresh(self):
        releases=json.loads(fetch('https://api.github.com/repos/tobecsw/Thor-Tela/releases?per_page=30',2*1024**2,12))
        tags=[release_version(x.get('tag_name')) for x in releases if not x.get('draft') and release_version(x.get('tag_name')) is not None and any(asset.get('name')=='thor-channel.json' for asset in x.get('assets',[]))]
        require(tags,'没有可用的签名版本')
        latest=max(tags,key=ver)
        raw=fetch(BASE+'download/'+release_tag(latest)+'/thor-channel.json',8191,15)
        m=signed(raw);require(m['version']==latest,'发布标签不匹配')
        if latest in QUALIFIED_RELEASES:require(m['engine']==QUALIFIED_RELEASES[latest]['engine'],'已验引擎不匹配')
        if self.manifest:require(ver(m['version'])>=ver(self.manifest['version']),'拒绝旧发布清单')
        put(self.cache,raw);self.manifest=m
    def prepare(self,m):
        v=m['version'];path=self.root/('v'+v+'-'+m['engine'][:12])
        if path.exists():return self.valid(path/'bin/tela-native')
        require(shutil.disk_usage(self.root).free>m['size']+600*1024**2,'安装空间不足')
        archive=self.root/(m['sha256']+'.tar.gz')
        if not archive.exists() or sha(archive)!=m['sha256']:
            self.update('download','正在下载已签名的 Thor 版本')
            put(archive,fetch(BASE+'download/'+release_tag(v)+'/Thor-Tela-v'+v+'-'+m['arch']+'.tar.gz',m['size'],90))
        self.update('verify','正在校验签名、文件和版本')
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            stage=Path(td)/'install';stage.mkdir()
            unpack(archive,stage,m)
            raw=self.cache.read_bytes();require(signed(raw)==m,'清单已变更')
            put(stage/'release.json',raw)
            stage.rename(path)
        return self.valid(path/'bin/tela-native')
    def idle(self):
        q=self.a.QUEUE_CTRL.snapshot()
        require(not(self.a.TASKS.running or q.get('active') or q.get('pending_count') or q.get('system_busy')),'任务或队列繁忙，请空闲后重试')
    def switch(self,target,expected):
        self.idle()
        with contextlib.ExitStack() as stack:
            for key in ['THOR_GPU_LOCK','THOR_PIPELINE_LOCK']:
                f=stack.enter_context(open(os.environ[key],'rb'))
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.idle();old=self.valid(self.current);target=self.valid(target)
            require(target!=old,'当前已是该版本')
            self.update('verify','正在运行候选引擎自检')
            got=self.probe(target,True)
            require(not expected or got==expected,'版本不匹配')
            self.idle()
            journal=self.root/'pending';put(journal,str(old).encode())
            try:
                self.point(target)
                require(self.probe(self.current,True)==got,'切换后自检失败')
                put(self.prev,str(old).encode());journal.unlink();self.version=got
            except BaseException:
                self.point(old);journal.unlink(missing_ok=True);raise
            self.update('done','已切换至 '+got+'，引擎自检通过')
            for path in self.root.glob('v*-*'):
                if path.is_symlink() or not path.is_dir() or not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+-[0-9a-f]{12}',path.name):continue
                if (path/'bin/tela-native').resolve() in (target,old):continue
                try:
                    receipt=signed((path/'release.json').read_bytes())
                    if path.name=='v'+receipt['version']+'-'+receipt['engine'][:12]:
                        shutil.rmtree(path)
                        (self.root/(receipt['sha256']+'.tar.gz')).unlink(missing_ok=True)
                except Exception:pass
    def work(self,action,desired):
        try:
            if action=='check':
                self.refresh();self.update('ready','已核验最新签名清单')
            elif action=='rollback':
                self.switch(Path(self.prev.read_text()),None)
            else:
                m=self.manifest
                require(m and m['version']==desired and ver(desired)>ver(self.version),'请重新检查更新')
                self.idle();self.switch(self.prepare(m),desired)
        except BlockingIOError:self.update('error','算力或流水线正在使用，请稍后重试')
        except ValueError as exc:self.update('error',str(exc)[:135])
        except Exception as exc:self.update('error',('在线检查未完成，保留已验证的缓存' if action=='check' else '未完成切换，请检查网络及安装目录')+' ('+type(exc).__name__+')')
        finally:self.mu.release()
    def start(self,action,desired=None):
        if not self.mu.acquire(False):return False
        self.update('checking','正在检查更新' if action=='check' else '正在准备引擎切换')
        threading.Thread(target=self.work,args=(action,desired),daemon=True).start()
        return True
def install(a,managed):
    from fastapi import Request,HTTPException
    if platform.machine() not in ('aarch64','arm64'):return
    root=Path(os.environ['THOR_STUDIO_STATE']).resolve()/'engine-channel'
    bridge=Path(a.__file__).resolve().parents[1]/'bin'/'tela'
    launcher=str(bridge) if bridge.is_file() else os.environ.get('THOR_TELA_LAUNCHER') or str(bridge)
    c=Channel(a,root,os.environ['THOR_TELA_BINARY'],launcher)
    os.environ['THOR_TELA_BINARY']=str(c.current)
    managed.READ.add(API);managed.POST.add(API)
    @a.app.get(API)
    def status():return c.info()
    @a.app.post(API)
    async def action(request:Request):
        if not request.headers.get('origin') or request.headers.get('x-thor-engine')!='1' or request.headers.get('content-type','').split(';')[0]!='application/json':
            raise HTTPException(403,'Studio same-origin request required')
        body=await request.json()
        if not isinstance(body,dict) or body.get('action') not in ('check','upgrade','rollback'):raise HTTPException(400,'Unknown action')
        if body.get('action')!='check' and body.get('current')!=c.version:raise HTTPException(409,'Refresh Studio first')
        if not c.start(body['action'],body.get('target')):raise HTTPException(409,'Busy')
        return c.info()
