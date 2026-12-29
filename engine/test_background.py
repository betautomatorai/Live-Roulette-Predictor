import unittest,tempfile,csv
from pathlib import Path
from early import estimate, sector
from history_strip import History
from score import Board
from calibrate import ORDER
from unittest.mock import Mock
import numpy as np
import cv2
from rear import Arc

class BackgroundTests(unittest.TestCase):
    def test_width_and_lock(self):
        for size in range(5,19):
            nums=sector(0,size)
            self.assertEqual(len(set(nums)),size)
            self.assertEqual(nums[(size-1)//2],0)
            self.assertEqual(nums[-1],ORDER[size//2])
        events=[]
        board=Board(lambda **d:events.append(d))
        with tempfile.TemporaryDirectory() as folder:
            early=estimate([(1,2,60,-12),(2,3,55,-12)],-12,(2.7,.06),3.05,18)
            board.preview(early)
            board.begin(Path(folder),1,6)
            board.lock(dict(spin=1,picks=sector(25,7),at=9))
            board.number=early['centre']
            board.end(dict(spin=1,end_s=14))
            self.assertEqual(events[-1]['verdict']['method'],'rear')
            self.assertEqual(events[-1]['verdict']['sector'],' '.join(map(str,early['picks'])))
            self.assertEqual(events[-1]['verdict']['verdict'],'exact')
    def test_bad_motion(self):
        data=[(1,2,60,-12),(2,3,55,-12)]
        for turns,wheel,zero in [(data,12,(2,0)),(data,-12,None),(data,-12,(-4,0)),(data[:1],-12,(2,0))]:
            self.assertIsNone(estimate(turns,wheel,zero,3,7))
    def test_history_shift(self):
        history=History(None)
        seq=[29,9,16,2,17,2,30,11,4,24,0]
        history.read=Mock(return_value=seq)
        for t in [.2,.4,.6,3.2,3.4,3.6]:
            self.assertIsNone(history.observe(True,t,t))
        history.read.return_value=[15]+seq[:-1]
        for t in [4,4.2]:self.assertIsNone(history.observe(True,t,t))
        self.assertEqual(history.observe(True,4.4,4.4),15)
    def test_arc_rotation(self):
        arc=Arc((320,175,110,.25))
        for i in range(55):
            t=i/25
            f=np.zeros((400,640,3),np.uint8)
            for j in range(37):
                if j%2==0 and j:continue
                a=360*(j/37+t*14/60)-90
                cv2.ellipse(f,(320,203),(110,28),0,a-4,a+4,(0,0,195) if j else (0,180,0),8)
            arc.update(f,t)
        self.assertFalse(arc.dead)
        self.assertAlmostEqual(arc.wheel,14,delta=1)


class EarlyMotionTests(unittest.TestCase):
    def test_arc_speed_and_reversals(self):
        from rear import trace_speed
        pts=[(i*.04,.12-i*.03,14) for i in range(5)]
        self.assertAlmostEqual(trace_speed(pts,.16)[1],-45)
        self.assertIsNone(trace_speed(pts[:2],.04))
        self.assertIsNone(trace_speed([(0,.1,10),(.04,.03,11),(.08,.1,13)],.08))

    def test_timer_sequence(self):
        from clock_probe import Countdown
        timer=Countdown()
        for i in range(21):
            n=10-i//5
            timer.read=lambda f,r:[(130,110,18,n)]
            timer.update(None,i*.2,None)
        self.assertEqual(timer.latest[1],6)

    def test_direction_guard(self):
        from early import expected_direction,project
        history=[dict(seconds=8,wheel_last_valid_rpm=w) for w in (15,-17,16,-15)]
        self.assertEqual(expected_direction(history),1)
        self.assertIsNone(expected_direction(history[:-1]))
        self.assertIsNone(project(7,45,.09,15,(6,.1),12,'Rear arc',.14))
        self.assertIsNone(project(7,45,.09,-15,(2,.1),12,'Rear arc',.14))
        self.assertEqual(len(project(7,45,.09,-15,(6,.1),12,'Rear arc',.14)['picks']),12)

class PriorTests(unittest.TestCase):
    def test_prior_only(self):
        from prior_motion import predict,score
        rows=[dict(spin=i,at=i*38,pocket=ORDER[i%2],angle=.25,speed=(-1)**i*15,start=(-1)**i*18) for i in range(8)]
        self.assertIsNone(predict(rows[:5],12))
        guess=predict(rows[:6],12)
        self.assertEqual(guess['training'],5)
        self.assertEqual(guess['centre'],0)
        self.assertEqual(score(guess,0),'exact')
        self.assertEqual(score(guess,32),'sector')
        self.assertEqual(score(guess,10),'miss')
        rows[6]['pocket']=21
        self.assertEqual(predict(rows[:6],12),guess)
    def test_no_gap_training(self):
        from prior_motion import predict
        rows=[dict(spin=i,at=i*79,pocket=i,speed=15,start=16,angle=.5) for i in range(9)]
        self.assertIsNone(predict(rows,12))
