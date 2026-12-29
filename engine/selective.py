"""Overhead single-zero sensor. Pixels never leave the frame processing loop."""
import cv2
import sys
import numpy as np
from collections import deque
from calibrate import label
from motion import point, summarize
from trial import record
from engine_reload import prepare,install,load
first_ring=load("early").first_ring
Countdown=load("clock_probe").Countdown
research_status=load("research").status
drop_sample=load("drop_trace").sample
Presence=load('presence').Presence
handover=load('dealer').handover
prior_update=load("prior_motion").update
grid_sample=load('table_grid').sample
replacement=None
if __name__=='wheellab_selective':
    replacement,record=prepare()
from view_fit import detect, shape, project, Views
from calibrate import ORDER

def log_test(gate,t,done=None):
    try:
        record(gate,t,done)
    except (OSError, ValueError, ArithmeticError, np.linalg.LinAlgError):
        gate.test_picks=None

A=np.arange(720)*np.pi/360
V=np.exp(1j*A)
R=np.arange(178,432,4)[:,None]
G=(300,295,285,274,.98,.65,.05,0)

def locate(frame):
    h,w=frame.shape[:2]
    scale=520/max(w,h)
    thumb=cv2.resize(frame,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    b,g,r=cv2.split(thumb)
    red=((r>110)&(g<.54*r)&(b<.54*r)).astype('uint8')
    centers=[]
    for c in cv2.findContours(cv2.morphologyEx(red,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)),0,2)[0]:
        x,y,u,v=cv2.boundingRect(c)
        if 5<=min(u,v) and max(u,v)<83 and .55<u/v<1.8 and cv2.contourArea(c)>.26*u*v:
            centers.append((x+u/2,y+v/2))
    if len(centers)<12:
        return
    pts=np.array(centers,np.float32)
    best=11
    result=None
    rng=np.random.default_rng(3)
    for _ in range(100):
        p=pts[rng.choice(len(pts),3,replace=False)]
        try:
            x,y=np.linalg.solve(2*(p[1:]-p[0]),np.sum(p[1:]**2-p[0]**2,axis=1))
        except np.linalg.LinAlgError:
            continue
        rad=np.linalg.norm(p[0]-[x,y])
        if not 38<rad<210: continue
        good=abs(np.linalg.norm(pts-[x,y],axis=1)-rad)<rad*.07
        if good.sum()<=best: continue
        q=pts[good]
        (cx,cy),(d,e),angle=cv2.fitEllipse(q)
        if 45<angle<135: d,e=e,d
        if not .86<e/d<1.08: continue
        best=good.sum()
        result=(cx/scale,cy/scale,d/536/scale,e/536/scale)
    return result

def slope(q,t,a,window,minimum):
    if q and t-q[-1][0]>.36: q.clear()
    if a is None:return
    if q:a=q[-1][1]+(a-q[-1][1]+.5)%1-.5
    q.append((t,a))
    while t-q[0][0]>window:q.popleft()
    if len(q)<4 or t-q[0][0]<minimum:return
    x,y=np.array(q).T
    x-=x.mean()
    y-=y.mean()
    m=x@y/(x@x)
    if np.std(y-m*x)<.025:return round(float(m*60),2)

class Gate:
    def __init__(self):
        self.maps=None
        self.retry=-1
        self.state='Waiting for overhead wheel'
        self.n=0
        self.views=Views()
        self.presence=Presence()
        self.countdown=Countdown()
        self.next_diag=0
        self.last_grid=None
        self.reset()
    def reset(self):
        self.outer=deque()
        self.rotor=deque()
        self.pocket=deque()
        self.spread=None
        self.rows=[]
        self.bg=None
        self.last=-10
        self.last_ball=-10
        self.sent=False
        self.closed=False
        self.prev=None
        self.votes=deque(maxlen=4)
        self.last_zero=None
        self.ball_fix=None
        self.ring_trace_at=-1
        self.seated=None
        self.fit=None
        self.profile=self.visits=None
        self.geometry=None
        self.mode='Searching'
        self.red_count=0
        self.quality=deque(maxlen=1800)
        self.tilt=self.roll=None
        self.resume=deque(maxlen=8)
        self.blank_frames=0
        self.repeats=0
        self.active_seen=0
        self.total_seen=0
    def read_ring(self,f,maps):
        p=cv2.remap(f,*maps,cv2.INTER_LINEAR)
        b,g,r=cv2.split(p[18:27].astype('f'))
        red=((r>85)&(g<r*.65)&(b<r*.68)).mean(0)>.35
        green=np.maximum(g-np.maximum(b,r)-5,0).mean(0)
        vec=green@V
        count=int(np.sum(red&~np.roll(red,1)))
        if not (.22<red.mean()<.63 and 13<=count<=25 and green.max()>10 and
                abs(vec)>.82*green.sum() and p[34:45,:,1].mean()<105):return
        z=float(np.angle(vec)/(2*np.pi)%1)
        # Check the odd numbered pocket offsets from zero in the rectified ring.
        idx=np.rint((z+np.arange(37)/37)*720).astype(int)%720
        agreement=float(np.mean(red[idx]==(np.arange(37)%2==1)))
        if agreement<.70:return
        self.red_count=count
        self.quality.append(agreement)
        return p,z
    def candidates(self,f):
        for h in self.views.candidates(f.shape[:2]):
            yield h,'Reused'
        model=detect(f)
        if model:yield model[:2]
        fit=locate(f)
        if fit:
            x,y,sx,sy=fit
            yield np.array([[268*sx,0,x],[0,268*sy,y],[0,0,1.]]),'Overhead'
    def acquire(self,f):
        for h,mode in self.candidates(f):
            if not np.isfinite(h).all():continue
            d,tilt,roll=shape(h)
            if d[1]<17 or d[0]>max(f.shape[:2])*.54:continue
            grid=np.stack((R*np.cos(A),R*np.sin(A)),axis=2).astype('f')/268
            xy=cv2.perspectiveTransform(grid,h)
            maps=cv2.convertMaps(xy,None,cv2.CV_16SC2)
            obs=self.read_ring(f,maps)
            if obs is None:continue
            self.maps=maps
            self.fit=tuple(map(float,(*h[:2,2],*(d/268))))
            self.geometry=h
            self.mode=mode
            self.tilt,self.roll=tilt,roll
            return obs
    def sample(self,f,t):
        if self.maps is None:
            if t<self.retry:return
            self.retry=t+.32
            obs=self.acquire(f)
        else:obs=self.read_ring(f,self.maps)
        if obs is None:return
        p,z=obs
        if self.prev is not None and np.mean(cv2.absdiff(self.prev,p)[18:27])<1.3:
            self.repeats+=1
            return
        self.prev=p
        w=slope(self.rotor,t,z,1.6,.24)
        ring=p[32:60,:,1].astype('f')
        if self.bg is None:self.bg=ring.copy()
        rise=cv2.blur(np.maximum(ring-self.bg,0),(10,4))
        cv2.accumulateWeighted(ring,self.bg,.065)
        # Continue a confirmed track through the lower arc only when the frame
        # contains a fresh white highlight near its expected angular position.
        lower=None
        if self.ball_fix and 0<t-self.ball_fix[0]<.16:
            before,angle,speed=self.ball_fix
            target=(angle+speed*(t-before)/60)%1
            if np.sin(target*2*np.pi)>.62:
                idx=(round(target*720)+np.arange(-16,17))%720
                band=rise[4:,idx]
                row,col=np.unravel_index(band.argmax(),band.shape)
                column=idx[col]
                if (band[row,col]>26 and np.sin(A[column])>.76 and
                    p[36+row,column].min()>95 and abs((column/720-angle+.5)%1-.5)>.003):
                    lower=float(column/720)
        rise[:,np.sin(A)>.76]=0
        y,x=np.unravel_index(rise.argmax(),rise.shape)
        a=lower if lower is not None else x/720 if rise[y,x]>20 and y>=4 else None
        b=slope(self.outer,t,a,.62,.14)
        if b is not None and not (12<abs(b)<105 and w and b*w<0):b=None
        if b is not None and a is not None:self.ball_fix=t,float(a),b
        # Prefer a bright, roughly neutral ball over white lettering and red reflections.
        zone=p[3:15].astype('f')
        pocket=cv2.blur(zone[:,:,1]*.70+zone.min(2)*.30,(9,4))
        py,px=np.unravel_index(pocket.argmax(),pocket.shape)
        if pocket[py,px]>138:
            self.pocket.append((t,(px/720-z)%1))
        while self.pocket and t-self.pocket[0][0]>.85:self.pocket.popleft()
        stable=False
        self.spread=None
        if len(self.pocket)>=6 and self.pocket[-1][0]-self.pocket[0][0]>.70:
            angles=np.array(self.pocket)[:,1]
            self.spread=round(float(np.ptp(np.unwrap(angles*2*np.pi))*37/(2*np.pi)),4)
            # Reject isolated highlights. Require a persistent cluster relative to zero.
            pos=np.angle(np.exp(2j*np.pi*angles).mean())/(2*np.pi)
            offset=((angles-pos+.5)%1-.5)*37
            keep=abs(offset)<.42
            if keep.sum()>=6 and keep.mean()>=.78:
                times=np.array(self.pocket)[:,0][keep]
                stable=bool(times[-1]-times[0]>=.55 and t-times[-1]<.18)
                if stable:
                    slot=pos*37+float(np.median(offset[keep]))
                    if abs(slot-round(slot))<.34:self.seated=ORDER[round(slot)%37]
        self.last=t
        board=getattr(getattr(sys.modules.get('__main__'),'source',None),'board',None)
        if board and not getattr(self,'drop_error',False):
            try:drop_sample(self,p,t,a,b,z,sys.modules['__main__'].source.session.folder)
            except Exception as err:
                self.drop_error=True
                board.send(note='Inward trace paused: '+type(err).__name__)
        if board and t-self.ring_trace_at>.14:
            import csv
            self.ring_trace_at=t
            with (sys.modules['__main__'].source.session.folder/'ring-checks.csv').open('a',newline='') as file:
                writer=csv.writer(file)
                if not file.tell():writer.writerow('t radius tilt zero wheel ball angle peak'.split())
                writer.writerow([round(t,3),round(self.fit[2]*268),self.tilt,round(z,4),w,b,round(a,4) if a is not None else None,round(float(rise[y,x]))])
        if board and w is not None:
            sys.modules['__main__'].source.frame_width=f.shape[1]
            first_ring(self,t,a,b,w,z)
            moving=float(a) if a is not None and b is not None else None
            seated=stable and self.seated is not None
            if seated:moving=(z+ORDER.index(self.seated)/37)%1
            board.send(motion=dict(t=round(t,4),zero=z,angle=moving,rotor=w,
                                   speed=w if seated else b,seated=bool(seated)))
        return b,w,a,z,stable
    def end(self,reason):
        if self.rows and self.rows[-1][0]-self.rows[0][0]>=1:
            data=summarize(self.rows)
            data.update(start_s=round(self.rows[0][0],3),end_s=round(self.rows[-1][0],3),
                        last_outer_detection_s=round(self.last_ball,3),status=reason)
            if reason=='settled':data['settled_s']=round(self.pocket[0][0],3)
            else:data['settled_s']=None
            for key,j in [('ball',2),('wheel',3)]:
                vals=[r[j] for r in self.rows if r[j] is not None]
                data[key+'_last_valid_rpm']=round(float(np.median(vals[-12:])),2) if vals else None
            data.update(optical_number=self.seated if reason=='settled' else None,
                        repeated_frames=self.repeats,view_scale=round(self.fit[2],3) if self.fit else None,
                        aspect=round(self.fit[3]/self.fit[2],3) if self.fit else None)
            data.update(view_id=self.profile,view_spins=self.visits,calibration=self.mode,
                        apparent_tilt_deg=self.tilt,axis_deg=self.roll,
                        ring_agreement_pct=round(float(np.mean(self.quality))*100,1) if self.quality else None)
            data.update(radius_major_px=round(self.fit[2]*268,1),radius_minor_px=round(self.fit[3]*268,1),
                        zero_initial_deg=round(self.rows[0][5]*360,2),zero_final_deg=round(self.rows[-1][5]*360,2),
                        tracked_fps=round((len(self.rows)-1)/data['seconds'],2))
            result=data,self.rows
            log_test(self,self.rows[-1][0],result)
            self.rows=[]
            return result
        self.rows=[]
    def diagnose(self,f,t):
        import csv,sys
        source=getattr(sys.modules.get('__main__'),'source',None)
        if source is None or not hasattr(source,'board'):return
        # A brief camera segment (<1s) can disappear without an end packet.
        # Only settle an already-read outcome after tracking has ended.
        board=source.board
        if t>=getattr(self,'next_grid',0):
            self.next_grid=t+2
            try:grid_sample(source,f,t)
            except Exception as exc:
                self.next_grid=t+30
                board.send(note='History grid unavailable · '+type(exc).__name__)
        if (not self.rows and self.maps is None and board.n==self.n
                and board.done is None and board.number is not None and t-board.read_at>=1):
            board.finish()
        tick=self.countdown.update(f,t,source.board.reader)
        if tick is not None:
            with (source.session.folder/'timing.csv').open('a',newline='') as out:
                writer=csv.writer(out)
                if not out.tell():writer.writerow(['seconds','countdown'])
                writer.writerow([round(t,3),tick])
        source.session.timer=self.countdown.latest
        try:prior_update(source,t,tick)
        except (OSError,ValueError,KeyError,IndexError,TypeError) as err:
            if not hasattr(self,'prior_error'):
                self.prior_error=True
                source.board.send(note='Previous-spin estimate unavailable. '+str(err))
        s=source.session
        if hasattr(s,'folder') and t>=getattr(s,'lab_check',0):
            try:research_status(source,t)
            except Exception as err:
                s.lab_check=t+10
                board.send(note='Research refresh paused: '+type(err).__name__)
        try:
            if hasattr(s,'dealer_link') and self.presence.update(s,f,t,self.maps is not None):
                handover(s,t,self.presence.likely)
        except (OSError,cv2.error,ValueError):
            self.presence.next=t+30
        if t<self.next_diag:return
        self.next_diag=t+3
        thumb=cv2.resize(f,(160,90),interpolation=cv2.INTER_AREA)
        change=float(cv2.absdiff(thumb,self.last_grid).mean()) if self.last_grid is not None else 0
        self.last_grid=thumb
        b,g,r=cv2.split(thumb.astype('f'))
        model=None if self.maps else detect(f)
        mode=self.mode if self.maps else model[1] if model else 'no full ring'
        red=float(((r>82)&(g<.65*r)&(b<.68*r)).mean())
        try:
            with (source.session.folder/'camera.csv').open('a',newline='') as out:
                w=csv.writer(out)
                if not out.tell():w.writerow(['seconds','width','height','change','brightness','red_pct','model','red_pockets','aligned','still_seconds'])
                w.writerow([round(t,2),f.shape[1],f.shape[0],round(change,2),round(float(thumb.mean()),2),round(red*100,2),mode,self.red_count if self.maps else model[2] if model else 0,bool(self.maps),round(t-source.last_change,2)])
        except OSError:pass

    def update(self,f,t):
        global replacement
        if t>0 and replacement is not None and install(replacement):replacement=None
        if t>0:self.diagnose(f,t)
        obs=self.sample(f,t)
        done=packet=None
        if obs is None:
            if self.maps and t-self.last>.65:
                done=self.end('view lost')
                self.reset()
                self.maps=None
                self.state='Waiting for overhead wheel'
            return done,None,None
        b,w,a,z,stable=obs
        if self.closed:
            if b and w and abs(b)>30 and 3<abs(w)<30 and not stable:
                self.resume.append(t)
                if len(self.resume)==8 and t-self.resume[0]<.65:
                    self.reset()
                    self.maps=None
                    self.retry=t
                    return None,None,None
            else:self.resume.clear()
        if not self.closed:
            if b and w and 3<abs(w)<30:
                self.votes.append(t)
                if not self.rows and len(self.votes)==4 and t-self.votes[0]<.5:
                    self.n+=1
                    proposal=self.geometry
                    if self.mode=='Reused':
                        fresh=detect(f)
                        if fresh and fresh[1]=='Perspective':
                            shift=np.linalg.norm(project(fresh[0])-project(self.geometry),axis=1)
                            if shift.max()<self.fit[3]*20:
                                proposal=fresh[0]
                    self.profile,self.visits=self.views.learn(proposal,f.shape[:2],self.n)
            if self.rows or (len(self.votes)==4 and t-self.votes[0]<.5):
                if a is not None:self.last_ball=t
                self.rows.append((t,self.n,b,w,a,z))
                age=t-self.rows[0][0]
                if age>=3 and not self.sent:
                    self.sent=True
                    packet=summarize(self.rows)
                    if not stable and t-self.last_ball<.65:
                        log_test(self,t)
                if stable or t-self.last_ball>10 or age>60:
                    done=self.end('settled' if stable else 'incomplete')
                    self.closed=True
        self.state='Settled' if self.closed and stable else 'Waiting for next view' if self.closed else 'Tracking' if self.rows else 'Finding ball'
        return done,packet,(b,w,a,z)
    def diagram(self,obs,reverse):
        img=np.full((590,600,3),(28,20,12),np.uint8)
        if obs:
            b,w,a,z=obs
            for r,c in [(.98,(194,225,80)),(.65,(62,191,255))]:
                cv2.ellipse(img,(300,295),(round(285*r),round(274*r)),0,0,360,c,2)
            label(img,G,z,reverse)
            cv2.circle(img,point(G,.65,z),12,(70,230,94),-1)
            if a is not None:cv2.circle(img,point(G,.98,a),9,(255,255,255),-1)
        size=cv2.getTextSize(self.state,0,.7,1)[0][0]
        cv2.putText(img,self.state,(300-size//2,300),0,.7,(222,240,240),1,cv2.LINE_AA)
        return img
