from speeds import read,np
import csv
from pathlib import Path
out=Path('reference')
out.mkdir(exist_ok=True)
groups=[]
rows=[]
for i in range(4):
 t,w,p,g=read(i)
 drop=[3.2,62.3,217.3,279.3][i]
 settle=[5.5,63.9,220.1,281.8][i]
 a=(p[:,0]+.5)%1-.5
 idx=np.where((abs(a)<.14)&(p[:,2]>30)&(p[:,1]>=350)&(t<drop))[0]
 times=[]
 for group in np.split(idx,np.flatnonzero(np.diff(t[idx])>.28)+1):
  if len(group)<3:continue
  slope,intercept=np.polyfit(t[group],a[group],1)
  if abs(slope)<.25 or abs(slope)>1.3:continue
  ts=-intercept/slope
  if t[group[0]]-.06<=ts<=t[group[-1]]+.06:times.append(ts)
 ball=[]
 if i==0:
  sel=(t<2.65)&(p[:,2]>32)
  val=60*np.polyfit(t[sel],np.unwrap(p[sel,0]*2*np.pi)/(2*np.pi),1)[0]
  ball.append((1.33,abs(val)))
  rows.append((1,'ball arc fit',.02,2.65,round(val,2)))
 for l,r in zip(times,times[1:]):
  speed=60/(r-l)
  rows.append((i+1,'ball full turn',round(l,3),round(r,3),round(speed*(-1 if i==2 else 1),2)))
  ball.append(((l+r)/2,speed))
 rotor=[]
 for mid in np.arange(t[0]+1.5,settle+.01,.25):
  sel=(abs(t-mid)<1.5)&(g>12)
  rpm=np.polyfit(t[sel],w[sel],1)[0]*60
  rows.append((i+1,'wheel 3s fit',round(t[sel][0],3),round(t[sel][-1],3),round(rpm,2)))
  rotor.append((mid,abs(rpm)))
 groups.append((ball,rotor,drop))
 print(i+1,round(ball[0][1],1),round(ball[-1][1],1),round(rotor[0][1],1),round(rotor[-1][1],1))
with (out/'rpm.csv').open('w',newline='') as f:
 writer=csv.writer(f)
 writer.writerow(['round','measurement','start_seconds','end_seconds','rpm_clockwise_positive'])
 writer.writerows(rows)
html="""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>WheelLab • Red Door Roulette</title>
<style>body{background:#101922;color:#ecf5fa;font:16px/1.5 system-ui;margin:4% auto;width:92%;max-width:940px}h1{font-size:clamp(24px,4vw,44px);line-height:1.1}p{color:#bfd0da}strong{color:#62e1c1}table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #375162;text-align:left;padding:10px 4px}svg{background:#182735;width:100%;border-radius:10px}text{fill:#cbdae1;font:14px system-ui}a{color:#62e1c1} @media(max-width:600px){table{font-size:11px}}</style>
<strong>WHEEL LAB &nbsp; / &nbsp; RED DOOR ROULETTE &nbsp; • &nbsp; 24 DEC 2026</strong>
<h1>The wheel changed speed. The ball slowed to a similar pace.</h1>
<p>Four overhead sequences in the reference video. The first begins mid-spin. The others show a moving ball when the camera switches. All speeds below are magnitudes in revolutions per minute.</p>
<table><tr><th>Round</th><th>Overhead starts</th><th>Wheel RPM¹</th><th>Ball RPM²</th><th>Leaves outer area³</th><th>Settled³</th></tr>"""
for i,(b,r,d) in enumerate(groups):
 html+=f'<tr><td>{i+1}</td><td>{["0:00","0:44.3","3:17.6","4:20.2"][i]}</td><td>{["CW","CCW"][i%2]} {r[0][1]:.1f} → {r[-1][1]:.1f}</td><td>'+('late only ' if not i else f'{b[0][1]:.1f} → ')+f'{b[-1][1]:.1f}</td><td>{["0:03.2","1:02.3","3:37.3","4:39.3"][i]}</td><td>{["0:05.5","1:03.9","3:40.1","4:41.8"][i]}</td></tr>'
html+='</table><p>¹ Green-zero angle fitted over three seconds at the start and around settlement. CW means clockwise. The ball moved the opposite way. ² First and last measured full turn in the overhead shot, except round 1, which uses an angular fit. ³ Approximate video times. Departure marks the final inward pass through the deflector area. Settlement means the ball moves with a pocket.</p>'
colors=['#d5b7ff','#48e0ba','#ffbc62','#76bcff']
html+=' '.join(f'<b style="color:{c}">● Round {i+1} &nbsp;</b>' for i,c in enumerate(colors))
for col,title,lo,hi in [(0,'Ball speed',20,55),(1,'Wheel speed',8,15)]:
 html+=f'<h2>{title}</h2><svg viewBox="0 0 900 280">'
 X=lambda t:60+(t+20)*34
 Y=lambda s:225-195*(s-lo)/(hi-lo)
 for val in range(lo,hi+1,5 if not col else 1):
  html+=f'<path stroke="#344858" d="M60 {Y(val)}H860"/><text x="20" y="{Y(val)+5}">{val}</text>'
 for dt in range(-20,4,4):
  html+=f'<text x="{X(dt)-8}" y="248">{dt}</text>'
 html+='<text x="60" y="270">Seconds relative to the final inward pass (0)</text>'
 for i,group in enumerate(groups):
  pts=[(X(t-group[2]),Y(s),t,s) for t,s in group[col]]
  html+=f'<polyline stroke="{colors[i]}" stroke-width="3" fill="none" points="'+ ' '.join(f'{x:.1f},{y:.1f}' for x,y,t,s in pts)+'"/>'
  for x,y,t,s in pts:
   html+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{4 if not col else 2}" fill="{colors[i]}"><title>Round {i+1} · {t:.2f} s · {s:.2f} RPM</title></circle>'
 html+='</svg>'
html+='<p>Source sampled every other recorded frame using playback timestamps. Full ball turns use successive passes on the right side of the wheel. Hover over a point for its time and speed. Repeated video frames, projection and occlusion limit precision. The recording cannot establish exact launch speeds, electronic control logic or long-term consistency.</p><a href="rpm.csv">Open measurement data</a>'
(out/'report.html').write_text(html,encoding='utf8')
