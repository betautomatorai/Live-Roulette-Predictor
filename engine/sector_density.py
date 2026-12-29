"""Estimate a contiguous sector before the outcome. Inputs are already-locked centres."""
import csv, math
from pathlib import Path
from calibrate import ORDER
from paired_result import records

def gap(i,j):
    return (i-j+18)%37-18

def sector(i,width):
    return [ORDER[(i+k-(width-1)//2)%37] for k in range(width)]

def kernel(sigma):
    weights=[math.exp(-.5*(gap(i,0)/sigma)**2) for i in range(37)]
    return [v/sum(weights) for v in weights]

PRIOR=kernel(5)
SMOOTH=kernel(2.4)

def individual(weights,width):
    return [ORDER[i] for i in sorted(range(37),key=lambda i:-weights[i])[:width]]

def bounded(anchor,target):
    i=ORDER.index(anchor)
    step=gap(ORDER.index(target),i)
    return ORDER[(i+max(-2,min(2,step)))%37]

def context(p,astra):
    return (ORDER.index(int(p['centre'])),ORDER.index(int(astra)),
            float(p['rpm']),float(p['end_angle'])/360)

def predict(now,history,width):
    if not 5<=width<=18:raise ValueError('Invalid sector width')
    math_i,astra_i,rpm,angle=now
    # Shrink error distributions towards the initial forecasts, especially for sparse conditions.
    density=[6*(PRIOR[i-math_i]+PRIOR[i-astra_i])+6/37 for i in range(37)]
    for (m,a,v,phi),actual in history[-100:]:
        distance=abs(abs(v)-abs(rpm))/3+abs((phi-angle+.5)%1-.5)*2
        weight=(.25+.75*math.exp(-distance))*(1 if v*rpm>0 else .55)
        sign=1 if v*rpm>0 else -1
        for guess,old in ((math_i,m),(astra_i,a)):
            centre=(guess+sign*gap(actual,old))%37
            for i in range(37):density[i]+=weight*SMOOTH[i-centre]
    total=sum(density)
    probs=[v/total for v in density]
    mass=[sum(probs[(i+k-(width-1)//2)%37] for k in range(width)) for i in range(37)]
    best=max(range(37),key=lambda i:(round(mass[i],12),-abs(gap(i,math_i))))
    return ORDER[best],sector(best,width),probs

def observations(folder):
    prior={p['at']:p for p in records(folder/'prior.csv')}
    scores={s['spin']:s for s in records(folder/'scores.csv')}
    for pair in sorted(records(folder/'astra-comparison.csv'),key=lambda r:float(r['lock'])):
        p=prior[pair['lock']]
        s=scores[pair['spin']]
        if s['conflict']!='False' or s['banner']!=pair['actual'] or not s['banner_s']:continue
        if p['centre']!=pair['math'] or float(pair['lock'])+float(pair['seconds'])>=float(s['banner_s']):continue
        yield (float(p['at']),float(s['banner_s']),context(p,pair['astra']),
               int(pair['actual']),int(pair['width']),pair['spin'])

def eligible(rows,since,at,width):
    return [(ctx,ORDER.index(actual)) for t,end,ctx,actual,w,_ in rows
            if since<=t<end<at and width==w]

def lock(session,info):
    p=session.prior
    since=getattr(session,'shift_start',0)
    if info['at']<since or p['at']!=info['at'] or info['state']!='locked':return
    if p.get('shift',0)!=getattr(session,'shift',0) or 'rpm' not in p:return
    width=info['width']
    history=eligible(observations(session.folder),since,info['at'],width)
    centre,picks,probs=predict(context(p,info['centre']),history,width)
    raw=centre
    centre=bounded(int(p['centre']),raw)
    picks=sector(ORDER.index(centre),width)
    single=individual(probs,width)
    row=dict(at=info['at'],width=width,centre=centre,raw=raw,individual=' '.join(map(str,single)),picks=' '.join(map(str,picks)),
             training=min(100,len(history)),shift=since,
             weights=' '.join(f'{v:.7f}' for v in probs))
    with (session.folder/'density-locks.csv').open('a',newline='') as f:
        out=csv.DictWriter(f,fieldnames=row)
        if not f.tell():out.writeheader()
        out.writerow(row)
    return dict(centre=centre,picks=picks,training=row['training'],weights=probs,individual=single)

def replay(folder):
    outcomes=[]
    past=[]
    for t,end,ctx,actual,width,spin in observations(folder):
        history=eligible(past,0,t,width)
        centre,picks,probs=predict(ctx,history,width)
        row=dict(spin=spin,at=t,width=width,training=min(100,len(history)),actual=actual)
        limited=bounded(ORDER[ctx[0]],centre)
        for key,c in [('math',ORDER[ctx[0]]),('astra',ORDER[ctx[1]]),('density',centre),('limited',limited)]:
            row[key]=c
            row[key+'_hit']=int(actual in sector(ORDER.index(c),width))
        row['density_picks']=' '.join(map(str,picks))
        row['limited_picks']=' '.join(map(str,sector(ORDER.index(limited),width)))
        single=individual(probs,width)
        row['individual']=single[0]
        row['individual_picks']=' '.join(map(str,single))
        row['individual_hit']=int(actual in single)
        outcomes.append(row)
        past.append((t,end,ctx,actual,width,spin))
    return outcomes

def summarize(rows,key):
    hits=run=peak=exact=failed=0
    for r in rows:
        hits+=r[key+'_hit']
        exact+=r[key]==r['actual']
        run=0 if r[key+'_hit'] else run+1
        peak=max(run,peak)
        failed+=int(run>=7)
    return dict(model=key,rounds=len(rows),hits=hits,exact=exact,peak=peak,failed=failed,windows=max(0,len(rows)-6))

if __name__=='__main__':
    import sys
    for arg in sys.argv[1:]:
        folder=Path(arg)
        rows=replay(folder)
        print(folder.name)
        for key in ('math','astra','density','limited','individual'):
            print(summarize(rows,key),summarize(rows[2*len(rows)//3:],key))
        if rows:
            path=Path('analysis')/folder.name
            path.mkdir(parents=True,exist_ok=True)
            with (path/'density-replay.csv').open('w',newline='') as f:
                out=csv.DictWriter(f,fieldnames=rows[0])
                out.writeheader()
                out.writerows(rows)
