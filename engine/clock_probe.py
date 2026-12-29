"""Identify decreasing one-second numeric displays in memory. Retain validated ticks only."""
import cv2
import numpy as np
from collections import deque

class Countdown:
    def __init__(self):
        self.last=-1
        self.tracks=[]
        self.latest=None
    def read(self,f,reader):
        h,w=f.shape[:2]
        small=f[0:round(.92*h),:]
        mask=(cv2.min(cv2.min(small[:,:,0],small[:,:,1]),small[:,:,2])>168).astype('uint8')*255
        boxes=sorted(cv2.boundingRect(c) for c in cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0])
        boxes=[b for b in boxes if max(9,.013*h)<b[3]<.115*h and .13*b[3]<b[2]<1.08*b[3]]
        for x,y,a,d in boxes[:120]:
            group=[q for q in boxes if abs(q[1]-y)<d*.18 and abs(q[3]-d)<d*.2 and abs(q[0]-x)<d*1.05]
            if len(group)>2 or group[0][0]!=x:continue
            digits=[reader.digit(mask[j:j+b,i:i+k]) for i,j,k,b in group]
            if min(q[1] for q in digits)<.75:continue
            n=int(''.join(str(q[0]) for q in digits))
            if n<=30:yield x+(group[-1][0]+group[-1][2]-x)/2,y,d,n

    def update(self,frame,t,reader):
        if t-self.last<.17:return
        self.last=t
        self.tracks=[q for q in self.tracks if t-q[-1][0]<1.6]
        for x,y,d,n in self.read(frame,reader):
            q=next((q for q in self.tracks if abs(q[-1][1]-x)<.55*d and abs(q[-1][2]-y)<.3*d and abs(q[-1][3]-d)<.25*d),None)
            if q is None:
                q=deque(maxlen=30)
                self.tracks.append(q)
            if q and t==q[-1][0]:continue
            q.append((t,x,y,d,n))
            valid=[r for r in q if abs((r[0]+r[4])-(t+n))<1.05 and t-r[0]<4.4]
            if len(valid)>=7 and len({r[4] for r in valid})>=3 and min(r[4] for r in valid)==n and max(r[4] for r in valid)>=5 and t-valid[0][0]>1.35:
                if not self.latest or self.latest[1]!=n or t-self.latest[0]>2:
                    self.latest=(t,n)
                    return n
                self.latest=t,n
