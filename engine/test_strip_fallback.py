import unittest
from history_strip import History

class StripFallback(unittest.TestCase):
    def test_requires_agreement_and_shift(self):
        for agree in (True,False):
            h=History(None)
            before=[1,2,3,4,5,6,None,None,None,None,None]
            after=[0,1,2,3,4,5,6,None,None,None,None]
            def read(line,threshold=.55):
                values=line.copy()
                if threshold==.55:
                    values[0 if line is after else 5]=None
                if threshold==.65 and not agree:
                    values[0 if line is after else 5]=10
                return values
            h.read=read
            for t in (0,1,2):
                self.assertIsNone(h.observe(before,t,t))
            for t in (4,5):
                self.assertIsNone(h.observe(after,t,t))
            self.assertEqual(h.observe(after,6,6),0 if agree else None)

class Alignment(unittest.TestCase):
    def test_partial_strip_and_grid(self):
        from history_strip import anchored_choices
        for left,y,expected in [(1145,621,619),(1038.5,600,434),(1118,621,619)]:
            count,x,top,pitch=anchored_choices([(7,left,y,27)],1480,743)[0]
            self.assertEqual(count,11)
            self.assertAlmostEqual(x,1036,delta=1)
            self.assertAlmostEqual(top,expected,delta=1)
