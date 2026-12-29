"""Frozen before live evaluation. Never refit during capture."""
import json
import csv
from pathlib import Path
from calibrate import ORDER

ROOT=Path(__import__('os').environ.get('WHEELLAB_DATA',Path(__file__).resolve().parent))
PLAN=Path(__file__).with_name('goal180.json')
SESSIONS=ROOT/'sessions'

def picks(plan,i):
    start=plan['starts'][(plan['trained']+i)%180]
    return [int(ORDER[(start+j)%37]) for j in range(12)]

def evaluate(plan,rows):
    hits=run=peak=breaches=0
    last=''
    for i,(n,actual) in enumerate(rows):
        if n!=plan['offset']+i or actual not in ORDER:
            raise ValueError('Inconsistent outcome sequence')
        hit=actual in picks(plan,i)
        run=0 if hit else run+1
        peak=max(run,peak)
        breaches+=run==3
        hits+=hit
        last=('Hit ' if hit else 'Miss ')+str(actual)
    return dict(total=len(rows),hits=hits,run=run,peak=peak,breaches=breaches,last=last,
                trained=plan['trained'],step=(plan['trained']+len(rows))%180+1,
                picks=picks(plan,len(rows)))

def state():
    plan=json.loads(PLAN.read_text())
    outcomes=[]
    log=[]
    seen=set()
    skipped=0
    for path in sorted(SESSIONS.glob('*/scores.csv')):
        session=path.parent.name
        if session<plan['session']:continue
        with path.open(newline='') as f:
            for r in csv.DictReader(f):
                key=(session,int(r['spin']))
                if key<=(plan['session'],plan['spin']) or key in seen:continue
                if r.get('conflict')!='False' or not (r.get('banner') or '').isdigit():
                    skipped+=1
                    continue
                seen.add(key)
                i=len(outcomes)
                sector=picks(plan,i)
                actual=int(r['banner'])
                outcomes.append((plan['offset']+i,actual))
                log.append([session,key[1],(plan['trained']+i)%180+1,' '.join(map(str,sector)),actual,int(actual in sector)])
    result=evaluate(plan,outcomes)
    if log:
        session,spin,step,sector,actual,hit=log[-1]
        result['result']=dict(session=session,spin=spin,step=step,picks=list(map(int,sector.split())),actual=actual,hit=hit)
    result['skipped']=skipped
    dest=SESSIONS/'goal180-live.csv'
    tmp=dest.with_suffix('.tmp')
    with tmp.open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['session','spin','step','sector','actual','hit'])
        w.writerows(log)
    tmp.replace(dest)
    return result
