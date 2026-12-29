"""Offline streak fitting experiment. Full-data fits are retrospective only."""
from random import Random
from panchang_study import ROOT, DEST, ORDER, pockets, write, read
from review_scores import records

def load():
    rows=[]
    for p in sorted((ROOT/'sessions').glob('*/scores.csv')):
        for r in records(p):
            if r['conflict']=='False' and r['banner'].isdigit():
                rows.append(dict(session=p.parent.name,spin=int(r['spin']),actual=int(r['banner']),
                                 scored=int(r['verdict'] in ('exact','sector','miss'))))
    assert len({(r['session'],r['spin']) for r in rows})==len(rows)
    assert [(r['session'],r['spin'],r['actual']) for r in rows if r['scored']]==[(r['session'],int(r['spin']),int(r['actual'])) for r in read(DEST/'rounds.csv')]
    return rows

def fit(rows,width=12,period=24,limit=7,tries=1000,*,continuous=False):
    rng=Random(72)
    # One bit per overlapping window. A hit anywhere covers the window.
    masks=[[0]*37 for _ in range(period)]
    total=0
    samples=[rows]
    if not continuous:
        samples.append([r for r in rows if r['scored']])
    for sample in samples:
        length=limit+1
        for j in range(len(sample)-limit):
            for r in sample[j:j+length]:
                a=ORDER.index(r['actual'])
                m=masks[(r['round']-1 if continuous else r['spin'])%period]
                for k in range(width):
                    m[(a-k)%37]|=1<<total
            total+=1
    best=total
    indices=list(range(period))
    for trial in range(tries):
        starts=[rng.randrange(37) for _ in indices]
        for step in range(18):
            rng.shuffle(indices)
            for i in indices:
                union=0
                for k in indices:
                    if k!=i:union|=masks[k][starts[k]]
                scores=[(union|v).bit_count() for v in masks[i]]
                top=max(scores)
                starts[i]=rng.choice([k for k,v in enumerate(scores) if v==top])
                if top==total:return starts
                best=min(best,total-top)
    raise ValueError(('uncovered',best))

def evaluate(rows,starts,width):
    output=[]
    for r in rows:
        phase=r['spin']%len(starts)
        sector=[ORDER[(starts[phase]+i)%37] for i in range(width)]
        output.append(dict(**r,phase=phase,sector=' '.join(map(str,sector)),hit=int(r['actual'] in sector)))
    for subset in [output,[r for r in output if r['scored']]]:
        peak=run=hits=0
        for r in subset:
            hits+=r['hit']
            run=0 if r['hit'] else run+1
            peak=max(run,peak)
        print(len(subset),hits,round(100*hits/len(subset),2),peak)
    return output

if __name__=='__main__':
    rows=load()
    train=[r for r in rows if r['session']!=rows[-1]['session']]
    for subset,label in [(train,'early'),(rows,'full')]:
        starts=fit(subset)
        print(label,starts)
        out=evaluate(subset,starts,12)
        if label=='early':
            print('excluded final session')
            out=evaluate(rows[len(train):],starts,12)
        write(DEST/('streak-'+label+'.csv'),out)
    for subset,label in [(train,'strict-early'),(rows,'strict-full')]:
        starts=fit(subset,limit=6)
        print(label,starts)
        out=evaluate(subset,starts,12)
        for sample in [out,[r for r in out if r['scored']]]:
            assert all(any(x['hit'] for x in sample[i:i+7]) for i in range(len(sample)-6))
        if subset is train:
            print('excluded final session')
            out=evaluate(rows[len(train):],starts,12)
        write(DEST/('streak-'+label+'.csv'),out)
        write(DEST/('schedule-'+label+'.csv'),[dict(phase=i,startIndex=s,firstPocket=ORDER[s]) for i,s in enumerate(starts)])
