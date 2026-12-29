import cv2
import numpy as np
from motion import point
from motion import DEFAULT

ORDER=[0,32,15,19,4,21,2,25,17,34,6,27,13,36,11,30,8,23,10,5,24,16,33,1,20,14,31,9,22,18,29,7,28,12,35,3,26]

def label(frame,g,zero,reverse):
    if zero is None:
        return
    for i,n in enumerate(ORDER):
        a=zero+(-1 if reverse else 1)*i/37
        x,y=point(g,g[5]*.78,a)
        size=max(.32,min(.7,min(g[2:4])/555))
        (w,h),_=cv2.getTextSize(str(n),0,size,1)
        for color,thick in [((10,16,20),3),((127,255,143) if not i else (255,255,255),1)]:
            cv2.putText(frame,str(n),(x-w//2,y+h//2),0,size,color,thick,cv2.LINE_AA)

def fit(points,w,h):
    if len(points)<20:
        return
    p=np.array(points,np.float32)
    rng=np.random.default_rng(8)
    best=0
    answer=None
    for k in range(145):
        sample=p if not k else p[rng.choice(len(p),7,replace=False)]
        try:
            (x,y),(d,e),angle=cv2.fitEllipse(sample)
        except cv2.error:
            continue
        if not (.31*w<x<.69*w and .31*h<y<.69*h and min(d,e)>.28*min(w,h) and max(d,e)<1.16*max(w,h)):
            continue
        if angle>45 and angle<135:
            d,e=e,d
            angle-=90
        if angle>=135:
            angle-=180
        u,v=normalize(p,x,y,d/2,e/2,angle)
        keep=abs(np.hypot(u,v)-1)<.032
        coverage=len(np.unique(np.floor(np.arctan2(v[keep],u[keep])*8/np.pi)))
        if coverage<11 or sum(keep)<18:
            continue
        score=sum(keep)*coverage
        if score>best:
            best=score
            answer=(x,y,d/2,e/2,angle)
    return answer

def normalize(p,x,y,rx,ry,angle):
    a=np.radians(angle)
    dx,dy=p[:,0]-x,p[:,1]-y
    return (dx*np.cos(a)+dy*np.sin(a))/rx,(dy*np.cos(a)-dx*np.sin(a))/ry

class Calibrator:
    def __init__(self):
        self.green=[]
        self.white=[]
        self.prev=None
    def add(self,img):
        h,w=img.shape[:2]
        self.w=480
        self.h=round(480*h/w)
        thumb=cv2.resize(img,(self.w,self.h),interpolation=cv2.INTER_AREA)
        hsv=cv2.cvtColor(thumb,cv2.COLOR_BGR2HSV)
        light=thumb.min(2)
        if self.prev is not None:
            moving=(cv2.subtract(light,self.prev)>35)&(light>144)
            self.collect(moving.astype('uint8'),self.white,.52)
        self.prev=light
        self.collect(cv2.inRange(hsv,(34,65,46),(91,255,255)),self.green,.32)
    def collect(self,mask,points,lo):
        contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for c in sorted(contours,key=cv2.contourArea,reverse=True)[:12]:
            x,y,w,h=cv2.boundingRect(c)
            if w*h<9 or max(w,h)>self.w*.17:
                continue
            x+=w/2
            y+=h/2
            if lo<np.hypot(2*x/self.w-1,2*y/self.h-1)<1.18:
                points.append((x,y))
    def solve(self):
        green=fit(self.green,self.w,self.h)
        white=fit(self.white,self.w,self.h)
        if not green and not white:
            return DEFAULT.copy(),'No reliable orbit. Retry during motion or align manually.'
        x,y,rx,ry,angle=green or white
        ratio=.73/.94
        note='Zero only. Ball ring estimated.'
        if green and white:
            u,v=normalize(np.array(self.white),*green)
            radii=np.hypot(u,v)
            hist,edges=np.histogram(radii,bins=48,range=(1.08,1.8))
            r=edges[hist.argmax()]+.0075
            mask=abs(radii-r)<.035
            if len(np.unique(np.floor(np.arctan2(v[mask],u[mask])*6/np.pi)))>=9:
                ratio=1/r
                note='Both paths fitted. Verify the dots before recording.'
        if not green:
            note='Ball only. Zero ring estimated.'
        scale=.94*(ratio if green else 1)
        settings=[x*100/self.w,y*100/self.h,rx*100/self.w/scale,ry*100/self.h/scale,94,94*ratio,5,angle]
        return [round(v,1) for v in settings],note
