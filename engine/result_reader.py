"""Read a roulette result banner locally. Only numeric observations survive."""
from collections import deque
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageFont,ImageDraw
from calibrate import ORDER

def glyph(mask):
    x,y,w,h=cv2.boundingRect(mask)
    data=cv2.resize(mask[y:y+h,x:x+w],(20,32),interpolation=cv2.INTER_AREA).astype('f').ravel()
    return data/max(np.linalg.norm(data),1.)

class Banner:
    def __init__(self):
        self.hist=deque()
        self.last=-1
        self.position=None
        self.fonts=[]
        for name in ['arial','arialbd','segoeui','segoeuib','calibri','calibrib','tahomabd']:
            path=Path('C:/Windows/Fonts')/(name+'.ttf')
            if not path.exists():continue
            font=ImageFont.truetype(str(path),64)
            for n in range(10):
                im=Image.new('L',(90,96))
                ImageDraw.Draw(im).text((8,0),str(n),font=font,fill=255)
                self.fonts.append(glyph((np.asarray(im)>125).astype('uint8')*255))
        self.fonts=np.array(self.fonts)
    def digit(self,m):
        scores=(self.fonts@glyph(m)).reshape(-1,10).max(0)
        best=int(scores.argmax())
        return best,float(scores[best]),float(scores[best]-np.partition(scores,-2)[-2])
    def read(self,frame):
        if not len(self.fonts):return
        H,W=frame.shape[:2]
        roi=frame[int(.20*H):int(.845*H),int(.29*W):int(.71*W)]
        if not roi.size:return
        h,w=roi.shape[:2]
        low=np.min(roi,axis=2)
        mask=(low>190).astype('uint8')*255
        def boxes(m):
            return [cv2.boundingRect(c) for c in cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]]
        bb=[(x,y,u,v) for x,y,u,v in boxes(mask) if .026*H<v<.105*H and .16*v<u<1.07*v and abs(x+u/2-w/2)<.08*W]
        for x,y,u,v in sorted(bb,key=lambda r:-r[3]):
            group=sorted(q for q in bb if abs(q[1]-y)<.14*v and abs(q[3]-v)<.18*v and abs(q[0]-x)<1.06*v)
            if not 1<=len(group)<=2 or group[0][0]!=x:continue
            edge=group[-1][0]+group[-1][2]
            center=(edge+x)/2
            if abs(center-w/2)>.035*W:continue
            digits=[self.digit(mask[j:j+b,i:i+a]) for i,j,a,b in group]
            if min(q[1] for q in digits)<.79 or min(q[2] for q in digits)<.018:continue
            num=int(''.join(str(q[0]) for q in digits))
            if num>36 or (len(group)==2 and num<10):continue
            # Require both physical neighbours in order. Reject other numeric overlays.
            k=ORDER.index(num)
            found=[]
            for side in [-1,1]:
                start=max(0,int(center+( -3.7 if side<0 else .95)*v))
                end=min(w,int(center+(-.95 if side<0 else 3.7)*v))
                top=max(0,int(y-.26*v))
                crop=low[top:int(y+1.55*v),start:end]
                expected=ORDER[(k+side)%37]
                ok=False
                for level in (112,80,150):
                    m=(crop>level).astype('uint8')*255
                    opts=sorted((i,j,a,b) for i,j,a,b in boxes(m) if .48*v<b<1.16*v and .15*b<a<1.1*b)
                    if not 1<=len(opts)<=2:continue
                    pred=[self.digit(m[j:j+b,i:i+a]) for i,j,a,b in opts]
                    if min(q[1] for q in pred)>.70 and ''.join(str(q[0]) for q in pred)==str(expected):
                        ok=True
                        break
                found.append(ok)
            if all(found):
                pos=((center+.29*W)/W,(y+.20*H)/H,v/H)
                if self.position is not None and max(abs(a-b) for a,b in zip(self.position,pos))>.005:
                    self.hist.clear()
                self.position=pos
                return num
    def observe(self,frame,t):
        if t-self.last<.085:return
        self.last=t
        if frame.shape[0]>.59*frame.shape[1]:
            pad=round((frame.shape[0]-.5625*frame.shape[1])/2)
            frame=frame[pad:-pad]
        n=self.read(frame)
        if n is None and frame.shape[1]!=1120:
            n=self.read(cv2.resize(frame,(1120,round(1120*frame.shape[0]/frame.shape[1]))))
        if n is None and frame.shape[1]!=960:
            n=self.read(cv2.resize(frame,(960,round(960*frame.shape[0]/frame.shape[1]))))
        if n is None:return
        self.hist.append((t,n))
        while self.hist and t-self.hist[0][0]>1.15:self.hist.popleft()
        if len(self.hist)>=3 and self.hist[-3][0]<=t-.16 and all(k==n for _,k in list(self.hist)[-3:]):return n

