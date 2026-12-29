"""Evaluate the frozen schedule and past-only adjustments, without writing live state."""
import sqlite3
from cycle60 import BASE,sector,STARTS
from streak_fit import ROOT,DEST,ORDER,fit,read,write

def metrics(bits):
    runs=''.join(map(str,bits)).split('1')
    return [len(bits),sum(bits),round(100*sum(bits)/len(bits),2),max(map(len,runs)),len(runs[-1]),sum(len(x)>=8 for x in runs)]

def main():
    db=sqlite3.connect((ROOT/'sessions'/'cycle60.sqlite3').as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    live=list(db.execute('select * from cycle where hit is not null order by n'))
    db.close()
    logs={}
    for i,r in enumerate(live):
        assert r['n']==i and r['step']==(BASE+i)%60+1
        assert sector(BASE+i)==list(map(int,r['picks'].split()))
        assert r['hit']==int(r['actual'] in sector(BASE+i))
        if r['session'] not in logs:
            logs[r['session']]={int(x['spin']):x for x in read(ROOT/'sessions'/r['session']/'scores.csv')}
        s=logs[r['session']][r['spin']]
        assert s['conflict']=='False' and int(s['banner'])==r['actual']
    print('logged',sum(map(len,logs.values())),'live',metrics([r['hit'] for r in live]))
    print([(r['step'],r['spin'],r['actual'],r['hit']) for r in live[-12:]])
    rows=[dict(round=int(r['round']),actual=int(r['actual'])) for r in read(DEST/'continuous-rounds.csv')]
    assert len(rows)==BASE
    rows.extend(dict(round=BASE+i+1,actual=r['actual']) for i,r in enumerate(live))
    # Each test block starts with a fit to the preceding prefix only.
    out=[]
    for j in range(BASE-600,len(rows),60):
        starts=fit(rows[:j],period=60,limit=3,continuous=True)
        if j==BASE:assert tuple(starts)==STARTS
        for i in range(j,min(j+60,len(rows))):
            # Attempt to correct a consistent angular bias over the previous 60.
            offsets=[(ORDER.index(rows[k]['actual'])-starts[k%60])%37 for k in range(i-60,i)]
            delta=max([0,-1,1,-2,2,-3,3],key=lambda d:sum((x-d)%37<12 for x in offsets))
            a=(ORDER.index(rows[i]['actual'])-starts[i%60])%37
            out.append(dict(round=i+1,trainedThrough=j,actual=rows[i]['actual'],original=int(a<12),
                            correction=delta,adjusted=int((a-delta)%37<12)))
    for label,group in [('previous',out[:600]),('live',out[600:]),('combined',out)]:
        for k in ['original','adjusted']:
            print(label,k,metrics([r[k] for r in group]))
    write(DEST/'cycle-forward-audit.csv',out)
    p=[1.]+[0.]*7
    for _ in live:p=[sum(p)*12/37]+[v*25/37 for v in p[:-1]]
    print('chance of 8+ misses anywhere',1-sum(p))

if __name__=='__main__':main()
