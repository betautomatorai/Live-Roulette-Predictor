import cv2
from calibrate import ORDER

def digits(reader,patch):
    peak=patch.max(2)
    if peak.max()<95:return
    masks=[]
    for frac in (.42,.52,.62):
        mask=(peak>max(72,frac*float(peak.max()))).astype('uint8')*255
        x,y,w,h=cv2.boundingRect(mask)
        if not 6<=h<=16 or w<2 or w>21:continue
        parts=[mask]
        if w/h>0.89:
            k=x+w//2
            split=min(range(k-1,k+2),key=lambda j:(int(mask[:,j].sum()),abs(j-k)))
            parts=[mask[:,:split],mask[:,split:]]
        if any(cv2.boundingRect(v)[3]<.68*h for v in parts):continue
        d=[reader.digit(v) for v in parts]
        if min(q[1] for q in d)<.76 or min(q[2] for q in d)<.009:continue
        n=int(''.join(str(q[0]) for q in d))
        if n>36 or (len(d)>1 and n<10):continue
        b,g,r=patch[mask!=0].mean(0)
        if (0 if g>1.35*r else 1 if r>1.4*g else 2)!=(0 if n==0 else 1 if ORDER.index(n)%2 else 2):continue
        masks.append(n)
    if masks and masks.count(masks[0])>=2:return masks[0]
    if len(masks)==3 and masks[1]==masks[2]:return masks[1]
