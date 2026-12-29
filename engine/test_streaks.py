import unittest,tempfile
from pathlib import Path
import numpy as np, cv2
from strip_locator import rows
from prior_motion import streak,records
from rpm_review import recent

class Checks(unittest.TestCase):
    def test_verified_only(self):
        self.assertEqual(streak(dict(verdict=v) for v in
            'miss skipped miss unverified sector miss exact miss'.split()),
            dict(current=1,longest=2,verified=6))

    def test_prelock(self):
        samples=[(8.9,14),(9.3,14.2),(9.9,14.1)]
        self.assertEqual(recent(samples+[(10.01,23)],10,15),14.1)
        for extra in [[(10,21)],[(10,-14)]]:
            self.assertIsNone(recent(samples+extra,10,15))
        self.assertIsNone(recent(samples,11,15))
        self.assertIsNone(recent(samples,10,-15))

    def test_green(self):
        f=np.zeros((696,1383,3),dtype=np.uint8)
        for i in range(20):
            col=(30,164,20) if i==3 else (0,0,210) if i%2 else (211,211,211)
            cv2.rectangle(f,(204+i*57,597),(212+i*57,615),col,-1)
        self.assertEqual(rows(f)[0][0],20)

    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            p=d/'scores.csv'
            p.write_text('spin,center,sector,banner,banner_s,optical,verdict,conflict\n1,8,0 8,2,31,0,unverified,True\n')
            (d/'score-review.csv').write_text('spin,actual\n1,0\n')
            (d/'prior.csv').write_text('at,picks\n11,0 8\n')
            r=d/'prior-results.csv'
            r.write_text('spin,at,centre,actual,verdict\n1,11,0,,unverified\n')
            self.assertEqual(records(p)[0]['verdict'],'sector')
            self.assertEqual(records(r)[0]['verdict'],'exact')
            (d/'score-review.csv').write_text('spin,actual\n1,8\n')
            self.assertEqual(records(r)[0]['verdict'],'unverified')
            self.assertIn('unverified',p.read_text())
