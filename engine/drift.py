"""Evaluate a direction-adjusted sector alongside the immutable motion lock."""
import csv
from calibrate import ORDER
from review_scores import records
from continuation import previous

def shifted(picks,offset):
    return [ORDER[(ORDER.index(p)+offset)%37] for p in picks]

def outcomes(folder):
    early={r['at']:r for r in records(folder/'early.csv')}
    rows=[]
    for r in records(folder/'scores.csv'):
        e=early.get(r['locked_s'])
        if not e or r['verdict'] not in ('miss','exact','sector') or not r['banner_s']:continue
        if r['sector']!=e['picks'] or r['result_source'] not in ('history','banner'):continue
        sign=1 if float(e['wheel_rpm'])>0 else -1
        picks=list(map(int,r['sector'].split()))
        actual=int(r['banner'])
        hits={k:int(actual in shifted(picks,sign*k)) for k in range(-3,4)}
        rows.append((float(r['locked_s']),float(r['banner_s']),hits))
    return sorted(rows)

def choose(history):
    recent=history[-36:]
    if len(recent)<18:return 0
    totals={k:sum(row[k] for row in recent) for k in range(-3,4)}
    best=max(totals,key=lambda k:(totals[k],-abs(k)))
    return best if totals[best]-totals[0]>=2 else 0

def evaluate(rows):
    history=[]
    baseline=adjusted=changes=count=0
    for at,end,hits in rows:
        known=[r for t,r in history if t<at]
        if len(known)>=18:
            offset=choose(known)
            baseline+=hits[0]
            adjusted+=hits[offset]
            changes+=int(offset!=0)
            count+=1
        history.append((end,hits))
    return dict(tested=count,original=baseline,adjusted=adjusted,changed=changes)

def record(session,data):
    at=data['at']
    since=getattr(session,'shift_start',0)
    rows=[row for row in outcomes(session.folder) if since<=row[0]<row[1]<at]
    older,offset=previous(session.folder)
    if older and not since:
        earlier=[(a-offset,b-offset,hits) for a,b,hits in outcomes(older) if b<offset]
        rows=earlier+rows
    k=choose([r[2] for r in rows])
    offset=k if data['wheel_rpm']>0 else -k
    picks=shifted(data['picks'],offset)
    row=dict(at=at,shift=getattr(session,'shift',0),used=min(36,len(rows)),
             original_centre=data['centre'],offset=offset,candidate=picks[(len(picks)-1)//2],
             sector=' '.join(map(str,picks)),**evaluate(rows))
    with (session.folder/'motion-comparison.csv').open('a',newline='') as out:
        w=csv.DictWriter(out,fieldnames=row)
        if not out.tell():w.writeheader()
        w.writerow(row)

if __name__=='__main__':
    from pathlib import Path
    import sys
    rows=outcomes(Path(sys.argv[1]))
    print(len(rows),evaluate(rows))
