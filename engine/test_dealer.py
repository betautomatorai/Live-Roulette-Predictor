import unittest, queue, json, http.client
from dealer import bridge,signal
from presence import Presence

class DealerTests(unittest.TestCase):
    def test_alias(self):
        q=queue.Queue()
        server,link=bridge(q)
        try:
            for origin,valid in [(None,True),('null',True),('file://',True),('https://example.org',False)]:
                conn=http.client.HTTPConnection('127.0.0.1',link['port'],timeout=3)
                conn.request('POST','/dealer',json.dumps(dict(token=link['token'],name='Demo')),
                             {'Origin':origin} if origin else {})
                resp=conn.getresponse()
                self.assertEqual(resp.status,204 if valid else 400)
                if valid:self.assertEqual(q.get_nowait(),'Demo')
                self.assertTrue(q.empty())
                conn.close()
        finally:
            server.shutdown()
            server.server_close()
    def test_motion(self):
        p=Presence()
        for i in range(5):p.observe(i,.5,False,False)
        p.observe(6,None,True,True)
        for i in range(7,13):self.assertFalse(p.observe(i,.5,False,False))
        for i in range(13,17):p.observe(i,.72,True,False)
        for i in range(17,21):out=p.observe(i,.5,True,False)
        self.assertTrue(out)
    def test_shift(self):
        h=[dict(start_s=i*36,wheel_early=(-1)**i*(15 if i<8 else 18),seconds=10) for i in range(12)]
        self.assertTrue(signal(h,0))
        self.assertFalse(signal(h,36))
        h[-1]['wheel_early']=14
        self.assertFalse(signal(h,0))

    def test_forward_only(self):
        from drift import choose,evaluate
        hits={k:int(k==1) for k in range(-3,4)}
        self.assertEqual(choose([hits]*17),0)
        rows=[(i*35,i*35+20,hits) for i in range(20)]
        self.assertEqual(evaluate(rows),dict(tested=2,changed=2,original=0,adjusted=2))
        rows[17]=(595,640,hits)
        self.assertEqual(evaluate(rows)['tested'],1)

    def test_live_comparison(self):
        from drift import record,records
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        with TemporaryDirectory() as d:
            folder=Path(d)
            record(SimpleNamespace(folder=folder),dict(at=1,centre=32,wheel_rpm=15,picks=[0,32,15]))
            r=records(folder/'motion-comparison.csv')[0]
            self.assertEqual((r['original_centre'],r['candidate'],r['tested']),('32','32','0'))

    def test_auto_handover(self):
        from dealer import handover,update
        from types import SimpleNamespace
        from tempfile import TemporaryDirectory
        from pathlib import Path
        p=Presence()
        for new,cut,expected in [((40,40,180),False,True),((180,40,40),False,False),((40,40,180),True,False)]:
            p.reset()
            for i in range(6):p.observe(i*.4,.5,False,False,(180,40,40))
            for i in range(6,14):p.observe(i*.4,None,True,cut and i==10)
            for i in range(14,18):p.observe(i*.4,.51,True,False,new)
            self.assertEqual(p.likely,expected)
        with TemporaryDirectory() as folder:
            s=SimpleNamespace(folder=Path(folder),shift=0,alias='Test',shift_start=0,checked_at=0,
                dealer_link={},dealer_version=3,inbox=queue.Queue(),history=[])
            handover(s,70,True)
            self.assertEqual(s.shift,1)
            s.inbox.put(None)
            update(SimpleNamespace(session=s,board=SimpleNamespace(send=lambda **kw:None)),80)
            self.assertEqual((s.shift,s.alias,s.shift_start),(0,'Test',0))
            self.assertIn('reverted',(s.folder/'dealers.csv').read_text())
