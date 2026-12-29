"""Angled view. Normalize the rear rim to 340 px, with the hub masked."""
from collections import deque
import importlib.util,sys
from statistics import median
from pathlib import Path
def local_module(name):
    spec=importlib.util.spec_from_file_location('wheellab_'+name,Path(__file__).with_name(name+'.py'))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
rear=local_module('rear')
Arc,search=rear.Arc,rear.search
publish=local_module('early').publish
import cv2
import numpy as np

X=np.arange(340)-170
EDGE=46*(1-np.sqrt(np.maximum(0,1-(X/170)**2)))
Y=np.arange(-16,66)[:,None]
T=np.where(Y<EDGE,1.,-1.).astype('f')
T[(abs(X)<21)|(Y>EDGE+35)]=0
T[(Y<EDGE-9)|(Y>EDGE+9)]=0
ANGLE=np.linspace(-1.08,1.08,360)
AX=(170+116*np.sin(ANGLE)).astype('f')
AY=(52+40*(1-np.cos(ANGLE))).astype('f')
PHASE=np.exp(18.5j*ANGLE)
ARC=58-41*np.sqrt(np.maximum(0,1-(X/166)**2))
MASK=(abs(np.arange(56)[:,None]-ARC)<7)&(abs(X)>28)&(abs(X)<165)

def find(frame,stretch=1):
    h,w=frame.shape[:2]
    scale=min(1,500/w)
    small=cv2.resize(frame[:,:,1],None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    norm=np.clip((small.astype('f')-88)/70,-1,1)
    best=.092
    box=None
    for width in np.geomspace(57,min(500,small.shape[1]),24):
        temp=cv2.resize(T,(int(width),round(width*82*stretch/340)),interpolation=cv2.INTER_AREA)
        if temp.shape[0]>small.shape[0]:continue
        _,score,_,(x,y)=cv2.minMaxLoc(cv2.matchTemplate(norm,temp,cv2.TM_CCORR))
        score/=temp.size
        if score>best:
            best=score
            box=(x/scale,(y+temp.shape[0]*16/82)/scale,temp.shape[1]/scale)
    if box:
        # Center the thin red strip independently of the outer rim fit.
        x,y,w=box
        scale=w/340
        xx=np.broadcast_to(AX,(25,len(AX))).copy()
        yy=AY[None,:]+np.arange(-12,13,dtype='f')[:,None]
        best=0
        result=None
        for factor in (.97,1.,1.035,1.09,1.14):
            k=scale*factor
            left=x+w/2-170*k
            strip=cv2.remap(frame,left+k*xx,y+k*stretch*yy,1)
            b,g,r=cv2.split(strip.astype('f'))
            sig=np.maximum(r-1.7*g-10,0)
            sig[:,abs(ANGLE)<.21]=0
            strength=np.abs(cv2.blur(sig,(1,7))@PHASE)
            j=int(strength.argmax())
            score=strength[j]/(1+abs(factor-1)*2+abs(j-12)*.015)
            if score>best:
                best=score
                result=left,y+(j-12)*k*stretch,340*k
        if best>1700:return result


class Side:
    def __init__(self):
        self.box=None
        self.retry=-1
        self.stretch=1.
        self.search=0
        self.learned=[]
        self.scouts=[]
        self.arc_fit=None
        self.arc_misses=0
        self.reset()
    def reset(self):
        self.arc=None
        self.zero=self.green=None
        self.turns=[]
        self.fired=False
        self.bg=None
        self.rot=deque()
        self.group=[]
        self.cross=None
        self.rpm=None
        self.wheel=None
        self.passes=deque(maxlen=24)
        self.last=-10
        self.start=None
    def update(self,f,t):
        session=getattr(getattr(sys.modules.get('__main__'),'source',None),'session',None)
        timer=getattr(session,'timer',None)
        # Warm up the stationary spot detector before the first possible launch.
        # During warm-up inspect rim pixels only. No motion estimates or locks.
        if timer and 0<=t-timer[0]<1.1 and 1<=timer[1]<=16:
            h,w=f.shape[:2]
            if not self.scouts:
                self.scouts=[Arc((w*.5,h*y,w*r,k)) for y,r,k in
                    [(.3185,.134,.38),(.3185,.134,.29),(.3185,.128,.36),(.395,.066,.21)]]
            for arc in self.scouts:
                if timer[1]>10:
                    arc.watch.observe(cv2.remap(f,arc.bx,arc.by,None,1).astype('f'),t)
                    continue
                arc.probe=True
                arc.dead=False
                arc.start=t
                arc.last=t
                if arc.last_speed and t-arc.last_speed>1:arc.last_speed=None
                arc.update(f,t)
            # Multiple nearby fits can see different reflections. Prefer consensus.
            candidates=[a for a in self.scouts if a.wheel and a.last_speed and t-a.last_speed<.4 and a.votes>=3]
            if candidates and timer[1]<=10:
                mid=median(a.wheel for a in candidates)
                good=[a for a in candidates if abs(a.wheel-mid)<2.4]
                for arc in sorted(good,key=lambda a:abs(a.wheel-mid)):
                    if not arc.zero:continue
                    publish(arc,t)
                    if arc.fired:break
        else:self.scouts=[]
        if self.box is None:
            if t<self.retry:return
            self.retry=t+.23
            # Try one new curvature per probe to limit latency during camera cuts.
            options=[1.,.8,1.25,.65,1.55,1.9]
            if self.learned:options.insert(0,self.learned[-1])
            self.stretch=options[self.search%len(options)]
            self.search+=1
            self.box=find(f,self.stretch)
            if not self.box:
                fit=self.arc_fit if self.arc_fit and self.arc_misses<1 else search(f,[0,0,-.08,0,.08,0,-.16,0,.16][(self.search-1)%9])
                if fit is None:return
                self.arc=Arc(fit)
                self.box=fit[:3]
                self.stretch=fit[3]
        if self.arc is not None:
            result=self.arc.update(f,t)
            if self.arc.dead:
                self.arc_misses+=1
                self.box=None
                self.reset()
                return
            if result:
                self.arc_fit=self.arc.fit
                self.arc_misses=0
                if result[2]:self.passes.append(result[2])
                publish(self.arc,t)
            return result
        x,y,w=self.box
        s=w/340
        roi=cv2.warpAffine(f,np.float32([[s,0,x],[0,s*self.stretch,y-16*s*self.stretch]]),(340,108),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
        score=np.mean(T*np.clip((roi[:82,:,1].astype('f')-88)/70,-1,1))
        if score<.052:
            self.box=None
            self.retry=t
            self.reset()
            return
        if self.start is None:self.start=t
        # Alternating red sectors provide relative rotor speed even when zero is occluded.
        strip=cv2.remap(roi,AX[None,:]+np.zeros((7,1),'f'),AY[None,:]+np.arange(13,20,dtype='f')[:,None],1)
        b,g,r=cv2.split(strip.astype('f'))
        sig=np.maximum(r-1.7*g-10,0).mean(0)
        sig[abs(ANGLE)<.21]=0
        v=sig@PHASE
        if abs(v)>1900:
            p=np.angle(v)/(2*np.pi)
            if self.rot and t-self.rot[-1][0]>.105:self.rot.clear()
            if self.rot:p=self.rot[-1][1]+(p-self.rot[-1][1]+.5)%1-.5
            self.rot.append((t,p))
            while t-self.rot[0][0]>.86:self.rot.popleft()
            if t-self.rot[0][0]>.38:
                a,u=np.array(self.rot).T
                m,c=np.polyfit(a,u,1)
                if np.std(u-m*a-c)<.13 and 5<abs(m*60/18.5)<25:
                    self.wheel=round(float(m*60/18.5),2)
                    self.last=t
        if t-self.last>.35:self.wheel=None
        green=np.maximum(g-np.maximum(r,b)-12,0).mean(0)
        green[abs(ANGLE)<.21]=0
        if green.max()>13 and 5<=np.count_nonzero(green>8)<=40:
            z=float((green@ANGLE)/green.sum()/(2*np.pi))
            if self.green and self.wheel:
                dt=t-self.green[0]
                if 0<dt<.17 and abs(z-self.green[1]-self.wheel*dt/60)<.012:
                    self.zero=(t,z)
            self.green=t,z
        track=roi[16:72].astype('f')
        if self.bg is None:self.bg=track.copy()
        diff=cv2.blur((track-self.bg).min(2),(8,4))
        cv2.accumulateWeighted(track,self.bg,.04)
        diff[~MASK]=0
        j,i=np.unravel_index(diff.argmax(),diff.shape)
        event=None
        if diff[j,i]>16 and i<142:
            if self.group and t-self.group[-1][0]>.18:self.group=[]
            if not self.group or abs(i-self.group[-1][1])>4:self.group.append((t,int(i)))
            if len(self.group)>=2:
                t0,x0=self.group[-2]
                if (x0-75)*(i-75)<=0 and i!=x0 and t-t0<.115:
                    direction=1 if i>x0 else -1
                    when=t0+(t-t0)*(75-x0)/(i-x0)
                    if self.cross is None or when-self.cross[0]>.4:
                        self.rpm=None
                        if (self.cross and self.cross[1]==direction and .43<when-self.cross[0]<1.4
                            and (not self.passes or .66<abs(60/((when-self.cross[0])*self.passes[-1][2]))<1.3)):
                            self.rpm=round(float(direction*60/(when-self.cross[0])),2)
                            event=(round(float(self.cross[0]),4),round(float(when),4),self.rpm,self.wheel)
                            self.passes.append(event)
                        self.cross=when,direction
        if self.cross and t-self.cross[0]>1.5:self.rpm=None
        if event or self.wheel is not None:
            self.learned=[self.stretch]
            self.search=0
        if event:
            if self.turns and self.turns[-1][1]!=event[0]:self.turns=[]
            self.turns.append(event)
        publish(self,t)
        return self.rpm,self.wheel,event
