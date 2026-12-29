from browser_sectors import *
from pathlib import Path
import unittest,tempfile

class Trial(unittest.TestCase):
    def test_wrap(self):
        target=[36,0,1,4,5,6,7,11,12,13,20,21]
        c=Counter(ORDER[i] for i in target)
        groups=best(c)
        self.assertTrue(all(2<=len(g)<=4 for g in groups))
        self.assertEqual(set(sum(groups,())),set(c))
    def test_lock(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            (folder/'live-grid-results.csv').write_text('newestRank,number\n'+''.join(f'{i},{i%37}\n' for i in range(1,90)))
            log=folder/'scores.csv'
            log.write_text('spin,conflict,banner,banner_s\n')
            first=trial(folder,5)
            n=first['groups'][0]['picks'][0]
            with log.open('a') as f:f.write(f'1,False,{n},3\n2,False,{n},15\n3,True,2,22\n')
            card=trial(folder,24)
            self.assertEqual((card['total'],card['hits'],card['skipped']),(1,1,2))
            self.assertEqual(card,trial(folder,28))
            self.assertEqual(card['n'],90)
            self.assertEqual(card['result']['groups'],[g['picks'] for g in first['groups']])
            self.assertEqual(card['result']['hit'],1)
            missed=next(x for x in range(37) if all(x not in g['picks'] for g in card['groups']))
            with log.open('a') as f:f.write(f'4,False,{missed},35\n')
            next_card=trial(folder,40)
            self.assertEqual((next_card['result']['hit'],next_card['run'],next_card['peak']),(0,1,1))
