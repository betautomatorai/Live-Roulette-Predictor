import unittest, tempfile, time, queue, csv, threading
from pathlib import Path
from unittest.mock import patch
import numpy as np
import cv2
import capture
from motion import demo, Sensor, DEFAULT, Runs, summarize, Track
from calibrate import Calibrator, ORDER

class LabTests(unittest.TestCase):
    def test_geometry_and_speed(self):
        c=Calibrator()
        for i in range(140):
            c.add(demo(i/24))
        settings,note=c.solve()
        self.assertIn('Both',note)
        self.assertEqual(sorted(ORDER),list(range(37)))
        s=Sensor(640,480,settings)
        runs=Runs()
        results=[]
        for i in range(600):
            t=i/30
            d=runs.push(t,*s.read(demo(t),t))
            if d:
                results.append(d)
        self.assertEqual(len(results),2)
        self.assertAlmostEqual(results[0]['ball_early'],139,delta=3)
        self.assertAlmostEqual(results[1]['ball_early']-results[0]['ball_early'],9,delta=1)
        self.assertLess(results[0]['wheel_early'],0)
        self.assertLess(results[0]['ball_change_abs_rpm'],-24)
    def test_no_marker(self):
        c=Calibrator()
        s=Sensor(640,480,DEFAULT)
        for i in range(60):
            f=np.zeros((480,640,3),np.uint8)
            c.add(f)
            self.assertEqual(s.read(f,i/30),(None,None,None,None))
        self.assertIn('No reliable',c.solve()[1])
    def test_wrap_gap_reverse(self):
        tr=Track(5,.23)
        for i in range(30):
            v=tr.update(i/30,(-2*i/30)%1)
        self.assertAlmostEqual(v,-120)
        self.assertIsNone(tr.update(2,.3))
    def test_simulation(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(capture,'HOME',Path(folder)):
            s=capture.Session('Demo',DEFAULT,False,queue.Queue())
            timer=threading.Timer(5.2,s.stop.set)
            timer.start()
            s.run()
            timer.cancel()
            self.assertIsNotNone(s.pending)
            self.assertEqual(len(s.pending),2)
            self.assertFalse(s.latest[-1])
            self.assertEqual(len(s.history),1)
            with (s.folder/'samples.csv').open() as f:
                rows=list(csv.DictReader(f))
            print('Samples',len(rows),'median analysis ms',np.median([float(r['process_ms']) for r in rows if r['duplicate']=='0']))
            self.assertGreater(len(rows),100)
            self.assertTrue((s.folder/'spins.csv').exists())

if __name__=='__main__':
    unittest.main()


