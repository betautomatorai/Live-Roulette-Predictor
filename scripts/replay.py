"""Recalculate every published schedule flag using local data only."""
import csv, sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
from cycle60 import sector, BASE
from fit_goal180 import optimize
from goal180 import picks, PLAN

def check(label,bits,records,column):
    assert bits==[int(row[column]) for row in records],label
    run=max(map(len,''.join(map(str,bits)).split('1')))
    print(f'{label:24} {sum(bits):3}/{len(bits)}   {sum(bits)/len(bits):.2%}   longest miss {run}')

def main():
    with (ROOT/'research'/'rounds.csv').open() as f:
        rows=[dict(r,actual=int(r['actual']),round=int(r['round'])) for r in csv.DictReader(f)]
    assert [r['round'] for r in rows]==list(range(1,865))
    check('60-step fit',[int(r['actual'] in sector(i)) for i,r in enumerate(rows[:BASE])],rows[:BASE],'fit60')
    plan=json.loads(PLAN.read_text())
    assert optimize(rows)==plan['starts']
    check('180-step fit',[int(r['actual'] in picks(plan,i-len(rows))) for i,r in enumerate(rows)],rows,'fit180')
    bits=[]
    for n in range(243,len(rows),60):
        candidate={'starts':optimize(rows[:n]),'trained':n}
        bits.extend(int(r['actual'] in picks(candidate,i)) for i,r in enumerate(rows[n:n+60]))
    check('180-step walk-forward',bits,rows[243:],'forward180')

if __name__=='__main__':main()
