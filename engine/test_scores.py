import csv
import tempfile
import unittest
from pathlib import Path
from score import Board
from calibrate import ORDER

class TestScore(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.events=[]
        self.b=Board(lambda **d:self.events.append(d))

    def test_counts(self):
        for i,(result,optical,key) in enumerate([(0,0,'exact'),(32,None,'sector'),(4,4,'miss'),(0,4,'unverified'),(None,0,'unverified'),(32,None,'skipped')],1):
            self.b.begin(self.root,i,0)
            self.b.begin(self.root,i,0)
            picks=ORDER[-3:]+ORDER[:4] if key!='skipped' else None
            self.b.lock(dict(spin=i,picks=picks,at=3))
            self.b.lock(dict(spin=i,picks=ORDER[:7],at=4))
            self.b.end(dict(spin=i,end_s=10,optical_number=optical))
            self.b.reader.observe=lambda frame,t:result
            self.b.observe(None,12)
            self.b.observe(None,19)
            self.assertEqual(self.events[-1]['verdict']['verdict'],key)
        self.assertEqual(self.b.counts,dict(exact=1,sector=1,miss=1,unverified=2,skipped=1))
        with (self.root/'scores.csv').open() as f:self.assertEqual(len(list(csv.DictReader(f))),6)

    def test_no_late_forecast(self):
        self.b.begin(self.root,1,0)
        self.b.reader.observe=lambda frame,t:0
        self.b.observe(None,5)
        self.b.lock(dict(spin=1,picks=ORDER[:7],at=6))
        self.b.end(dict(spin=1,end_s=7))
        self.assertEqual(self.events[-1]['verdict']['verdict'],'skipped')

    def test_banner_requires_repetition(self):
        import numpy as np
        img=np.zeros((540,960,3),'uint8')
        self.b.reader.read=lambda img:0
        self.assertIsNone(self.b.reader.observe(img,1))
        self.assertIsNone(self.b.reader.observe(img,1.1))
        self.assertEqual(self.b.reader.observe(img,1.2),0)


    def test_camera_cut_keeps_lock(self):
        self.b.begin(self.root,7,0)
        self.b.lock(dict(spin=7,picks=ORDER[-3:]+ORDER[:4],at=3))
        self.b.end(dict(spin=7,status='view lost',end_s=3.5))
        self.b.begin(self.root,8,5)
        self.b.lock(dict(spin=8,picks=ORDER[:7],at=8))
        self.b.number=0
        self.b.end(dict(spin=8,status='settled',end_s=12))
        self.assertEqual(self.b.counts['exact'],1)
        self.assertEqual(sum(self.b.counts.values()),1)
        self.assertEqual(self.events[-1]['verdict']['locked_s'],3)
