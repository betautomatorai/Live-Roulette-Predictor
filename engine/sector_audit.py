"""Audit historical selections and a fixed prior-only rule against the fitted replay."""
from collections import deque
from panchang_study import DEST, ROOT, ORDER, read, write
from review_scores import records


def run():
    schedule=read(DEST/'continuous-schedule.csv')
    logs={(p.parent.name,r['spin']):r for p in (ROOT/'sessions').glob('*/scores.csv') for r in records(p)}
    ring=list(ORDER)*2
    sectors=[ring[i:i+12] for i in range(37)]
    past=deque(maxlen=37)
    runs={k:0 for k in ('five','fitted','priorOnly','logged')}
    out=[]
    for i,r in enumerate(read(DEST/'continuous-rounds.csv')):
        log=logs[r['session'],r['spin']]
        five=sectors[(19,8,23,32,27)[i%5]]
        fitted=list(map(int,schedule[i%len(schedule)]['sector'].split()))
        assert fitted in sectors
        # Fixed trailing window, ties resolved by earliest start in wheel order.
        prior=max(sectors,key=lambda s:sum(y in s for y in past))
        logged=list(map(int,log['sector'].split()))
        if logged:
            assert len(logged)==12 and float(log['locked_s'])<float(log['banner_s'])
        q=dict(round=i+1,session=r['session'],spin=r['spin'],resultTime=r['timeIST'])
        assert log['banner']==r['actual']
        actual=int(log['banner'])
        for name,s in zip(runs,[five,fitted,prior,logged]):
            q[name+'Sector']=' '.join(map(str,s))
            if s:
                runs[name]=0 if actual in s else runs[name]+1
            q[name+'Hit']=int(actual in s) if s else ''
            q[name+'Run']=runs[name]
        q.update(actual=actual,raw=r['raw'])
        out.append(q)
        past.append(actual)
    write(DEST/'sector-audit.csv',out)
    for name in runs:
        calls=[r for r in out if r[name+'Sector']]
        hits=sum(r[name+'Hit'] for r in calls)
        peak=max(r[name+'Run'] for r in calls)
        print(name,len(calls),hits,round(hits*100/len(calls),2),peak,sum(r[name+'Run']==8 for r in calls))
        print([r['round'] for r in calls if r[name+'Run']==peak][:4])

if __name__=='__main__':
    run()

