import csv, queue, unittest
from pathlib import Path
from unittest.mock import patch
from capture import Session,Gate,Side
from live_analysis import crossings
import math

class ReloadTests(unittest.TestCase):
    def test_idle_only(self):
        s=Session({},[],False,queue.Queue())
        gate,side=Gate(),Side()
        gate.n=7
        gate.rows=[(1,)]
        s.reload_pending.set()
        self.assertIs(s.refresh_trackers(gate,side)[0],gate)
        gate.rows=[]
        side.box=(1,2,3)
        self.assertIs(s.refresh_trackers(gate,side)[0],gate)
        self.assertTrue(s.reload_pending.is_set())
        side.box=None
        a,b=s.refresh_trackers(gate,side)
        self.assertIsNot(a,gate)
        self.assertIsNot(b,side)
        self.assertEqual(a.n,7)
        self.assertFalse(s.reload_pending.is_set())
    def test_failure(self):
        s=Session({},[],False,queue.Queue())
        gate,side=Gate(),Side()
        s.reload_pending.set()
        with patch('capture.CODE',Path('nonexistent_test_dir')):
            self.assertEqual(s.refresh_trackers(gate,side),(gate,side))
        self.assertIn('failed',s.events.get()[1])
    def test_partial_turns(self):
        for sign in [-1,1]:
            rows=[dict(seconds=i/30,ball_turn=(sign*i/60+.25)%1) for i in range(91)]
            self.assertEqual(crossings(rows,sign),[30.0])
            self.assertEqual(crossings(rows[:25],sign),[])
            self.assertEqual(crossings(rows,-sign),[])
