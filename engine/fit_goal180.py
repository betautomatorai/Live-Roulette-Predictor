"""Create a one-time 180-phase retrospective fit and freeze the forward trial."""
from datetime import datetime,timezone
import sqlite3
from goal180 import PLAN,SESSIONS,ORDER,picks,json
DB=SESSIONS/'cycle60.sqlite3'
from streak_fit import fit,read,write,DEST
from cycle_forward_audit import metrics
from cycle60 import BASE
from audit_fit180 import run

def optimize(rows):
    starts=fit(rows,continuous=True,period=180,limit=2,tries=100)
    # Improve adjacent misses while keeping every three-round window covered.
    actual=[ORDER.index(r['actual']) for r in rows]
    hits=[(x-starts[i%180])%37<12 for i,x in enumerate(actual)]
    for _ in range(6):
        changed=False
        for phase in range(min(len(rows),180)):
            indices=range(phase,len(rows),180)
            def cost(start):
                triples=pairs=misses=0
                for i in indices:
                    if (actual[i]-start)%37<12:continue
                    misses+=1
                    pairs+=sum(not hits[j] for j in (i-1,i+1) if 0<=j<len(hits))
                    for j in range(max(0,i-2),min(i+1,len(hits)-2)):
                        triples+=all(k==i or not hits[k] for k in range(j,j+3))
                return triples,pairs,misses,start!=starts[phase]
            best=min(range(37),key=cost)
            if best!=starts[phase]:
                changed=True
                starts[phase]=best
                for i in indices:hits[i]=(actual[i]-best)%37<12
        if not changed:break
    assert all(any(hits[j:j+3]) for j in range(len(hits)-2))
    return starts

def replay(rows,n,end):
    plan=dict(trained=n,offset=n-BASE,starts=optimize(rows[:n]))
    out=[]
    for j in range(n if end>n else 0,end):
        sector=picks(plan,j-n)
        r=rows[j]
        out.append(dict(round=j+1,trained=n,sector=' '.join(map(str,sector)),actual=r['actual'],hit=int(r['actual'] in sector),rawHit=int(int(r['raw']) in sector)))
    return plan,out

if __name__=='__main__':
    if PLAN.exists():raise SystemExit('Already frozen')
    run()
    rows=read(DEST/'fit180-retrospective.csv')
    for r in rows:r.update(round=int(r['round']),actual=int(r['actual']))
    plan,full=replay(rows,len(rows),len(rows))
    forward=[]
    for n in range(BASE-600,len(rows),60):
        forward.extend(replay(rows,n,min(n+60,len(rows)))[1])
    for name,data in [('fit',full),('forward',forward),('latest',forward[600:])]:
        print(name,metrics([r['hit'] for r in data]),'raw',metrics([r['rawHit'] for r in data]))
        write(DEST/('goal180-'+name+'.csv'),data)
    db=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)
    assert db.execute('select count(*) from cycle where hit is not null').fetchone()[0]==plan['offset']
    db.close()
    plan.update(session=rows[-1]['session'],spin=rows[-1]['spin'])
    plan['frozenUTC']=datetime.now(timezone.utc).isoformat()
    with PLAN.open('x') as f:json.dump(plan,f)
