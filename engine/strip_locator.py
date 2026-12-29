"""Locate a strip of equally spaced roulette results using glyph geometry."""
import cv2
import numpy as np

def rows(f):
    h,w=f.shape[:2]
    opts=[]
    for y0,y1 in [(0,int(h*.27)),(int(h*.61),h)]:
        im=f[y0:y1]
        b,g,r=cv2.split(im)
        white=(np.minimum(np.minimum(b,g),r)>151)
        red=(r>112)&(b<.62*r)&(g<.62*r)
        green=(g>80)&(r<.7*g)&(b<.9*g)
        mask=(red|white|green).astype('uint8')
        boxes=[]
        for c in cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]:
            x,y,a,d=cv2.boundingRect(c)
            if 6<=d<=min(29,.04*h) and .15*d<a<1.5*d and cv2.contourArea(c)>3:
                boxes.append((x,y+y0,a,d,int(red[y:y+d,x:x+a].mean()>.15)))
        if not boxes or len(boxes)>550:continue
        pts=np.array(boxes)
        centers=pts[:,1]+pts[:,3]*.5
        for y in np.unique(np.round(centers/3)*3):
            group=sorted(map(tuple,pts[abs(centers-y)<2.5]))
            if len(group)<6:continue
            cells=[]
            for x,j,a,d,color in group:
                if cells and x-cells[-1][1]<.32*d:
                    cells[-1][1]=max(cells[-1][1],x+a)
                    cells[-1][2]=max(cells[-1][2],d)
                    cells[-1][3]=max(cells[-1][3],color)
                else:cells.append([x,x+a,d,color])
            if len(cells)<6:continue
            c=np.array(cells)
            mid=c[:,:2].mean(1)
            for i in range(len(mid)-5):
                pitch=(mid[i+5]-mid[i])/5
                if not 15<pitch<w*.078 or not 1.65<pitch/np.median(c[i:i+6,2])<4.6:continue
                if abs(np.diff(mid[i:i+6])-pitch).max()>pitch*.18:continue
                end=i+6
                while end<len(mid) and abs(mid[end]-mid[end-1]-pitch)<pitch*.2:end+=1
                if not 0<c[i:end,3].sum()<end-i:continue
                if i and abs(mid[i]-mid[i-1]-pitch)<pitch*.17:continue
                step=(mid[end-1]-mid[i])/(end-1-i)
                opts.append((end-i,float(mid[i]),float(y),float(step)))
    return sorted(opts,reverse=True)[:5]
