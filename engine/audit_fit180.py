"""Offline audit only. No trial refit may overwrite the original live picks."""
import sqlite3
from cycle60 import BASE,sector
from cycle_forward_audit import metrics
from streak_fit import fit, ROOT, DEST, ORDER, read, write
from review_scores import records

def run():
    history=read(DEST/'continuous-rounds.csv')
    assert len(history)==BASE
    with sqlite3.connect((ROOT/'sessions'/'cycle60.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        live=list(db.execute('select * from cycle where hit is not null order by n'))
    rows=[dict(round=i+1,session=r['session'],spin=int(r['spin']),actual=int(r['actual']),raw=int(r['raw'])) for i,r in enumerate(history)]
    for i,r in enumerate(live):
        assert r['n']==i and sector(BASE+i)==list(map(int,r['picks'].split()))
        assert r['hit']==int(r['actual'] in sector(BASE+i))
        rows.append(dict(round=BASE+i+1,session=r['session'],spin=r['spin'],actual=r['actual'],raw=r['actual']))
    logs={}
    for r in rows:
        session=r['session']
        if session not in logs:
            logs[session]={int(x['spin']):x for x in records(ROOT/'sessions'/session/'scores.csv')}
        s=logs[session][r['spin']]
        assert s['conflict']=='False' and int(s['banner'])==r['actual']
    assert len(set((r['session'],r['spin']) for r in rows))==len(rows)
    print('latest',len(rows),rows[-1],'live',metrics([r['hit'] for r in live]))
    def test(prefix,sample):
        starts=fit(rows[:prefix],period=180,limit=2,continuous=True,tries=80)
        out=[]
        for r in sample:
            j=r['round']-1
            picks=[ORDER[(starts[j%180]+k)%37] for k in range(12)]
            assert len(set(picks))==12
            out.append(dict(**r,trainedThrough=prefix,step=j%180+1,sector=' '.join(map(str,picks)),hit=int(r['actual'] in picks),rawHit=int(r['raw'] in picks)))
        return out
    def report(name,out):
        print(name,metrics([r['hit'] for r in out]))
        write(DEST/(name+'.csv'),out)
    fitted=test(len(rows),rows)
    assert all(any(str(x['actual']) in x['sector'].split() for x in fitted[i:i+3]) for i in range(len(rows)-2))
    report('fit180-retrospective',fitted)
    print('raw',metrics([r['rawHit'] for r in fitted]))
    later=test(BASE,rows[BASE:])
    report('fit180-live-replay',later)
    forward=[]
    for n in range(BASE-600,BASE,60):
        forward.extend(test(n,rows[n:n+60]))
    report('fit180-forward',forward)
    print('last 17 results',[(r['spin'],r['actual'],r['hit']) for r in live[-17:]])
if __name__=='__main__':run()
