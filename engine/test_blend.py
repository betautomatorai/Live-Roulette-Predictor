import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from blend_trial import lock,evaluate,blend_index
from rear import trace_speed

class Trials(unittest.TestCase):
    def test_trace(self):
        pts=[(i*.04,.12-i*.03,14) for i in range(5)]
        self.assertEqual(trace_speed(pts,.16),trace_speed(pts,.23))
        self.assertIsNone(trace_speed(pts,.36))
        self.assertIsNone(trace_speed([(0,.02,4),(.025,.06,4),(.05,.10,4)],.09))
    def test_wrap(self):
        self.assertEqual(blend_index(36,1),0)
        self.assertEqual(blend_index(1,36),0)
        self.assertEqual(blend_index(36,0),36)
    def test_prospective(self):
        with TemporaryDirectory() as d:
            folder=Path(d)
            info=dict(at=5,elapsed=4,timer=16,state='locked',width=12,centre=0,math=0)
            self.assertEqual(lock(folder,info),0)
            self.assertIsNone(lock(folder,dict(info,elapsed=14)))
            self.assertIsNone(lock(folder,dict(info,width=18)))
            self.assertEqual(evaluate(folder),[])
            (folder/'astra-comparison.csv').write_text('spin,lock,astra,math,width,actual,astra_result,math_result\n1,5,0,0,12,0,exact,exact\n')
            self.assertEqual(evaluate(folder)[0]['blend_result'],'exact')
