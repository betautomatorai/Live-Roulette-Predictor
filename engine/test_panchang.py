import unittest,tempfile
from unittest.mock import patch
import panchang_shadow as shadow
try:import swisseph
except ImportError:raise unittest.SkipTest("Optional calendar dependency")
from panchang_study import *
from score import Board
from research import snapshot

class TestPanchang(unittest.TestCase):
    def test_bengaluru(self):
        dt=datetime(2026,12,26,4,15,tzinfo=IST)
        self.assertEqual(signature(calendar(dt)),('Friday','Krishna Tritiya','Pushya','Indra','Vanija','Venus','Night'))
        self.assertEqual(calendar(dt+timedelta(minutes=3))['yoga'],'Vaidhriti')
        morning=calendar(dt.replace(hour=7))
        self.assertEqual(morning['vara'],'Saturday')
        self.assertEqual(morning['period'],'Gulika')
        self.assertEqual(morning['hora'],'Saturn')
    def test_shadow(self):
        with tempfile.TemporaryDirectory() as f,patch.object(shadow,'ROOT',Path(f)):
            folder=Path(f)/'sessions'/'20300101-010101-000000'
            folder.mkdir(parents=True)
            events=[]
            b=Board(lambda **v:events.append(v))
            b.begin(folder,1,0)
            b.lock(dict(spin=1,picks=pockets(0,12),at=1))
            q=read(folder/'panchang-locks.csv')
            self.assertEqual(len(q),1)
            self.assertNotIn('actual',q[0])
            self.assertEqual(len(set(q[0]['panchang15'].split())),15)
            b.number=0;b.read_at=10;b.finish()
            self.assertEqual(read(folder/'panchang-results.csv')[0]['actual'],'0')
            self.assertEqual(snapshot(folder)['calendarTrial']['n'],1)
            b.begin(folder,2,20)
            b.lock(dict(spin=2,picks=pockets(5,12),at=21))
            b.finish()
            self.assertEqual(len(read(folder/'panchang-results.csv')),1)
            self.assertFalse(any('note' in x for x in events))

