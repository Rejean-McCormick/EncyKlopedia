"""Transport aliases and per-mission copy feedback; no real clipboard required."""
import json, threading, unittest, urllib.request
from unittest.mock import patch
from encyk_v10 import posts, transfer, station, document_selection as sel, production as p
from test_v10_posts import PostsTests as Fixture

class TransferUX(unittest.TestCase):
    setUp=Fixture.setUp
    tearDown=Fixture.tearDown
    start=Fixture.start
    ret=Fixture.ret
    def prepare(self):
        self.start(); posts.fill(self.root,self.rs)
        return posts.report(self.root,self.rs)['lanes']
    def test_named_clipboard_and_persistent_status(self):
        lanes=self.prepare(); mid=lanes[0]['mission']['mission_id']; other=lanes[1]['mission']['mission_id']; path,manifest,_=transfer.mission(self.root,mid); before=path.read_bytes()
        with patch('encyk_v9.clipboard.copy_windows') as cp:
            result=transfer.copy(self.root,mid)
        self.assertTrue(result['ok']); self.assertEqual(result['filename'],mid+'.zip'); offered=cp.call_args.args[1]; self.assertEqual(offered.name,mid+'.zip'); self.assertEqual(offered.read_bytes(),before); self.assertEqual(path.read_bytes(),before); self.assertIn(mid+'_RETURN.zip',result['prompt'])
        lanes=posts.report(self.root,self.rs)['lanes']; self.assertEqual(lanes[0]['mission']['copied_sha256'],p.digest(path)); self.assertEqual(lanes[0]['mission']['state'],'READY'); self.assertNotIn('copied_sha256',lanes[1]['mission'])
        with patch('encyk_v9.clipboard.copy_windows',side_effect=OSError('fixture')):
            self.assertFalse(transfer.copy(self.root,other)['ok'])
        self.assertNotIn('copied_sha256',posts.report(self.root,self.rs)['lanes'][1]['mission'])
        posts.configure(self.root,'CONCENTRATED','FOUNDATION'); self.assertEqual(posts.report(self.root,self.rs)['lanes'][0]['mission']['copied_sha256'],p.digest(path))
        pack,ret=self.ret(mid,'REJECT'); sel.ingest(self.root,self.rs,pack,ret)
        state=posts.state(self.root);state['active']=True;posts.save(self.root,state);posts.fill(self.root,self.rs)
        new=posts.report(self.root,self.rs)['lanes'][0]['mission']; self.assertNotEqual(new['mission_id'],mid); self.assertNotIn('copied_sha256',new)
    def test_altered_alias_refused(self):
        mid=self.prepare()[0]['mission']['mission_id']; path,_,_=transfer.mission(self.root,mid); original=path.read_bytes(); offered=transfer.named_transfer(self.root,path,mid); offered.write_bytes(b'altered')
        with patch('encyk_v9.clipboard.copy_windows') as cp:
            self.assertFalse(transfer.copy(self.root,mid)['ok']); cp.assert_not_called()
        self.assertEqual(path.read_bytes(),original); self.assertNotIn('copied_sha256',posts.report(self.root,self.rs)['lanes'][0]['mission'])
    def test_http_download_and_copy(self):
        mid=self.prepare()[0]['mission']['mission_id']; path,_,_=transfer.mission(self.root,mid)
        c=station.Controller(self.root,None); server=station.LocalServer(('127.0.0.1',0),c); thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start(); url='http://127.0.0.1:'+str(server.server_port)
        def req(route,body=None):
            with urllib.request.urlopen(urllib.request.Request(url+route,data=None if body is None else json.dumps(body).encode(),headers={'X-EncyK-Token':c.token,'Content-Type':'application/json'}),timeout=30) as r:return r.read(),r.headers
        try:
            data,headers=req('/api/mission?id='+mid);self.assertEqual(data,path.read_bytes());self.assertEqual(headers['Content-Disposition'],'attachment; filename="'+mid+'.zip"')
            with patch('encyk_v9.clipboard.copy_windows'):
                result=json.loads(req('/api/clipboard',{'mission_id':mid})[0]);self.assertTrue(result['ok'])
            job=json.loads(req('/api/posts')[0])['lanes'][0]['mission'];self.assertEqual(job['copied_sha256'],result['sha256']);self.assertEqual(job['state'],'READY')
        finally:server.shutdown();server.server_close();thread.join(timeout=5)

del Fixture
