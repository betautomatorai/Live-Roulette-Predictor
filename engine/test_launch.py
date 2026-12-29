import unittest, tempfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import cv2
from launch import Watch,turn,adjust,shift
from research import trial,records,write,snapshot

class TestLaunch(unittest.TestCase):
    def detect(self,stays=False,cut=False):
        w=Watch()
        frame=np.zeros((50,368,3),'f')
        cv2.circle(frame,(100,24),4,(220,220,220),-1)
        for i in range(6):w.observe(frame,i*.04)
        t=.5 if cut else .25
        w.observe(frame if stays else frame*0,t)
        return w.locate([(t,turn(100)+.04,24)],(t+.1,48,0,.1))
    def test_hold(self):
        self.assertAlmostEqual(self.detect()['hold'],turn(100)*360,places=2)
        self.assertIsNone(self.detect(stays=True)['hold'])
        self.assertIsNone(self.detect(cut=True)['hold'])
    def test_crossing(self):
        data=dict(at=30.1,centre=0,zero_age_s=.1,_start=dict(seen=29,crossing=30,angle=-23,hold=None))
        v=adjust(data,0,dict(ball=60,rotor=-15,relative=75),None,None,dict(Motion=0))
        self.assertIsNone(v['hold'])
        self.assertAlmostEqual(v['phase'],247)
    def test_matched_streaks(self):
        from research import launch_summary
        rows=[dict(version=2,width=12,model='Motion',countdown=4 if i else None,
                   original_hit=0,adjusted_hit=int(i==3)) for i in range(8)]
        all_rows,timed=launch_summary(rows)
        self.assertEqual((all_rows['original_failed'],timed['original_failed']),(2,1))
        self.assertEqual((all_rows['adjusted_peak'],timed['adjusted_peak']),(4,4))
        self.assertEqual(all_rows['adjusted_failed'],0)
    def test_models(self):
        with tempfile.TemporaryDirectory() as root:
            f=Path(root)
            s=SimpleNamespace(folder=f,prior=dict(at=90,centre=0,timer=16,picks=list(range(12))),
                astra_card=dict(at=90,state='locked',elapsed=4,centre=7,blend=23,
                  density=dict(centre=2,individual=list(range(12)))))
            source=SimpleNamespace(session=s,board=SimpleNamespace(send=lambda **kw:None))
            data=dict(at=100,centre=5,picks=list(range(12)),kind='Rear arc',countdown=4,
                current_rpm=-42,wheel_rpm=14,span=.4,zero_age_s=.1,
                _start=dict(seen=99.9,angle=-20,hold=None,left=None,dwell=None))
            trial(source,data,.9,.25)
            q=s.last_research_lock['launch']
            self.assertEqual(set(q['base']),{'Motion','Speed','Math','Astra','Blend','Limited','individual'})
            self.assertIn(q['adjusted']['Astra'],[shift(7,k) for k in range(-2,3)])
            self.assertEqual(len(set(q['adjusted']['individual'])),12)
            self.assertEqual(s.astra_card['centre'],7)
            write(f,'scores.csv',[dict(spin=1,locked_s=100,banner_s=120,center=5,banner=0,method='rear_arc',sector=' '.join(map(str,range(12))),verdict='sector')])
            self.assertEqual(snapshot(f)['rows'][0]['launch'],q)
            s.astra_card['elapsed']=12
            trial(source,dict(data,at=101,_start=dict(data['_start'],seen=100.9)),.9,.25)
            self.assertNotIn('Astra',s.last_research_lock['launch']['base'])

