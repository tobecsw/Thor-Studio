from test_config import install
install()
import unittest,tempfile,pathlib,os,json,socket,threading,types,struct
from unittest.mock import patch
import serve_broker as b
import serve_ipc as ipc
import request_mapper as mapper
P=pathlib.Path
def safe(**kw):
 s={'temps':{'cpu':[40000],'gpu':[40000],'tj':[40000]},'pages_total':23040,'pages_free':23040,'rsvd':0,'swap':0,'ram_mib':5600,'low_count':0,'data_free':20*1024**3,'hd_free':6.5*1024**3,'real_media_busy':False,'pico_running':False,'own_locks':True,'studio_empty':True,'studio_known':True};s.update(kw);return s
class Broker(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=P(self.tmp.name);self.b=b.Broker()
  self.env={'THOR_STUDIO_MODELS':str(self.root),'THOR_OUTPUT_ROOT':str(self.root),'THOR_STAGING_ROOT':str(self.root)}
  self.plan={'profile':{'startup':[['device','0']]},'body':{'prompt':'synthetic'},'endpoint':'/v1/videos','size':'480x832','output_size':'480x832','frames':56,'format':'mp4','output':str(self.root/'thor-render-x.mp4')}
  self.engine=self.root/'state/studio/engine-channel/qualified-r6-fixture/bin/tela-native';self.engine.parent.mkdir(parents=True);self.engine.touch();(self.engine.parents[2]/'current').symlink_to(self.engine)
  self.base=patch.object(b,'ENGINE_ROOT',self.root/'state/studio/engine-channel');self.base.start();self.mem=patch.object(b,'mem',return_value={'MemAvailable':5600*1024});self.mem.start()
  self.guard=patch.object(b,'snapshot',return_value=safe());self.guard.start()
  self.mode=patch.object(b,'write_mode');self.mode.start()
 def tearDown(self):
  self.mem.stop();self.base.stop();self.guard.stop();self.mode.stop();self.tmp.cleanup()
 def test_body_cap_exact(self):
  self.assertEqual(b.body_cap(5600*1024),32*1024**2);self.assertEqual(b.body_cap(3499*1024),0);self.assertEqual(b.body_cap(4000*1024,3400*1024),11*1024**2);self.assertEqual(b.body_cap(3500*1024,3000*1024),0);self.assertRaises(ValueError,b.body_cap,5600*1024,2000*1024)
 def test_body_cap_low_before_submit(self):
  self.b.enabled=True
  with patch.object(b,'proc_studio',return_value=True),patch.object(b,'env_read',return_value=self.env),patch.object(b,'mem',return_value={'MemAvailable':3499*1024}),patch.object(mapper,'map_render') as mp,patch.object(self.b,'release') as r:
   self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'fallback');mp.assert_not_called();r.assert_called_once()
 def test_arm(self):self.assertTrue(self.b.arm()['ok']);self.assertTrue(self.b.enabled)
 def test_arm_pico(self):
  with patch.object(b,'snapshot',return_value=safe(pico_running=True)):self.assertFalse(self.b.arm()['ok'])
 def test_arm_busy(self):
  with patch.object(b,'snapshot',return_value=safe(studio_empty=False)):self.assertFalse(self.b.arm()['ok'])
 def test_arm_bad_temp(self):
  with patch.object(b,'snapshot',return_value=safe(temps={'cpu':[75000],'gpu':[40000],'tj':[40000]})):self.assertFalse(self.b.arm()['ok'])
 def test_arm_partial_pool(self):
  with patch.object(b,'snapshot',return_value=safe(pages_free=22000)):self.assertFalse(self.b.arm()['ok'])
 def test_arm_swap(self):
  with patch.object(b,'snapshot',return_value=safe(swap=1024)):self.assertFalse(self.b.arm()['ok'])
 def test_off_fallback(self):self.assertEqual(self.b.invoke(['render'],999)['kind'],'fallback')
 def test_fault_no_fallback(self):
  self.b.fault='invalid';self.assertEqual(self.b.invoke(['render'],999)['kind'],'error')
 def test_invalid_peer(self):
  self.b.enabled=True
  with patch.object(b,'proc_studio',return_value=False):self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'error')
 def test_unsupported_drains(self):
  self.b.enabled=True
  with patch.object(b,'proc_studio',return_value=True),patch.object(b,'env_read',return_value=self.env),patch.object(mapper,'map_render',return_value=None),patch.object(self.b,'release') as r:
   self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'fallback');r.assert_called_once()
 def test_unsupported_release_failure_is_not_fallback(self):
  self.b.enabled=True
  with patch.object(b,'proc_studio',return_value=True),patch.object(b,'env_read',return_value=self.env),patch.object(mapper,'map_render',return_value=None),patch.object(self.b,'release',side_effect=RuntimeError('unsafe')):
   self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'error');self.assertTrue(self.b.fault)
 def test_busy_no_second_submit(self):
  self.b.serial.acquire()
  try:self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'error')
  finally:self.b.serial.release()
 def test_submit_success(self):
  self.b.enabled=True;self.b.ch=object();self.b.profile=self.plan['profile'];self.b.key='fixture'
  calls=[]
  def req(port,method,path,*args,**kw):
   calls.append((method,path))
   if method=='POST':return 202,b'{"id":"vid_fixture"}'
   if method=='DELETE':return 204,b''
   return 200,b'{"status":"completed"}'
  with patch.object(b,'proc_studio',return_value=True),patch.object(b,'env_read',return_value=self.env),patch.object(mapper,'map_render',return_value=self.plan),patch.object(b,'exact_child',return_value=True),patch.object(b,'http',side_effect=req),patch.object(b,'stream_artifact'),patch.object(b,'validate_health',return_value={'vram_loaded':True,'renders':2}),patch.object(b,'getjson',return_value={}):
   self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'ok')
  self.assertEqual(calls.count(('POST','/v1/videos')),1);self.assertFalse(self.b.active)
 def test_submit_uncertain_no_replay(self):
  self.b.enabled=True;self.b.ch=object();self.b.profile=self.plan['profile'];self.b.key='fixture'
  with patch.object(b,'proc_studio',return_value=True),patch.object(b,'env_read',return_value=self.env),patch.object(mapper,'map_render',return_value=self.plan),patch.object(b,'exact_child',return_value=True),patch.object(b,'http',side_effect=TimeoutError()) as r:
   self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'error');self.assertTrue(self.b.uncertain);self.assertFalse(self.b.enabled);r.assert_called_once()
   self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'error');r.assert_called_once()
 def test_static_must_be_leased(self):
  self.b.enabled=True;self.b.ch=object();self.b.profile=self.plan['profile'];self.b.key='fixture';self.plan.update(endpoint='/v1/images/generations')
  def req(port,method,path,*a,**kw):
   self.assertTrue(self.b.active)
   return 200,b'{"data":[{"url":"http://127.0.0.1:18765/v1/images/img_fixture/content"}]}'
  with patch.object(b,'proc_studio',return_value=True),patch.object(b,'env_read',return_value=self.env),patch.object(mapper,'map_render',return_value=self.plan),patch.object(b,'exact_child',return_value=True),patch.object(b,'http',side_effect=req),patch.object(b,'stream_artifact'),patch.object(b,'validate_health',return_value={'vram_loaded':True,'renders':2}),patch.object(b,'getjson',return_value={}):
   self.assertEqual(self.b.invoke(['render'],99,str(self.engine))['kind'],'ok')
  self.assertFalse(self.b.active)
 def test_drain_gate(self):
  gate=self.root/'gate';gate.touch()
  with patch.object(b,'GATE',gate),patch.object(self.b,'release') as r,patch.object(b,'write_mode') as m:
   self.b.enabled=True;self.assertTrue(self.b.drain(True)['ok']);self.assertFalse(self.b.enabled);r.assert_called_once();self.assertEqual([x.args for x in m.call_args_list],[('drain',),('pico',)])
 def test_drain_uncertain(self):
  gate=self.root/'gate';gate.touch();self.b.uncertain=True
  with patch.object(b,'GATE',gate),patch.object(self.b,'release') as r:
   self.assertFalse(self.b.drain(True)['ok']);r.assert_not_called()
class IPC(unittest.TestCase):
 def test_route_gpu(self):
  for p in ('/api/generate/image','/api/generate/video','/api/generate/swap','/api/history/a/rerun','/api/refmod','/api/quantize'):
   self.assertTrue(ipc.is_gpu_admission('POST',p))
 def test_route_cancel_unchanged(self):
  for p in ('/api/task/cancel','/api/queue/clear','/api/llm/models','/api/ai-write-prompt'):
   self.assertFalse(ipc.is_gpu_admission('POST',p))
 def test_gate(self):
  with tempfile.TemporaryDirectory() as td:
   r=P(td);g=r/'gate';g.touch(mode=0o600);mode=r/'mode';mode.write_text('open');mode.chmod(0o600)
   with patch.object(ipc,'RUN',r),patch.object(ipc,'GATE',g),patch.object(ipc,'MODE',mode):
    with ipc.admission('POST','/api/generate/video') as ok:self.assertTrue(ok)
    for value in ('drain','pico','unknown'):
     mode.write_text(value)
     with ipc.admission('POST','/api/generate/video') as ok:self.assertFalse(ok)
    with ipc.admission('POST','/api/task/cancel') as ok:self.assertTrue(ok)
 def test_peer_service_identity(self):
  from unittest.mock import MagicMock,Mock
  s=Mock();s.getsockopt.return_value=struct.pack('3i',123,1000,1000);p=MagicMock();p.stat.return_value=types.SimpleNamespace(st_uid=1000);p.__truediv__.return_value.read_text.return_value='0::/system.slice/thor-tela-resident.service'
  with patch.object(ipc,'Path',return_value=p):ipc.peer_verified(s)
  s.getsockopt.return_value=struct.pack('3i',123,1001,1001)
  self.assertRaises(PermissionError,ipc.peer_verified,s)
 def test_frame_roundtrip(self):
  x,y=socket.socketpair()
  try:b.send(x,{'op':'status'});self.assertEqual(b.recv(y),{'op':'status'})
  finally:x.close();y.close()
 def test_frame_oversize(self):
  x,y=socket.socketpair()
  try:x.sendall(b'\xff\xff\xff\xff');self.assertRaises(ValueError,b.recv,y)
  finally:x.close();y.close()
if __name__=='__main__':unittest.main()
