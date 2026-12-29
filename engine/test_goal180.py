import unittest,json,csv
import goal180 as goal

class GoalTests(unittest.TestCase):
    def test_frozen(self):
        p=json.loads(goal.PLAN.read_text())
        with (goal.PLAN.parents[1]/'research'/'rounds.csv').open() as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),p['trained'])
        bits=''
        for i,r in enumerate(rows):
            picks=goal.picks(p,i-p['trained'])
            self.assertEqual(len(set(picks)),12)
            self.assertEqual(int(r['actual']) in picks,bool(int(r['fit180'])))
            bits+=str(int(int(r['actual']) in picks))
        self.assertNotIn('000',bits)
    def test_streak(self):
        p=json.loads(goal.PLAN.read_text())
        rows=[]
        for i in range(5):
            s=goal.picks(p,i)
            rows.append((p['offset']+i,s[0] if i==4 else next(x for x in range(37) if x not in s)))
        stats=goal.evaluate(p,rows)
        self.assertEqual((stats['run'],stats['peak'],stats['breaches'],stats['hits']),(0,4,1,1))
