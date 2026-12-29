"""Exploratory time labels for Margazhi 10-11 only. No live model changes."""
from panchang_study import *
import numpy as np
SIGNS='Mesha Rishabha Mithuna Kataka Simha Kanni Thula Vrischika Dhanusu Makara Kumbha Meena'.split()
def points(when):
    t=when.astimezone(IST)
    day=t.date()
    if t<sun(day)[0]:day-=DAY
    date=(day-datetime(2026,12,16).date()).days+1
    if date not in (10,11):raise ValueError('Only the verified Margazhi dates are supported')
    rise,setting=sun(day)
    night=t>=setting
    first,last=(setting,sun(day+DAY)[0]) if night else (rise,setting)
    first=first.replace(second=0,microsecond=0)
    last=last.replace(second=0,microsecond=0)
    duration=(last-first).total_seconds()/60
    lagna=math.floor(duration/12+.5)
    elapsed=(t-first).total_seconds()/60
    u=(8+math.floor(elapsed/lagna+(date-1)/30))%12
    a=t.minute//5
    degree=(t.minute%5)*6+t.second/10+t.microsecond/10000000
    # Dhanusu solar month maps to Mithuna (index 2) in the cited example.
    k=(u+2-a)%12
    return dict(tamilDay=date,half='night' if night else 'day',anchor=first.isoformat(),
         signMinutes=lagna,firstMinutes=round(lagna*(1-(date-1)/30),2),
         jamamEighth=min(8,1+int(elapsed*8/duration)),udayam=SIGNS[u],arudam=SIGNS[a],
         arudamDegree=round(degree,5),suryaVeedhi='Mithuna',kavippu=SIGNS[k],
         kavippuDegree=round(30-degree,5) if degree else 'boundary')
def run():
    rows=read(DEST/'rounds.csv')
    tags=[points(datetime.fromisoformat(r['lockIST'])) for r in rows]
    cols={k:np.array([x[k] for x in tags]) for k in ['arudam','udayam','kavippu']}
    order=[ORDER[j%37] for j in sorted(range(-18,19),key=lambda j:(abs(j),j))]
    sectors=np.array([[int(r['actual']) in pockets(c,15) for c in order] for r in rows],dtype=int)
    data=[]
    for i,r in enumerate(rows):
        ok=np.array([int(x['reviewed']=='0' and x['resultIST']<r['lockIST']) for x in rows[:i]],dtype=int)
        assert ok.sum()==int(r['training'])
        hits=[x[:i]==x[i] for x in cols.values()]
        # Same scale as the prior calendar experiment. Matching all three signs doubles weight.
        methods={'history':ok,'arudam':ok*(1+hits[0]),'threeSigns':ok*(3+sum(hits))}
        q=dict(session=r['session'],spin=r['spin'],lockIST=r['lockIST'],**tags[i],actual=r['actual'])
        for name,weights in methods.items():
            c=order[(weights@sectors[:i]).argmax()]
            if name=='history':assert c==int(r['history'])
            q[name+'Center']=c
            for w in [12,15]:q[name+str(w)]=int(int(r['actual']) in pockets(c,w))
        data.append(q)
    write(DEST/'jamakol-rounds.csv',data)
    print(data[0],data[-250])
    reports=[]
    for label,group in [('all',data),('last',data[-250:])]:
        for name in methods:
            for w in ('12','15'):
                n=peak=fail=run=changes=better=worse=total=0
                last=None
                for q in group:
                    if not last or q['session']!=last['session']:run=0
                    else:changes+=q[name+'Center']!=last[name+'Center']
                    last=q
                    hit=q[name+w];total+=hit;run=0 if hit else run+1
                    peak=max(peak,run);fail+=run>=7
                    better+=hit>q['history'+w];worse+=hit<q['history'+w]
                reports.append(dict(scope=label,model=name,width=w,calls=len(group),hits=total,pct=round(100*total/len(group),2),longestMiss=peak,failedWindows=fail,changes=changes,helped=better,hurt=worse))
                print(*reports[-1].values())
    write(DEST/'jamakol-summary.csv',reports)
if __name__=='__main__':run()

