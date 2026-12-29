import unittest,tempfile,queue,time
from types import SimpleNamespace
from pathlib import Path
from astra_trial import poll,summary,picks,numeric
from review_scores import records

class Comparison(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.s=SimpleNamespace(folder=self.folder,prior={'at':10})
        self.source=SimpleNamespace(session=self.s,board=SimpleNamespace(n=None,number=32,send=lambda **kw:None))
    def respond(self,at,t,centre):
        info=dict(at=at,timer=16,pairs=10,width=12,math=22,state='waiting',model='gpt-6.3-astra')
        q=queue.Queue()
        q.put(('ready',centre))
        self.s.astra_job=(info,q,time.monotonic())
        self.s.astra_card=info
        self.s.prior={'at':at}
        poll(self.source,t)
    def test_on_time_and_late(self):
        self.respond(10,13,0)
        self.respond(50,65,9)
        self.respond(90,95,3)
        (self.folder/'prior-results.csv').write_text('at,spin,actual,verdict\n10,2,0,miss\n50,4,9,exact\n90,6,,unverified\n')
        out=summary(self.folder)
        self.assertEqual((out['hits'],out['exact'],out['total'],out['baseline'],out['late']),(1,1,1,0,1))
        self.assertEqual(picks(0,12)[5],0)
    def test_known_outcome(self):
        self.source.board.n=4
        self.respond(10,12,32)
        self.assertEqual(records(self.folder/'astra-locks.csv')[0]['state'],'late')
    def test_blind(self):
        rows=[dict(pocket=i,speed=-15,start=-16,angle=.25,at=i*36) for i in [1,2,3,8]]
        data=numeric(rows,12)
        self.assertEqual(len(data['pairs']),2)
        self.assertEqual(data['current'],[8,-15,-16,90])
        self.assertNotIn('math',data)

    def test_remember_setting(self):
        from dealer import comparison_setting
        a,b,c=[self.folder/x for x in 'abc']
        for d in (a,b,c):d.mkdir()
        self.assertFalse(comparison_setting(a))
        comparison_setting(a,True)
        self.assertTrue(comparison_setting(b))
        comparison_setting(b,False)
        self.assertFalse(comparison_setting(c))
    def test_progress(self):
        from prior_motion import show_progress
        from unittest.mock import patch
        events=[]
        self.source.board.send=lambda **v:events.append(v)
        (self.folder/'astra-enabled').touch()
        with patch('prior_motion.training_rows',return_value=[dict(at=i) for i in (1,37,110,146)]):
            show_progress(self.source,148)
        self.assertEqual(events[0]['astraProgress']['pairs'],2)
