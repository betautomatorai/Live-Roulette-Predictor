"""Learn an exposed rear arc from periodic pocket colour and moving highlights."""
from collections import deque
import cv2
import math
from engine_reload import load
Watch=load("launch").Watch
import numpy as np

A=np.linspace(-1.04,1.04,170,dtype='f')
S=np.sin(A)
D=1-np.cos(A)
W=np.exp(18.5j*A).astype('complex64')
W[abs(A)<.21]=0
def signal(f):
    b,g,r=cv2.split(f.astype('f'))
    return np.maximum(r-1.35*g-10,0)

def search(f,offset):
    h,w=f.shape[:2]
    k=min(1,680/w)
    small=cv2.resize(f,None,fx=k,fy=k,interpolation=cv2.INTER_AREA)
    h,w=small.shape[:2]
    y0=int(.18*h)
    red=signal(small[y0:int((.51 if not offset else .60)*h)])
    if red.size==0:return
    best=8.
    fit=None
    y=np.arange(0,len(red),2,dtype='f')[:,None]
    x=w*(.5+offset)
    for radius in np.geomspace(.041,.215,22)*w:
        radius=float(radius)
        xx=np.broadcast_to(x+radius*S,(len(y),len(A))).copy()
        for aspect in (.14,.24,.38,.55):
            strip=cv2.remap(red,xx,y+radius*aspect*D,None,1)
            v=cv2.blur(strip,(1,3))*W
            left=v[:,:85].sum(1)/66
            right=v[:,85:].sum(1)/66
            power=abs(left+right)-.65*abs(left-right)
            j=int(power.argmax())
            if power[j]>best and min(abs(left[j]),abs(right[j]))>5:
                best=power[j]
                fit=(x/k,(y0+2*j)/k,radius/k,aspect)
    import sys,csv
    session=getattr(getattr(sys.modules.get('__main__'),'source',None),'session',None)
    if session and not offset:
        with (session.folder/'arc-fit.csv').open('a',newline='') as out:
            csv.writer(out).writerow([round(session.latest[1],2) if session.latest else 0,round(float(best),2),*[round(v,2) for v in fit or ()]])
    return fit

def trace_speed(points,t):
    q=[p for p in points if 0<=t-p[0]<=.32]
    # The last accepted point can predate the current frame. Do not extend a trace
    # with duplicated frame time or extrapolate an unseen new position.
    if not q or t-q[-1][0]>.18:return
    t=q[-1][0]
    for n in range(len(q),2,-1):
        a=q[-n:]
        span=t-a[0][0]
        if span<.064 or np.ptp([p[2] for p in a])>20:continue
        x,y,_=np.array(a).T
        m,c=np.polyfit(x-t,y,1)
        if (35<abs(60*m)<127 and abs(y[-1]-y[0])>.075 and
            np.max(abs(y-m*(x-t)-c))<.009 and np.all(np.diff(y)*m>0)):
            return t,round(float(m*60),2),float(c),span

class Arc:
    def __init__(self,fit):
        self.fit=fit
        x,y,r,k=fit
        self.x=np.broadcast_to(x+r*S,(9,len(A))).copy()
        self.y=y+r*k*D+(r*np.linspace(-.034,.034,9,dtype='f')[:,None])
        u=np.linspace(-1.32,1.32,368,dtype='f')
        self.bx=np.broadcast_to(x+r*u,(50,len(u))).copy()
        self.by=y+r*(k*.94*(1-np.sqrt(1-(u/1.47)**2))+np.linspace(-.31,-.064,50,dtype='f')[:,None])
        self.bg=None
        self.start=self.last=self.last_phase=self.last_speed=None
        self.wheel=self.rpm=self.zero=self.cross=self.point=None
        self.phase=deque()
        self.green=deque(maxlen=6)
        self.turns=[]
        self.votes=0
        self.speed_trace=deque(maxlen=64)
        self.dead=False
        self.fired=False
        self.last_good=None
        self.trace_at=-1
        self.short=None
        self.recent=deque(maxlen=10)
        self.raw_phase=deque()
        self.prev_track=None
        self.watch=Watch()
        self.origin=None
        self.saved_seen=None
    def log_arc(self,t):
        import sys,csv
        session=getattr(getattr(sys.modules.get('__main__'),'source',None),'session',None)
        if not session:return
        _,speed,position,span=self.short
        if self.origin and self.origin['seen']!=self.saved_seen:
            origin={k:v for k,v in self.origin.items() if not k.startswith('pre')}
            row=dict(at=round(t,4),**origin,rotor=self.wheel,
                     zero_age=round(t-self.zero[0],3) if self.zero else None,
                     radius=round(self.fit[2],2),ratio=round(self.fit[3],3),
                     shift=getattr(session,'shift_start',0),probe=int(getattr(self,'probe',False)))
            with (session.folder/'rim-starts.csv').open('a',newline='') as stream:
                out=csv.DictWriter(stream,fieldnames=row)
                if not stream.tell():out.writeheader()
                out.writerow(row)
            self.saved_seen=self.origin['seen']
            with (session.folder/'rim-visibility.csv').open('a',newline='') as stream:
                log=csv.writer(stream)
                if not stream.tell():log.writerow(['at','frames','with_spots','span','possible_hold'])
                log.writerow([round(t,4),self.origin['preFrames'],self.origin['preSpots'],
                              self.origin['preSpan'],int(self.origin['hold'] is not None)])
        points=[q for q in self.recent if q[0]>=t-span-1e-6]
        with (session.folder/'arc-speeds.csv').open('a',newline='') as stream:
            writer=csv.writer(stream)
            if not stream.tell():writer.writerow('seconds ball_rpm turn span points wheel_rpm zero_at zero_turn radius ratio'.split())
            writer.writerow([round(t,4),speed,round(position,6),round(span,4),len(points),
                             self.wheel,*(self.zero or ('','')),round(self.fit[2],2),round(self.fit[3],3)])
    def update(self,f,t):
        if self.start is None:self.start=self.last=t
        strip=cv2.remap(f,self.x,self.y,None,1)
        v=(signal(strip).mean(0)*W).sum()
        if abs(v)>670:
            p=float(np.angle(v)/(2*np.pi))
            if self.phase and t-self.phase[-1][0]>.115:self.phase.clear()
            if self.phase:p=self.phase[-1][1]+(p-self.phase[-1][1]+.5)%1-.5
            self.phase.append((t,p))
            while self.phase and t-self.phase[0][0]>.9:self.phase.popleft()
            self.last=t
            if len(self.phase)>=6 and t-self.phase[0][0]>.36:
                ts,ps=np.array(self.phase).T
                m,c=np.polyfit(ts-ts[0],ps,1)
                if np.std(ps-m*(ts-ts[0])-c)<.115 and 4<abs(m*60/18.5)<26:
                    self.wheel=round(float(m*60/18.5),2)
                    self.last_speed=t
                    self.last_good=(t,self.wheel)
                    self.votes+=1
        # Estimate angular velocity across missing frames without bridging camera cuts.
        if abs(v)>660:
            self.raw_phase.append((t,float(np.angle(v))))
        while self.raw_phase and t-self.raw_phase[0][0]>.68:self.raw_phase.popleft()
        if len(self.raw_phase)>=9 and t-self.raw_phase[0][0]>.4 and (not self.last_speed or t-self.last_speed>.13):
            timestamps,phases=np.array(self.raw_phase).T
            omega=np.r_[np.arange(-25,-5,.25),np.arange(5,25,.25)]
            waves=np.exp(1j*(phases-(timestamps-t)*omega[:,None]*(2*np.pi*18.5/60)))
            quality=abs(waves.mean(axis=1))
            k=int(quality.argmax())
            if quality[k]>.80 and quality[abs(omega-omega[k])>3].max()<quality[k]-.10:
                self.wheel=float(omega[k])
                self.last_speed=t
                self.last_good=t,self.wheel
                self.votes+=1
        if self.last_speed==t and self.wheel:self.speed_trace.append((t,self.wheel))
        if self.last_speed is None or t-self.last_speed>.65:self.wheel=None
        if t-self.last>.42 or t-(self.last_speed or self.start)>(1.4 if self.fit[1]>.52*f.shape[0] else 2.4):
            self.dead=True
            return
        b,g,r=cv2.split(strip.astype('f'))
        green=np.maximum(g-np.maximum(b,r)-12,0).mean(0)
        green[abs(A)<.19]=0
        if green.max()>13 and 3<=np.count_nonzero(green>8)<=22:
            z=float((green@A)/green.sum()/(2*np.pi))
            self.green.append((t,z))
            if self.wheel and len(self.green)>=2:
                t0,z0=self.green[-2]
                if 0<t-t0<.17 and abs(z-z0-self.wheel*(t-t0)/60)<.012:self.zero=t,z
        track=cv2.remap(f,self.bx,self.by,None,1).astype('f')
        self.watch.observe(track,t)
        if self.bg is None:self.bg=track.copy()
        diff=cv2.blur((track-self.bg).min(2),(10,6))
        cv2.accumulateWeighted(track,self.bg,.075)
        diff[:,160:208]=0
        j,i=np.unravel_index(diff.argmax(),diff.shape)
        if self.prev_track is not None:
            # A short moving white trace can be timed before its first return.
            delta=cv2.blur((track-self.prev_track).min(2),(7,5))
            score=np.minimum(diff,delta)
            score[track.min(2)<82]=0
            score[:2]=0
            score[-2:]=0
            yy,xx=np.unravel_index(score.argmax(),score.shape)
            if score[yy,xx]>18:
                u=(float(xx)-183.5)/139
                phi=math.asin(u/1.47)/(2*math.pi)
                if not self.recent or abs(phi-self.recent[-1][1])>.009:
                    self.recent.append((t,phi,int(yy)))
                self.short=trace_speed(self.recent,t)
                if self.short and self.short[0]==t and self.wheel and self.short[1]*self.wheel<0:
                    origin=self.watch.locate(self.recent,self.short)
                    if not self.origin or t-self.origin['seen']>.43 or self.origin['rpm']*self.short[1]<0:
                        self.origin=dict(origin,rpm=self.short[1])
                    try:self.log_arc(t)
                    except OSError:pass
        self.prev_track=track
        event=None
        if diff[j,i]>27 and 2<j<48:
            u=(float(i)-183.5)/139
            if self.point:
                t0,x0=self.point
                dx=u-x0
                if 0<t-t0<.145 and .055<abs(dx)<1.38 and (x0+.58)*(u+.58)<=0:
                    sign=1 if dx>0 else -1
                    when=t0+(-.58-x0)*(t-t0)/dx
                    if (not self.cross or when-self.cross[0]>.38) and (not self.wheel or sign*self.wheel<0):
                        if self.cross and self.cross[1]==sign and .43<when-self.cross[0]<1.7:
                            speed=round(sign*60/(when-self.cross[0]),2)
                            if self.turns and not .65<speed/self.turns[-1][2]<1.26:self.turns=[]
                            event=(round(self.cross[0],4),round(when,4),speed,self.wheel)
                            self.turns.append(event)
                            self.rpm=speed
                        else:self.turns=[]
                        self.cross=when,sign
            self.point=t,u
        if self.cross and t-self.cross[0]>1.7:self.rpm=None
        if self.votes>=3 or t-self.trace_at>.4:
            import sys,csv
            session=getattr(getattr(sys.modules.get('__main__'),'source',None),'session',None)
            if session and (t-self.trace_at>.24 or (diff[j,i]>24 and 2<j<47 and t-self.trace_at>.06) or event):
                self.trace_at=t
                with (session.folder/'arc-checks.csv').open('a',newline='') as out:
                    writer=csv.writer(out)
                    if not out.tell():writer.writerow('t cx cy radius ratio rotor green zero_age rise u band turns'.split())
                    writer.writerow([round(t,3),*[round(float(q),2) for q in self.fit],self.wheel,
                                     round(float(green.max())),round(t-self.zero[0],2) if self.zero else None,
                                     round(float(diff[j,i])),round((float(i)-183.5)/139,2),int(j),len(self.turns)])
        if self.votes>=3 or len(self.turns)>=2:return self.rpm,self.wheel,event

