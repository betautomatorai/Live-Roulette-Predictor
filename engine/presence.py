"""Transient position and movement only. No face matching or frame storage."""
from pathlib import Path
import cv2, numpy as np
import csv
from concurrent.futures import ThreadPoolExecutor

class Presence:
    def __init__(self):
        model=Path(__file__).with_name('dealer-presence.onnx')
        self.detector=cv2.FaceDetectorYN_create(str(model),'',(480,160),.72,.3,100) if model.exists() else None
        self.next=self.report=0
        self.last=None
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.task=None
        self.samples=self.seen=self.cuts=0
        self.reset()
    def reset(self):
        self.base=[]
        self.departed=None
        self.returned=0
        self.missing=0
        self.before=[]
        self.after=[]
        self.likely=False
        self.absent=0
        self.departure_motion=False

    @staticmethod
    def different(before,after):
        if min(len(before),len(after))<4:return False
        a,b=np.array(before,float),np.array(after,float)
        old,new=np.median(a,axis=0),np.median(b,axis=0)
        # Require consistent shoulder colour in both windows. Ignore brightness alone.
        if max(np.max(abs(a-old)),np.max(abs(b-new)))>24:return False
        change=new-old
        return bool(np.ptp(change)>48 and np.linalg.norm(change)>52)

    def observe(self,t,x,moving,cut,colour=None):
        if cut:
            self.reset()
            self.cuts+=1
            return
        if len(self.base)<5:
            if x is None or (self.base and abs(x-np.median(self.base))>.09):self.base=[]
            if not self.base:self.before=[]
            if x is not None:
                self.base.append(x)
                if colour is not None:self.before.append(colour)
            return
        near=x is not None and abs(x-np.median(self.base))<.11
        if self.departed is None:
            if near:
                self.missing=self.absent=0
                self.departure_motion=False
                if colour is not None:self.before=(self.before+[colour])[-6:]
            elif moving or self.missing:
                self.departure_motion |= moving
                self.missing+=1
                self.absent+=int(x is None)
            if self.missing>=3:self.departed=t
        elif t-self.departed>22:self.reset()
        elif near:
            self.returned+=1
            if colour is not None:self.after.append(colour)
            if self.returned>=4:
                elapsed=t-self.departed
                likely=(self.departure_motion and self.absent>=3 and elapsed>=2.5
                        and self.different(self.before,self.after))
                self.reset()
                self.likely=likely
                return elapsed>=2.5
        else:
            self.absent+=int(x is None)
            self.after=[]
            self.returned=0
    def update(self,s,f,t,overhead):
        if self.detector is None:return
        if overhead:
            self.reset()
            self.last=None
            self.task=None
            return
        if t<self.next or (self.task and not self.task.done()):return
        self.next=t+.32
        previous=self.task
        self.task=None
        h,w=f.shape[:2]
        small=cv2.resize(f[:int(h*.56)],(480,160),interpolation=cv2.INTER_AREA)
        gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
        delta=cv2.absdiff(gray,self.last) if self.last is not None and self.last.shape==gray.shape else np.zeros_like(gray)
        self.last=gray
        edge=np.concatenate((delta[:,:72],delta[:,-72:]),axis=1)
        cut=edge.mean()>12 or (delta>35).mean()>.36
        moving=(delta[:,90:-90]>22).mean()>.045
        self.task=self.pool.submit(self.position,small,t,moving,cut)
        if previous is None:return
        observed,x,moving,cut,colour=previous.result()
        if t-observed>1.25:
            self.reset()
            return
        self.samples+=1
        self.seen+=int(x is not None)
        if x is not None:s.last_presenter=observed
        possible=self.observe(observed,x,moving,cut,colour)
        if t>=self.report or possible:
            with (s.folder/'presence.csv').open('a',newline='') as f:
                out=csv.writer(f)
                if not f.tell():out.writerow(['seconds','samples','visible','cuts','possible'])
                out.writerow([round(t,2),self.samples,self.seen,self.cuts,bool(possible)])
            self.samples=self.seen=self.cuts=0
            self.report=t+15
        return possible

    def position(self,small,t,moving,cut):
        _,found=self.detector.detect(small)
        boxes=[] if found is None else found[:,:4]
        candidates=[box for box in boxes if 55<box[0]+box[2]/2<425]
        x=colour=None
        if candidates:
            left,top,w,h=map(float,max(candidates,key=lambda box:box[2]))
            cx=left+w/2
            x=cx/480
            y=int(top+h*1.25)
            # Two strips below and to either side of the head, never the face itself.
            if w>=14 and y+int(.38*h)<=small.shape[0] and w<cx<480-w:
                band=small[y:y+int(.38*h)]
                shoulders=np.concatenate((band[:,int(cx-w):int(cx-.38*w)],
                                          band[:,int(cx+.38*w):int(cx+w)]),axis=1)
                if shoulders.size:colour=tuple(np.median(shoulders,axis=(0,1)).tolist())
        return t,x,moving,cut,colour
