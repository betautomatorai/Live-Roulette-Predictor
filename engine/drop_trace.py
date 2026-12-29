"""Search a narrow moving corridor in the rectified wheel for inward motion."""
import csv, math
import numpy as np

class Drop:
    def __init__(self):
        self.path=[]
        self.anchor=None
        self.finished=False

    def observe(self,t,angle,radius,zero):
        if not self.anchor or self.finished:return
        start,phi,rpm=self.anchor
        if not 0<t-start<.52:return
        if self.path and t-self.path[-1][0]>.13:self.path=[]
        error=(angle-phi-rpm*(t-start)/60+.5)%1-.5
        if abs(error)>.052:return
        if self.path and radius>self.path[-1][1]+3:self.path=[]
        self.path.append((t,radius,angle,zero,error))
        if len(self.path)<3 or self.path[0][1]<30 or self.path[0][1]-radius<5 or radius>26:return
        self.finished=True
        first=self.path[0]
        return dict(start=round(start,4),inward=round(first[0],4),end=round(t,4),
                    turn=round(first[2],5),zero=round(first[3],5),rpm=rpm,
                    samples=len(self.path),deviation_deg=round(360*abs(error),1))

    def step(self,gate,p,t,a,b,z):
        if self.finished or not gate.rows:return
        if a is not None and b and 14<abs(b)<48:
            self.anchor=t,float(a),float(b)
            self.path=[]
            return
        if not self.anchor:return
        start,angle,speed=self.anchor
        if not 0<t-start<.52:return
        mid=round(720*(angle+speed*(t-start)/60))
        cols=(mid+np.arange(-37,38))%720
        patch=p[16:37,cols,:].min(axis=2)
        y,x=np.unravel_index(patch.argmax(),patch.shape)
        if patch[y,x]<156 or np.count_nonzero(patch>145)>180:return
        return self.observe(t,float(cols[x]/720),int(y+16),z)

def sample(gate,p,t,a,b,z,folder):
    if not hasattr(gate,'drop') or gate.drop_spin!=gate.n:
        gate.drop=Drop()
        gate.drop_spin=gate.n
    event=gate.drop.step(gate,p,t,a,b,z)
    if event:
        with (folder/'inward.csv').open('a',newline='') as stream:
            out=csv.DictWriter(stream,fieldnames=['spin',*event])
            if not stream.tell():out.writeheader()
            out.writerow(dict(spin=gate.n,**event))

