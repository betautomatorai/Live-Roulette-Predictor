import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from dealer import handover
from paired_result import recover,records
from selective import Gate

class LiveReview(unittest.TestCase):
    def test_strip_match_required(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            (d/'prior.csv').write_text('at,previous,after,centre,picks\n10,3,1,32,0 32 15\n')
            (d/'scores.csv').write_text('spin,banner,banner_s,locked_s,result_source,conflict,verdict\n1,3,5,1,history,False,miss\n2,0,39,18,history,False,sector\n')
            strip=d/'verified-strip.csv'
            strip.write_text('39,0,4\n')
            self.assertEqual(recover(d,70),[])
            strip.write_text('39,0,3\n')
            self.assertEqual(recover(d,49),[])
            self.assertEqual(recover(d,70)[0]['verdict'],'sector')
            self.assertEqual(len(records(d/'prior-results.csv')),1)
            (d/'prior-results.csv').write_text('at,verdict\n10,unverified\n')
            self.assertEqual(records(d/'prior-results.csv'),[dict(at='10',verdict='unverified')])

    def test_launch_motion(self):
        with TemporaryDirectory() as tmp:
            s=SimpleNamespace(folder=Path(tmp),shift=0,alias='',shift_start=0,checked_at=0,
                              dealer_reason='',timer=(59,2))
            handover(s,60,False)
            self.assertEqual(s.dealer_reason,'')
            handover(s,60,True)
            self.assertEqual(s.shift,1)
            self.assertEqual(s.dealer_reason,'Likely handover')

    def test_short_segment(self):
        gate=Gate()
        gate.n=3
        gate.next_diag=200
        gate.countdown.update=lambda *args:None
        board=SimpleNamespace(n=3,number=0,done=None,reader=None,finish=Mock(),read_at=100)
        source=SimpleNamespace(board=board,session=SimpleNamespace())
        with patch('__main__.source',source,create=True),patch('selective.prior_update'):
            gate.rows=[1]
            gate.diagnose(None,102)
            board.finish.assert_not_called()
            gate.rows=[]
            gate.diagnose(None,103)
            board.finish.assert_called_once()
