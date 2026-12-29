"""Conditional circular errors relative to the signed ball/rotor projection at lock."""
import math
from statistics import median
from calibrate import ORDER

def offset(i):
    return (i+18)%37-18

def predict(rows,data,anchor,width):
    ball=float(data['current_rpm'])
    wheel=float(data['wheel_rpm'])
    first=float(data.get('first_rpm') or ball)
    view=data['kind'].lower().replace(' ','_')
    sign=1 if ball>0 else -1
    pool=[r for r in rows if r.get('ball') and r.get('wheel') and r['view']==view
          and r['ball']*ball>0 and r['wheel']*wheel>0][-60:]
    base=median(abs(r.get('first') or r['ball']) for r in pool) if len(pool)>=4 else None
    index=ORDER.index(data['centre'])
    anchor_i=ORDER.index(anchor)
    # Anchor with a broad prior while learning which phase errors repeat.
    mass=[6*math.exp(-.5*(offset(i-anchor_i)/4)**2) for i in range(37)]
    if base:
        spread=max(3,1.4826*median(abs(abs(r.get('first') or r['ball'])-base) for r in pool))
        reliability=min(1,max(.25,float(data.get("span",.3))/.3))
        for age,r in enumerate(reversed(pool)):
            launch=abs(r.get('first') or r['ball'])
            delta=reliability*(abs(first)-base)/spread
            prior_delta=(launch-base)/spread
            rel=sign*((ball-wheel)-(r['ball']-r['wheel']))
            distance=((delta-prior_delta)/1.25)**2+(rel/6)**2+((wheel-r['wheel'])/2)**2
            weight=math.exp(-.5*distance-age/35)
            target=index+offset(ORDER.index(r['actual'])-ORDER.index(r['Motion']))
            for i in range(37):
                mass[i]+=weight*math.exp(-.5*(offset(i-target)/2.8)**2)
    def value(i):
        return sum(mass[(i+k-(width-1)//2)%37] for k in range(width))
    centre=max(range(37),key=lambda i:(round(value(i),9),-abs(offset(i-anchor_i))))
    return dict(Speed=ORDER[centre],baseline=round(base,2) if base else None,
                samples=len(pool),ball=ball,rotor=wheel,relative=round(ball-wheel,2),anchor=anchor)

