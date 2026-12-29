"""Research only. Recompute at lock or at the start of each occupied IST minute."""
from panchang_study import *
from collections import Counter
from functools import lru_cache
from statistics import median
import numpy as np

@lru_cache(None)
def solar(day):
    base=datetime.combine(day,datetime.min.time(),tzinfo=IST)
    def event(flag):
        code,t=sw.rise_trans(jd(base),sw.SUN,flag|sw.BIT_HINDU_RISING,POS,0,15,sw.FLG_MOSEPH)
        assert code==0
        return base+timedelta(days=t[0]-jd(base))
    return event(sw.CALC_RISE),event(sw.CALC_SET)

def context(t):
    d=t.date()
    if t<solar(d)[0]:d-=DAY
    rise,setting=solar(d)
    if t<setting:h=12*((t-rise)/(setting-rise))
    else:h=12+12*((t-setting)/(solar(d+DAY)[0]-setting))
    planet=HORA[([6,2,5,1,4,0,3][d.weekday()]+int(h))%7]
    sw.set_sid_mode(sw.SIDM_LAHIRI)
    asc=sw.houses_ex(jd(t),POS[1],POS[0],b'W',sw.FLG_SIDEREAL)[1][0]
    return planet,h%1,asc,(t.hour*60+t.minute+t.second/60)/4

def run(rows,minute):
    def when(r):
        t=datetime.fromisoformat(r['lockIST'])
        return t.replace(second=0,microsecond=0) if minute else t
    times=[when(r) for r in rows]
    tags=[context(t) for t in times]
    h,progress,lagna,clock=[np.asarray(q) for q in zip(*tags)]
    order=[ORDER[j%37] for j in sorted(range(-18,19),key=lambda j:(abs(j),j))]
    membership=np.array([[int(r['actual']) in pockets(p,15) for p in order] for r in rows],dtype=float)
    end=np.array([datetime.fromisoformat(r['resultIST']).timestamp() if r['reviewed']=='0' else np.inf for r in rows])
    output=[]
    for i,(r,t) in enumerate(zip(rows,times)):
        ok=end[:i]<t.timestamp()
        assert all(x<t.timestamp() for x in end[:i][ok])
        def angular(a):
            return np.maximum(0,1-np.abs((a[:i]-a[i]+180)%360-180)/15)
        same=(h[:i]==h[i]).astype(float)
        methods={'history':np.zeros(i),'onlyHora':same-1,'hora':same,'horaProgress':same*np.maximum(0,1-np.abs(progress[:i]-progress[i])/.1),
                 'lagna':angular(lagna),'clock':angular(clock)}
        result=dict(session=r['session'],spin=r['spin'],lockIST=r['lockIST'],forecastIST=t.isoformat(),
            training=int(ok.sum()),hora=h[i],horaPercent=round(progress[i]*100,3),lagnaDegrees=round(lagna[i],5),actual=r['actual'])
        result['sameHoraSamples']=int(same[ok].sum())
        for name,w in methods.items():
            totals=((1+w)*ok)@membership[:i]
            pick=order[int(np.round(totals,9).argmax())]
            result[name+'Center']=pick
            if not minute and name=='history':assert pick==int(r['history'])
            for n in [12,15]:
                result[name+str(n)]=int(int(r['actual']) in pockets(pick,n))
        output.append(result)
    return output

def summarize(data,mode):
    for name in ('history','onlyHora','hora','horaProgress','lagna','clock'):
        for w in ('15','12'):
            run=peak=fail=windows=n=changes=helped=hurt=hits=different=0
            last=None
            for r in data:
                if not last or r['session']!=last['session']:n=run=0
                else:changes+=r[name+'Center']!=last[name+'Center']
                last=r;n+=1;windows+=n>=7
                hit=r[name+w];hits+=hit
                run=0 if hit else run+1;peak=max(peak,run);fail+=run>=7
                helped+=hit>r['history'+w];hurt+=hit<r['history'+w]
                different+=r[name+'Center']!=r['historyCenter']
            yield dict(mode=mode,model=name,width=w,n=len(data),hits=hits,percent=round(100*hits/len(data),2),peak=peak,
                       failed=fail,windows=windows,changes=changes,different=different,helped=helped,hurt=hurt)

if __name__=='__main__':
    rows=read(DEST/'rounds.csv')
    assert len(rows)==819
    report=[]
    for minute in (False,True):
        q=run(rows,minute)
        name='minute' if minute else 'round'
        write(DEST/('hora-'+name+'.csv'),q)
        report+=list(summarize(q,name))
        report+=list(summarize(q[-250:],name+'-last'))
        if minute:
            unique={r['forecastIST']:r for r in q}
            assert all(r['lagnaCenter']==unique[r['forecastIST']]['lagnaCenter'] and r['horaCenter']==unique[r['forecastIST']]['horaCenter'] for r in q)
            print('distinct minutes',len(unique))
            print('lagna movement',median((context(datetime.fromisoformat(t)+timedelta(minutes=1))[2]-x['lagnaDegrees'])%360 for t,x in unique.items()))
    write(DEST/'hora-summary.csv',report)
    for x in report:
        if x['width']=='15' or x['mode']=='minute':print(*x.values())
