import unittest, tempfile, csv
from pathlib import Path
from cycle60 import Cycle,sector,BASE

class TestCycle(unittest.TestCase):
    def test_schedule(self):
        with (Path(__file__).resolve().parents[1]/'research'/'rounds.csv').open() as f:
            rows=list(csv.DictReader(f))[:BASE]
        self.assertEqual(len(rows),BASE)
        self.assertEqual([int(int(r['actual']) in sector(i)) for i,r in enumerate(rows)],[int(r['fit60']) for r in rows])

    def test_resume(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'trial.db'
            c=Cycle(path,'one')
            self.assertEqual(c.state()['step'],4)
            for actual,conflict in [(None,False),(0,True)]:
                self.assertEqual(c.settle(dict(banner=actual,spin=1,conflict=conflict))['total'],0)
            for i in range(57):
                row=dict(spin=i,banner=next(x for x in range(37) if x not in c.state()['picks']),conflict=False)
                c.settle(row)
                self.assertEqual(c.settle(row)['total'],i+1)
            c.db.close()
            c=Cycle(path,'two')
            self.assertEqual(c.state()['step'],1)
            s=c.settle(dict(spin=1,banner=9,conflict=False))
            self.assertEqual((s['hits'],s['total'],s['run'],s['peak']),(1,58,0,57))
            c.db.close()
