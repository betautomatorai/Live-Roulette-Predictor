from collections import deque
import cv2
from calibrate import ORDER
from engine_reload import load
rows=load('strip_locator').rows
digits=load('strip_digits').digits

def anchored_choices(choices,w,h):
    """Keep the newest cell at index zero even if several digits are missing."""
    pitch=min(w*.01835,h*.03655)
    x=w/2+10.91*pitch
    grid=False
    compact=False
    other=[]
    for c in choices:
        count,left,y,step=c
        offset=(left-x)/pitch
        if abs(step-pitch)<1.3 and -.25<=offset<=5.25 and abs(offset-round(offset))<.25:
            level=(y-h/2)/pitch
            if 1.95<=level<=8.75:
                grid=True
                continue
            if abs(level-9.13)<.32:
                compact=True
                continue
        other.append(c)
    if grid or compact:
        return [(11,x,h/2+(2.30 if grid else 9.13)*pitch,pitch)]
    return other

class History:
    """Fallback for the eleven-cell Portuguese table result strip."""
    def __init__(self,reader):
        self.reader=reader
        self.reset()
    def reset(self):
        self.previous=None
        self.last=-1
        self.checked=0
        self.fit=None
        self.samples=deque(maxlen=5)
    def read(self,frame,threshold=.55):
        h,w=frame.shape[:2]
        pitch=min(w*.01835,h*.03655)
        if pitch<17:return
        y=round(h/2+9.13*pitch)
        x=w/2+10.91*pitch
        if self.fit is not None:
            count,x,y,pitch=self.fit
            # Re-anchor partial runs only on the known 20-cell layout.
            offset=(x-w*.151)/pitch
            if (abs(y/h-.87)<.025 and abs(pitch/w-.0412)<.001
                and abs(offset-round(offset))<.14 and 0<=round(offset)<=20-count):
                count,x,pitch=20,w*.151,w*.0412
            y=round(y)
        else:count=11
        strip=frame[max(0,y-round(pitch*.32)):y+round(pitch*.32)]
        values=[]
        for i in range(min(count,20)):
            mid=round(x+i*pitch)
            radius=round(pitch*.40)
            img=strip[:,mid-radius:mid+radius]
            if not img.size:return
            peak=img.max(2)
            mask=(peak>max(87,threshold*float(peak.max()))).astype('uint8')*255
            boxes=sorted(cv2.boundingRect(c) for c in cv2.findContours(mask,0,2)[0] if cv2.contourArea(c)>2)
            boxes=[a for a in boxes if .20*pitch<=a[3]<.52*pitch and a[2]<.45*pitch]
            value=None
            if 1<=len(boxes)<=2:
                digits=[self.reader.digit(mask[j:j+b,l:l+a]) for l,j,a,b in boxes]
                if min(q[1] for q in digits)>.77 and min(q[2] for q in digits)>.012:
                    n=int(''.join(str(q[0]) for q in digits))
                    b,g,r=img[mask>0].mean(0)
                    color='red' if r>g*1.45 else 'green' if g>r*1.4 else 'white'
                    if n<=36 and (len(boxes)==1 or n>=10) and color==('green' if n==0 else 'red' if ORDER.index(n)%2 else 'white'):
                        value=n
            values.append(value)
        return values
    def observe(self,frame,t,age):
        if frame is None or t-self.last<.16:return
        self.last=t
        if self.checked%8==0 and self.previous is None and hasattr(frame,"shape"):
            raw_choices=rows(frame)
            # The Portuguese Last 500 grid contains older rows aligned with the
            # compact strip. Never treat the bottom of that grid as a new result.
            h,w=frame.shape[:2]
            pitch=min(w*.01835,h*.03655)
            choices=anchored_choices(raw_choices,w,h)
            best=0
            fit=None
            for candidate in choices:
                self.fit=candidate
                values=self.read(frame)
                number=sum(n is not None for n in values or [])
                if number>best:best,fit=number,candidate
            self.fit=choices[0] if len(choices)==1 and choices[0][3]==pitch else fit
            if self.fit and self.fit[3]==pitch and best==0:
                self.samples.clear()
                self.fit=None
            import sys,csv
            session=getattr(getattr(sys.modules.get('__main__'),'source',None),'session',None)
            if session:
                with (session.folder/'strip-fit.csv').open('a',newline='') as f:
                    csv.writer(f).writerow([round(t,2),best,*[tuple(round(float(v),1) for v in c) for c in raw_choices]])
        line=self.read(frame)
        # Recover faint or compressed digits only when two other thresholds agree.
        if line and 3<=sum(x is not None for x in line)<8 and None in line:
            low=self.read(frame,.46)
            high=self.read(frame,.65)
            if low and high and len(low)==len(high)==len(line):
                line=[a if a is not None else b if b==c else None
                      for a,b,c in zip(line,low,high)]
        if line and len(line)==11 and hasattr(frame,'shape') and None in line:
            h,w=frame.shape[:2]
            p=min(w*.01835,h*.03655)
            y=round(h/2+9.13*p)
            if p>=17 and (not self.fit or abs(self.fit[2]-y)<.35*p):
                for i,v in enumerate(line):
                    if v is not None:continue
                    x=round(w/2+(10.97+i)*p)
                    patch=frame[y-round(.31*p):y+round(.31*p),x-round(.43*p):x+round(.43*p)]
                    if patch.size:line[i]=digits(self.reader,patch)
        self.checked+=1
        if self.checked%10==1:
            import sys,csv
            session=getattr(getattr(sys.modules.get('__main__'),'source',None),'session',None)
            if session:
                with (session.folder/'result-checks.csv').open('a',newline='') as f:
                    w=csv.writer(f)
                    if not f.tell():w.writerow(['seconds','age','recognized','baseline','latest'])
                    w.writerow([round(t,2),round(age,2),sum(x is not None for x in line or []),bool(self.previous),line[0] if line else None])
        if not line:return
        if self.samples and len(line)!=len(self.samples[-1]):self.samples.clear()
        self.samples.append(line)
        if len(self.samples)<3:return
        # Require three agreeing reads. Missing digits can be recovered across
        # five frames, but a conflicting digit never earns a majority vote.
        stable=[]
        for cell in zip(*self.samples):
            if cell[-1] is not None and cell[-1]==cell[-2]==cell[-3]:
                stable.append(cell[-1])
                continue
            present=[n for n in cell if n is not None]
            stable.append(present[0] if len(present)>=3 and len(set(present))==1 else None)
        if sum(v is not None for v in stable)>=10 and stable!=getattr(self,'last_saved',None):
            import sys,csv
            session=getattr(getattr(sys.modules.get('__main__'),'source',None),'session',None)
            if session:
                with (session.folder/'verified-strip.csv').open('a',newline='') as f:
                    csv.writer(f).writerow([round(t,3),*stable])
                self.last_saved=stable
        if age<3 or (self.previous is None and age<6):
            if sum(v is not None for v in stable)>=6:self.previous=stable
            return
        if self.previous is None or stable[0] is None or stable[0]!=line[0]:return
        pairs=[(a,b) for a,b in zip(self.previous,stable[1:]) if a is not None and b is not None]
        if len(pairs)>=5 and len(set(pairs))>=3 and all(a==b for a,b in pairs):
            return stable[0]
