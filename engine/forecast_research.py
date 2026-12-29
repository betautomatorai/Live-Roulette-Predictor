"""Read-only historical trials. All inputs must have been available at the estimated cutoff."""
import math, csv, sys
from pathlib import Path
from blend_trial import blend_index as blend
from calibrate import ORDER
from review_scores import records
from astra_trial import picks

def delta(a,b):
    return (b-a+18)%37-18


def vector(indices,default):
    x=sum(math.cos(i*math.tau/37) for i in indices)
    y=sum(math.sin(i*math.tau/37) for i in indices)
    return round(math.atan2(y,x)*37/math.tau)%37 if math.hypot(x,y)>.5 else default

def inputs(folder):
    locks={r['at']:r for r in records(folder/'astra-locks.csv') if r['state']=='locked'}
    scores={r['spin']:r for r in records(folder/'scores.csv')}
    timing={r['seconds']:r for r in records(folder/'early-timing.csv')}
    early=records(folder/'early.csv')
    prior={r['at']:r for r in records(folder/'prior.csv')}
    for r in records(folder/'astra-comparison.csv'):
        lock=locks[r['lock']]
        a=float(r['lock'])
        cut=a+int(lock['timer'])-2
        if int(r['width'])!=12 or a+float(lock['elapsed'])>=cut:continue
        s=scores[r['spin']]
        if s['conflict']!='False' or not s['banner_s'] or float(s['banner_s'])<=cut:continue
        assert s['banner']==r['actual']
        p=prior[r['lock']]
        assert p['centre']==r['math'] and lock['centre']==r['astra']
        # Locate by timestamp only, without using the eventual winning spin's camera or verdict.
        e=next((x for x in early if a<=float(x['at'])<cut),None)
        tick=timing.get(e['at'],{}).get('countdown') if e else None
        if not tick or int(tick)<3:e=None
        if e:cut=min(cut,float(e['at'])+int(tick)-2)
        if a+float(lock['elapsed'])>=cut:e=None
        yield r,p,e,float(s['banner_s'])

def models(r,p,e,past):
    a,b=[ORDER.index(int(r[k])) for k in ('astra','math')]
    mid=blend(a,b)
    base=dict(astra=a,math=b,midpoint=mid,astra_weighted=blend(a,b,.33),
              math_weighted=blend(a,b,.67),previous=ORDER.index(int(p['previous'])))
    for name in ['motion_first','three_way','nearest_pair','median','consensus','clean_motion','braking',
                 'slower_decay','faster_decay','rpm_neighbors']:
        base[name]=mid
    if e:
        m=ORDER.index(int(e['centre']))
        ball=float(e['current_rpm'])
        wheel=float(e['wheel_rpm'])
        clean=float(e['span'])>=.16 and float(e['zero_age_s'])<=.45 and 9<=abs(wheel)<=22 and abs(ball)<95
        base['motion_first']=m
        base['three_way']=vector([a,b,m],mid)
        x,y=min([(a,b),(a,m),(b,m)],key=lambda v:abs(delta(*v)))
        base['nearest_pair']=blend(x,y)
        base['median']=min([a,b,m],key=lambda i:sum(abs(delta(i,j)) for j in [a,b,m]))
        base['consensus']=mid if abs(delta(a,b))<=6 else m
        base['clean_motion']=m if clean else mid
        t=float(e['remaining_s'])
        # Approximate a change of flight time relative to the logged constant-drag projection.
        for key,k in [('slower_decay',.055),('faster_decay',.068)]:
            t2=max(.45,math.log(abs(ball)/24.5)/k)
            correction=(ball*((1-math.exp(-k*t2))/k-(1-math.exp(-.0615*t))/.0615)-wheel*(t2-t))/60
            base[key]=round(m+37*correction)%37
        base['braking']=round(m+math.copysign(.06,wheel)*t*t*37/120)%37
        neighbors=[]
        for old,actual,old_e in past:
            if not old_e or e['kind']!=old_e['kind']:continue
            d=abs(abs(float(old_e['current_rpm']))-abs(ball))/5+abs(abs(float(old_e['wheel_rpm']))-abs(wheel))/2
            sign=1 if float(old_e['wheel_rpm'])*wheel>0 else -1
            neighbors.append((d,sign*delta(old['motion_first'],actual)))
        if len(neighbors)>=8:
            nearest=sorted(neighbors)[:10]
            base['rpm_neighbors']=max(range(37),key=lambda i:sum(math.exp(-.5*(delta(i,m+off)/4)**2)/(1+d) for d,off in nearest))
    for length in [12,36]:
        names=['astra','math','midpoint','motion_first']
        weights=[1+sum(actual in [(old[name]+k)%37 for k in range(-5,7)] for old,actual,_ in past[-length:]) for name in names]
        base['vote'+str(length)]=max(range(37),key=lambda i:sum(w*math.exp(-.5*(delta(i,base[name])/4)**2) for name,w in zip(names,weights)))
    return base

def replay(folder):
    out=[]
    history=[]
    for r,p,e,end in inputs(folder):
        past=[h for at,h in history if at<float(r['lock'])]
        predicted=models(r,p,e,past)
        actual=int(r['actual'])
        row=dict(spin=r['spin'],at=r['lock'],motion=e['kind'] if e else '',actual=actual)
        for key,i in predicted.items():
            row[key]=ORDER[i]
            row[key+'_hit']=int(actual in picks(ORDER[i],12))
        for k in ['astra','math']:assert row[k+'_hit']==int(r[k+'_result']!='miss')
        out.append(row)
        history.append((end,(predicted,ORDER.index(actual),e)))
    return out

def run(folder):
    rows=replay(folder)
    if not rows:return
    target=Path('analysis')/folder.name
    target.mkdir(exist_ok=True,parents=True)
    with (target/'forecast-replay.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    print('rows, motion available, last spin:',len(rows),sum(bool(r['motion']) for r in rows),rows[-1]['spin'])
    print('model | first 68 | later | total | exact')
    for name in rows[0]:
        if name+'_hit' not in rows[0]:continue
        hits=[r[name+'_hit'] for r in rows]
        print(name,sum(hits[:68]),sum(hits[68:]),sum(hits),sum(r[name]==r['actual'] for r in rows))

if __name__=='__main__':run(Path(sys.argv[1]))
