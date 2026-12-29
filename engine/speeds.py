import numpy as np, cv2
def read(i):
 d=np.load('ref%d.npz'%i)
 t=d['t'];f=d['frames']
 b,g,r=cv2.split(f[:,18:27].reshape(-1,720,3).astype('f'))
 green=(g-np.maximum(b,r)).reshape(len(t),9,720)
 green=np.maximum(green-5,0).mean(1)
 zero=np.angle(green@np.exp(1j*np.arange(720)*np.pi/360))
 rotor=np.unwrap(zero)/2/np.pi
 ball=f[:,32:60,:,1]
 base=np.median(ball[::8],0).astype('uint8')
 rise=np.maximum(ball.astype('f')-base,0)
 rise[:,:,np.sin(np.arange(720)*np.pi/360)>.77]*=.5
 def locate(f):
  v=cv2.blur(f,(10,4))
  y,x=np.unravel_index(v.argmax(),v.shape)
  return (x/720,y*4+306,v[y,x])
 pos=np.array([locate(a) for a in rise])
 return t,rotor,pos,green.max(1)
if __name__=='__main__':
 for i in range(4):
  t,w,p,g=read(i)
  print('ROUND',i+1,'rotor',np.polyfit(t,w,1)[0]*60,'anchor',np.percentile(g,[0,10,90]))
  for k in range(0,len(t)-12,30):
   a,r,v=p[k:k+30].T
   idx=np.flatnonzero(v>27)
   vel=np.diff(a[idx]);vel=(vel+.5)%1-.5
   dt=np.diff(t[k:k+30][idx])
   print('%5.1f %5.2f %2d %3.0f %4.0f %4.0f'%(t[k],np.polyfit(t[k:k+30],w[k:k+30],1)[0]*60,len(idx),np.median(r[idx]) if len(idx) else 0,np.median(v),np.median(vel[dt<.12]/dt[dt<.12])*60 if (dt<.12).any() else 0))
