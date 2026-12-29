from collections import deque
import math
import cv2
import numpy as np

DEFAULT=[50,50,49,49,94,73,5,0]
N = 720
def geometry(w,h,settings):
    x,y,rx,ry,ball,wheel,band=settings[:7]
    return (w*x/100,h*y/100,w*rx/100,h*ry/100,ball/100,wheel/100,band/100,settings[7] if len(settings)>7 else 0)

def point(g,r,a):
    x,y=g[2]*r*math.cos(a*math.tau),g[3]*r*math.sin(a*math.tau)
    c,s=math.cos(math.radians(g[7])),math.sin(math.radians(g[7]))
    return round(g[0]+c*x-s*y),round(g[1]+s*x+c*y)

def peak(signal,minimum):
    smooth=cv2.GaussianBlur(np.tile(signal,3).astype('float32')[None,:],(15,1),3)[0,N:2*N]
    i=int(smooth.argmax())
    strength=float(smooth[i])
    around=(np.arange(N)-i+N//2)%N-N//2
    competitor=float(smooth[abs(around)>23].max())
    if strength<minimum or competitor>strength*.85:
        return None
    weight=smooth*(abs(around)<14)
    return float((i+np.average(around,weights=weight))/N%1)

class Track:
    def __init__(self,limit,window):
        self.limit,self.window=limit,window
        self.samples=deque()
    def update(self,t,a):
        q=self.samples
        if q and (t-q[-1][0]>.47/self.limit or t<=q[-1][0]):
            q.clear()
        if a is None:
            return None
        if q:
            delta=(a-q[-1][1]+.5)%1-.5
            if abs(delta)>self.limit*(t-q[-1][0])+.012:
                return None
            a=q[-1][1]+delta
        q.append((t,a))
        while q and t-q[0][0]>self.window:
            q.popleft()
        if len(q)<4 or t-q[0][0]<self.window*.48:
            return None
        x,y=np.array(q).T
        x=x-x.mean()
        y=y-y.mean()
        slope=(x@y)/(x@x)
        if np.std(y-x*slope)>.012+abs(slope)*.011:
            return None
        return round(float(slope)*60,2)

class Sensor:
    def __init__(self,w,h,settings):
        self.g=g=geometry(w,h,settings)
        self.ball=Track(5,.32)
        self.wheel=Track(1,.55)
        self.bg=None
        self.maps=[]
        a=np.arange(N)*math.tau/N
        c,s=np.cos(np.radians(g[7])),np.sin(np.radians(g[7]))
        for r in g[4:6]:
            radii=np.linspace(r-g[6],r+g[6],20)[:,None]
            self.maps.append(cv2.convertMaps((g[0]+radii*(c*g[2]*np.cos(a)-s*g[3]*np.sin(a))).astype('f'),
                                             (g[1]+radii*(s*g[2]*np.cos(a)+c*g[3]*np.sin(a))).astype('f'),cv2.CV_16SC2))
    def read(self,frame,t):
        outer,inner=[cv2.remap(frame,*m,cv2.INTER_LINEAR) for m in self.maps]
        white=outer.min(axis=2).astype('f')
        if self.bg is None:
            self.bg=white.copy()
        diff=np.maximum(white-self.bg,0)*(white>125)
        cv2.accumulateWeighted(white,self.bg,.075)
        b=peak(np.partition(diff,-4,axis=0)[-4:].mean(0),26)
        blue,green,red=cv2.split(inner.astype('f'))
        z=peak(np.maximum(green-np.maximum(red,blue)-12,0).mean(0),5)
        return self.ball.update(t,b), self.wheel.update(t,z),b,z

def summarize(rows):
    out={'spin':rows[0][1],'seconds':round(rows[-1][0]-rows[0][0],2),'frames':len(rows)}
    for i,key in [(2,'ball'),(3,'wheel')]:
        pairs=[(r[0]-rows[0][0],r[i]) for r in rows if r[i] is not None]
        out[key+'_coverage_pct']=round(100*len(pairs)/len(rows))
        for label,start,end in [('early',.25,.85),('at3',2.5,3.01),('latest',out['seconds']-.5,out['seconds']+.01)]:
            vals=[v for t,v in pairs if start<=t<=end]
            out[key+'_'+label]=round(float(np.median(vals)),2) if len(vals)>=4 else None
        a,b=out[key+'_early'],out[key+'_at3']
        out[key+'_change_abs_rpm']=round(abs(b)-abs(a),2) if None not in (a,b) else None
    return out

class Runs:
    def __init__(self):
        self.n=0
        self.rows=[]
        self.last=-1
        self.sent=False
        self.hits=deque(maxlen=4)
    def push(self,t,b,w,ba,wa):
        done=None
        if self.rows and t-self.last>.85:
            done=summarize(self.rows)
            self.rows=[]
            self.hits.clear()
        if b is not None and abs(b)>18:
            self.last=t
            self.hits.append(t)
        if not self.rows and len(self.hits)==4 and t-self.hits[0]<.35:
            self.n+=1
            self.sent=False
            self.rows=[(t,self.n,b,w,ba,wa)]
        elif self.rows:
            self.rows.append((t,self.n,b,w,ba,wa))
        return done

def demo(t,w=640,h=480):
    img=np.full((h,w,3),24,np.uint8)
    g=geometry(w,h,[50,50,49,49,94,73,5])
    for r,color in [(1,(88,90,94)),(.985,(42,40,37)),(.83,(104,110,116)),(.64,(39,37,33))]:
        cv2.ellipse(img,(w//2,h//2),(round(g[2]*r),round(g[3]*r)),0,0,360,color,-1)
    phase=-.22*t-.012*math.sin(t*2)
    for i in range(37):
        a=phase+i/37
        pts=np.array([point(g,r,a+d/37) for r,d in [(.65,-.48),(.81,-.48),(.81,.48),(.65,.48)]])
        cv2.fillConvexPoly(img,pts,(42,168,51) if not i else ((28,33,183) if i%2 else (16,14,13)))
    s=t%10
    if s<8:
        cv2.circle(img,point(g,.94,(2.45+.15*(int(t//10)%2))*s-.1*s*s),7,(251,251,251),-1,cv2.LINE_AA)
    return img

