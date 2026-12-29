import json,queue,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import astra_trial as astra
from research import snapshot,write

class MotionTest(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        f=Path(directory.name)
        self.s=SimpleNamespace(folder=f,shift_start=10)
        self.source=SimpleNamespace(session=self.s,board=SimpleNamespace(n=None,number=None,send=lambda **v:None))
        opposite=dict(at=20,resultAt=21,first=50,ball=42,wheel=-15,view='rear_arc',actual=1,dealer='private')
        self.s.lab_packet=dict(rows=[dict(opposite,at=2,resultAt=3),opposite,
              dict(opposite,first=60,at=25,resultAt=26),dict(opposite,at=28,resultAt=30)])
        self.data=dict(at=30,first_rpm=54,current_rpm=51,wheel_rpm=-17,zero_age_s=.1)
        self.record=dict(width=12,countdown=5,view='rear_arc',quality='Strong',relative=68,angle=5,zero=90,
                         launch=dict(seen=29.8,angle=-31,hold=None,phase=19))
    def test_payload(self):
        with patch.object(astra.threading,'Thread') as worker:
            astra.start_live(self.source,self.data,self.record,.05,-.2)
            worker.assert_not_called()
            (self.s.folder/'astra-enabled').touch()
            astra.start_live(self.source,self.data,self.record,.05,-.2)
            payload=worker.call_args.kwargs['args'][1]
            self.assertEqual(payload['shiftStats']['firstBallAbsRPM'],[2,55,5])
            self.assertEqual(payload['motion']['firstOrCrossingDeg'],-31)
            self.assertEqual(payload['motion']['relativeRPM'],68)
            self.assertEqual(payload['motion']['observedDragPerSec'],.05)
            self.assertIsNone(payload['motion']['possibleHoldDeg'])
            self.assertNotIn('private',json.dumps(payload))
            self.assertEqual(json.loads((self.s.folder/'astra-inputs.jsonl').read_text())['payload'],payload)
    def test_clock(self):
        for at,elapsed,timer,expected in [(30,2,6,'on_time'),(60,5,4,'research'),(90,2,None,'research'),(120,2,7,'late')]:
            q=queue.Queue()
            q.put(('ready',0))
            self.source.board.n=1 if at==120 else None
            self.source.board.number=7
            info=dict(at=at,width=12,timer=timer,model=astra.MODEL,state='waiting')
            self.s.live_job=info,q,time.monotonic()
            astra.poll_live(self.source,at+elapsed)
            self.assertEqual(info['state'],expected)
        write(self.s.folder,'scores.csv',[dict(spin=i,locked_s=t,banner_s=t+15,center=5,banner=0,method='rear_arc',
            sector=' '.join(map(str,range(12))),verdict='sector') for i,t in enumerate([30,60,90,120])])
        rows=snapshot(self.s.folder)['rows']
        self.assertEqual([r.get('LiveEarly') for r in rows],[0,None,None,None])
        self.assertEqual([r.get('AstraLive') for r in rows],[0,0,0,None])

