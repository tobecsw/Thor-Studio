from test_config import install
install()
import contextlib,http.server,json,os,pathlib,tempfile,threading,types,unittest
from unittest.mock import patch,Mock
import serve_broker as b
import serve_safety as safe
import request_mapper as mapper
P=pathlib.Path
PAYLOAD=b'fixture artifact bytes'*40000
HEALTH={'ok':True,'version':'0.6.3','idle_unload_seconds':0,'residency':{'preload_requested':False},'vram_loaded':True,'renders':1,'jobs_queued':0,'jobs_in_progress':0}
class Handler(http.server.BaseHTTPRequestHandler):
 protocol_version='HTTP/1.1'
 def log_message(self,*a):pass
 def sendb(self,code,data,declared=None):
  self.send_response(code);self.send_header('Content-Length',str(len(data) if declared is None else declared));self.end_headers()
  if data:
   try:self.wfile.write(data)
   except (BrokenPipeError,ConnectionResetError):pass # fixture client intentionally rejects invalid output
 def js(self,code,obj):self.sendb(code,json.dumps(obj).encode())
 def do_POST(self):
  self.server.calls.append(('POST',self.path));assert self.headers.get('Authorization')=='Bearer fixture';self.rfile.read(int(self.headers['Content-Length']))
  if self.path=='/v1/videos':self.js(202,{'id':'vid_fixture'})
  elif self.path=='/v1/images/generations':self.js(200,{'data':[{'url':'http://127.0.0.1:18765/v1/images/img_fixture/content'}]})
  else:self.js(400,{})
 def do_GET(self):
  self.server.calls.append(('GET',self.path))
  if self.path=='/health':self.js(200,HEALTH);return
  assert self.headers.get('Authorization')=='Bearer fixture'
  if self.path=='/v1/videos/vid_fixture':self.js(200,{'status':'completed'})
  elif self.path.endswith('/content'):
   if self.server.bad=='status':self.sendb(404,b'')
   elif self.server.bad=='length':self.sendb(200,b'',513*1024**2)
   else:self.sendb(200,PAYLOAD)
  else:self.js(404,{})
 def do_DELETE(self):
  self.server.calls.append(('DELETE',self.path));self.js(500 if self.server.bad=='delete' else 200,{'deleted':self.server.bad!='delete'})
def sample(**kw):
 d={'temps':{'cpu':[40000],'gpu':[40000],'tj':[40000]},'pages_total':23040,'pages_free':11000,'rsvd':0,'swap':0,'ram_mib':5600,'low_count':0,'data_free':20*1024**3,'hd_free':7*1024**3,'real_media_busy':False,'pico_running':False,'own_locks':True,'studio_known':True,'studio_empty':True};d.update(kw);return d
class HTTP(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.r=P(self.tmp.name);self.s=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);self.s.calls=[];self.s.bad=None;t=threading.Thread(target=self.s.serve_forever,daemon=True);t.start()
  self.stack=contextlib.ExitStack();self.stack.enter_context(patch.object(b,'PORT',self.s.server_port));self.stack.enter_context(patch.object(safe,'PORT',self.s.server_port));self.stack.enter_context(patch.object(b,'disk',return_value=20*1024**3))
  self.out=self.r/'thor-render-fixture.mp4'
 def tearDown(self):
  self.stack.close();self.s.shutdown();self.s.server_close();self.tmp.cleanup()
 def test_real_stream(self):
  b.stream_artifact('/v1/videos/vid_fixture/content',self.out,'fixture');self.assertEqual(self.out.read_bytes(),PAYLOAD);self.assertEqual(self.out.stat().st_mode&0o777,0o600)
 def test_real_stream_image(self):
  b.stream_artifact('/v1/images/img_fixture/content',self.out,'fixture');self.assertEqual(self.out.read_bytes(),PAYLOAD)
 def test_existing_output_not_overwritten(self):
  self.out.write_bytes(b'old');self.assertRaises(FileExistsError,b.stream_artifact,'/v1/videos/vid_fixture/content',self.out,'fixture');self.assertEqual(self.out.read_bytes(),b'old')
 def test_status_rejected(self):
  self.s.bad='status';self.assertRaises(RuntimeError,b.stream_artifact,'/v1/videos/vid_fixture/content',self.out,'fixture');self.assertFalse(self.out.exists())
 def test_declared_length_rejected(self):
  self.s.bad='length';self.assertRaises(RuntimeError,b.stream_artifact,'/v1/videos/vid_fixture/content',self.out,'fixture');self.assertFalse(self.out.exists())
 def test_route_rejected_before_network(self):
  self.assertRaises(ValueError,b.stream_artifact,'/private',self.out,'fixture');self.assertEqual(self.s.calls,[])
 def invoke(self,endpoint='/v1/videos'):
  root=self.r/'base';engine=root/'state/studio/engine-channel/qualified-r6-fixture/bin/tela-native';engine.parent.mkdir(parents=True);engine.touch();(engine.parents[2]/'current').symlink_to(engine)
  broker=b.Broker();broker.enabled=True;broker.ch=object();broker.key='fixture';profile={'startup':[['device','0']]};broker.profile=profile
  plan={'profile':profile,'body':{'prompt':'synthetic'},'endpoint':endpoint,'output_size':'480x832','frames':56 if endpoint=='/v1/videos' else 1,'output':str(self.out)}
  env={'THOR_STUDIO_MODELS':str(self.r),'THOR_OUTPUT_ROOT':str(self.r),'THOR_STAGING_ROOT':str(self.r)}
  with patch.object(b,'ENGINE_ROOT',root/'state/studio/engine-channel'),patch.object(b,'proc_studio',return_value=True),patch.object(b,'env_read',return_value=env),patch.object(b,'mem',return_value={'MemAvailable':5600*1024}),patch.object(b,'snapshot',return_value=sample()),patch.object(mapper,'map_render',return_value=plan),patch.object(b,'exact_child',return_value=True):
   result=broker.invoke(['render'],999,str(engine))
  return broker,result
 def test_complete_video_http_transaction(self):
  broker,result=self.invoke();self.assertEqual(result['kind'],'ok');self.assertTrue(result['resident']);self.assertEqual(self.out.read_bytes(),PAYLOAD);self.assertEqual(self.s.calls,[('POST','/v1/videos'),('GET','/v1/videos/vid_fixture'),('GET','/v1/videos/vid_fixture/content'),('DELETE','/v1/videos/vid_fixture'),('GET','/health')]);self.assertFalse(broker.active)
 def test_complete_image_http_transaction(self):
  broker,result=self.invoke('/v1/images/generations');self.assertEqual(result['kind'],'ok');self.assertTrue(result['resident']);self.assertEqual(self.out.read_bytes(),PAYLOAD);self.assertEqual(self.s.calls,[('POST','/v1/images/generations'),('GET','/v1/images/img_fixture/content'),('GET','/health')])
 def test_download_failure_no_replay(self):
  self.s.bad='status';broker,result=self.invoke();self.assertEqual(result['kind'],'error');self.assertIn('artifact_download',result['reason']);self.assertEqual(self.s.calls.count(('POST','/v1/videos')),1);self.assertFalse(self.out.exists());self.assertFalse(broker.enabled)
 def test_delete_failure_preserves_file_no_replay(self):
  self.s.bad='delete';broker,result=self.invoke();self.assertEqual(result['kind'],'ok');self.assertFalse(result['resident']);self.assertTrue(result['cleanup_pending']);self.assertEqual(self.out.read_bytes(),PAYLOAD);self.assertEqual(self.s.calls.count(('POST','/v1/videos')),1);self.assertFalse(broker.enabled)
if __name__=='__main__':unittest.main()
