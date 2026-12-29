"""Detect possible stationary-to-moving transitions in the normalized rear rim."""
from collections import deque
import math
import cv2
import numpy as np
from calibrate import ORDER

def turn(x):
    return math.asin((x-183.5)/139/1.47)/(2*math.pi)

class Watch:
    def __init__(self):
        self.frames=deque(maxlen=36)

    def observe(self,track,t):
        if self.frames and t-self.frames[-1][0]>.14:self.frames.clear()
        white=cv2.min(cv2.min(track[:,:,0],track[:,:,1]),track[:,:,2])
        mask=((white>133)&(white-cv2.blur(white,(27,19))>26)).astype('uint8')
        _,_,stats,points=cv2.connectedComponentsWithStats(mask)
        spots=[]
        for (_,_,w,h,size),(x,y) in zip(stats[1:],points[1:]):
            if 6<=size<=215 and 2<=w<=19 and 2<=h<=20 and 2<y<47 and 4<x<363:
                spots.append((turn(x),float(y)))
        self.frames.append((t,spots[:24]))

    def locate(self,trace,short):
        end,rpm,_,span=short
        start,phi,band=next(q for q in trace if q[0]>=end-span-1e-6)
        result=dict(seen=round(start,5),angle=round(phi*360,2),hold=None,dwell=None,left=None)
        before=[f for f in self.frames if 0<start-f[0]<=.72]
        result.update(preFrames=len(before),preSpots=sum(bool(q) for _,q in before),
                      preSpan=round(before[-1][0]-before[0][0],3) if before else 0)
        if not before or start-before[-1][0]>.1:return result
        matches=[]
        for when,spots in reversed(before):
            if start-when>.17:break
            for a,y in spots:
                dt=(phi-a)*60/rpm
                if not .012<dt<.145 or abs(y-band)>8 or abs(start-dt-when)>.08:continue
                def near(points):
                    return any(abs(b-a)<.005 and abs(k-y)<5 for b,k in points)
                if any(near(points) for stamp,points in self.frames if stamp>=start):continue
                times=[]
                for stamp,points in reversed(before):
                    if stamp>when:continue
                    if not near(points):break
                    times.append(stamp)
                if len(times)>=4 and times[0]-times[-1]>=.15:
                    matches.append((a,times[0]-times[-1],start-dt))
        if matches and np.ptp([m[0] for m in matches])<.009:
            a,dwell,left=max(matches,key=lambda m:m[1])
            result.update(hold=round(float(a*360),2),dwell=round(dwell,3),left=round(float(left),5))
        return result

MODELS=('Motion','Math','Astra','Blend','Limited','Speed','Adaptive','Calibrated','individual')

def shift(pick,step):
    if isinstance(pick,list):return [shift(x,step) for x in pick]
    return ORDER[(ORDER.index(pick)+step)%37]

def adjust(data,zero,velocity,drag,brake,picks):
    start=data.get('_start')
    if not start:return
    held=start['hold'] is not None
    at=data['at']
    dt=at-start['left' if held else 'seen']
    elapsed=dt
    if 'crossing' in start:
        elapsed=at-start['crossing']
        if not .42<start['crossing']-start['seen']<1.71:return
    if not -.001<=elapsed<=.65:return
    ball,rotor=velocity['ball'],velocity['rotor']
    a=start['hold' if held else 'angle']/360
    k=drag or .0615
    remaining=max(.45,math.log(abs(ball)/24.5)/k)
    # Integrate signed speed back to first sighting and forward to expected rim exit.
    travel=ball*(math.exp(k*elapsed)-math.exp(-k*remaining))/(60*k)
    z=zero+rotor*(data['zero_age_s']-dt)/60
    phase=z+rotor*(remaining+dt)/60+math.copysign(1,rotor)*(brake or 0)*remaining**2/120
    projection=round(37*(a+travel-phase))%37
    # Limit the effect of uncertain timing and stale zero alignment.
    weight=(.6 if held else .35)/(1+data['zero_age_s'])
    def correction(p):
        # Compare each model with the independent start-based estimate. Retain the
        # order and spacing of individual picks by moving the list as one unit.
        main=p[0] if isinstance(p,list) else p
        delta=(projection-ORDER.index(main)+18)%37-18
        if abs(delta)==18:return 0
        return max(-2,min(2,round(weight*delta)))
    return dict(**start,phase=round(((a-z)%1)*360,2),zeroAge=data['zero_age_s'],
                rpm=ball,rotor=rotor,relative=velocity['relative'],projected=ORDER[projection],
                step=correction(data['centre']),version=2,base=picks,adjusted={key:shift(p,correction(p)) for key,p in picks.items()})

