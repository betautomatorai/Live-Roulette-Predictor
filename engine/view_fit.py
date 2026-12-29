"""Fit physical pocket centres, keeping only numeric geometry across camera cuts."""
import cv2
import numpy as np

THETA=np.arange(1,37,2)*2*np.pi/37
RED=np.c_[np.cos(THETA),np.sin(THETA)].astype('f')
PROBE=np.float32([[0,0],[1,0],[-1,0],[0,1],[0,-1]])
def project(h,pts=PROBE):
    return cv2.perspectiveTransform(pts[None],h)[0]

def ellipse(q):
    (x,y),(d,e),roll=cv2.fitEllipse(q)
    if not 18<d<=e<1200 or d/e<.23:return
    a=np.deg2rad(roll)
    c,s=np.cos(a),np.sin(a)
    return np.array([[d*c/2,-e*s/2,x],[d*s/2,e*c/2,y],[0,0,1.]])

def detect(frame):
    height,width=frame.shape[:2]
    k=min(1,740/max(height,width))
    small=cv2.resize(frame,None,fx=k,fy=k,interpolation=cv2.INTER_AREA) if k<1 else frame
    b,g,r=cv2.split(small)
    mask=((r>82)&(g<.65*r)&(b<.68*r)).astype('uint8')
    points=[]
    for c in cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h=cv2.boundingRect(c)
        if min(w,h)<3 or max(w,h)>104:continue
        m=cv2.moments(c)
        if m['m00']>max(14,.22*w*h):
            points.append((m['m10']/m['m00'],m['m01']/m['m00']))
    if not 14<=len(points)<=100:return
    points=np.float32(points)
    rng=np.random.default_rng(137)
    best=None
    for i in range(150):
        h=ellipse(points if not i else points[rng.choice(len(points),5,replace=False)])
        if h is None:continue
        q=project(np.linalg.inv(h),points)
        keep=abs(np.linalg.norm(q,axis=1)-1)<.07
        if keep.sum()<14:continue
        h=ellipse(points[keep])
        if h is None:continue
        q=project(np.linalg.inv(h),points)
        dist=abs(np.linalg.norm(q,axis=1)-1)
        valid=np.where(dist<.055)[0]
        if not 14<=len(valid)<=20:continue
        angles=np.arctan2(q[valid,1],q[valid,0])
        gaps=np.diff(np.sort(angles),append=angles.min()+2*np.pi)
        if gaps.max()>1.18 or np.sum((gaps>.18)&(gaps<.54))<13:continue
        score=len(valid)-np.mean(dist[valid])*100
        if best is None or score>best[0]:
            best=score,h,valid[np.argsort(angles)]
            if len(valid)==18 and score>16.4:break
    if best is None:return
    _,h,idx=best
    mode='Ellipse'
    if len(idx)==18:
        # A single three-slot interval identifies the gap containing green zero.
        # Try all offsets so perspective compression cannot choose a wrong gap.
        err=.048
        for j in range(18):
            p=np.roll(points[idx],j,axis=0)
            candidate,_=cv2.findHomography(RED,p,0)
            if candidate is None or np.linalg.norm(candidate[2,:2])>.38:continue
            try:back=project(np.linalg.inv(candidate),p)
            except np.linalg.LinAlgError:continue
            rms=np.sqrt(np.mean(np.sum((back-RED)**2,axis=1)))
            if rms<err:
                h,err,mode=candidate,rms,'Perspective'
    # Anchor the reference axis to image right, independent of rotor phase.
    dx=h[0,:2]-h[0,2]*h[2,:2]
    a=np.arctan2(dx[1],dx[0])
    c,s=np.cos(a),np.sin(a)
    h=h@np.array([[c,-s,0],[s,c,0],[0,0,1]])
    h[:2]/=k
    return h,mode,len(idx)

def shape(h):
    linear=h[:2,:2]-np.outer(h[:2,2],h[2,:2])
    u,d,_=np.linalg.svd(linear)
    tilt=np.degrees(np.arccos(np.clip(d[1]/d[0],0,1)))
    roll=(np.degrees(np.arctan2(*u[::-1,0]))+90)%180-90
    return d,round(float(tilt),1),round(float(roll),1)

class Views:
    def __init__(self):
        self.items=[]
    def learn(self,h,size,spin):
        height,width=size
        norm=h.copy()
        norm[:2]/=np.array([[width],[height]])
        signature=project(norm)
        for item in self.items:
            if np.max(np.linalg.norm(item['signature']-signature,axis=1))<.022:
                break
        else:
            item=dict(id=len(self.items)+1,signature=signature,history=[],spins=set())
            self.items.append(item)
        if spin not in item['spins']:
            item['spins'].add(spin)
            item['history']=(item['history']+[norm])[-7:]
        item['signature']=project(np.median(item['history'],axis=0))
        return item['id'],len(item['spins'])
    def candidates(self,size):
        for item in sorted(self.items,key=lambda x:-len(x['spins']))[:6]:
            h=np.median(item['history'],axis=0)
            h[:2]*=np.array([[size[1]],[size[0]]])
            yield h
