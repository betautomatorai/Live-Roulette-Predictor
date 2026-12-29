"""Replay a decaying ball from one measured lap. Preserve original lock and width."""
import math
from pathlib import Path
from calibrate import ORDER
from research import label,records,write,VALID

def estimate(rpm,rotor,span,delay,k=.0615):
    # A lap measures the mean of an exponential, not the instantaneous velocity.
    end=rpm*k*span/math.expm1(k*span)
    lock=end*math.exp(-k*delay)
    def remaining(speed):
        t=max(.45,math.log(abs(speed)/24.5)/k)
        return (speed*(-math.expm1(-k*t))/k-rotor*t)/60
    delta=(end*(-math.expm1(-k*delay))/k-rpm*delay)/60+remaining(lock)-remaining(rpm)
    return lock,delta

def replay(folder):
    def get(n):return records(folder/(n+'.csv'))
    early={r['at']:r for r in get('early')}
    locks={r['at']:r for r in get('research-locks')}
    out=[]
    for r in get('scores'):
        if r['verdict'] not in VALID or r['conflict']!='False' or len(r['sector'].split())!=12:continue
        e=early.get(r['locked_s'])
        if not e or e['kind']!='Rear lap' or e['centre']!=r['center']:continue
        rpm=float(e['current_rpm'])
        wheel=float(e['wheel_rpm'])
        span=float(e['span'])
        lock=locks.get(e['at'])
        delay=0
        if lock:
            delta=(float(lock['angle'])/360+math.asin(.58/1.47)/(2*math.pi)+.5)%1-.5
            delay=max(0,delta*60/rpm)
            if delay>.451:continue
        speed,delta=estimate(rpm,wheel,span,delay)
        old=int(r['center'])
        actual=int(r['banner'])
        idx=ORDER.index(old)
        if lock:
            t=max(.45,math.log(abs(rpm)/24.5)/.0615)
            phase=(float(lock['angle'])-float(lock['zero']))/360+(rpm*(-math.expm1(-.0615*t))/.0615-wheel*(float(e['zero_age_s'])+t))/60
            if ORDER[round(phase*37)%37]!=old:continue
            idx=phase*37
        new=ORDER[round(idx+delta*37)%37]
        out.append(dict(spin=r['spin'],at=e['at'],geometry=int(bool(lock)),mean=rpm,estimated=round(speed,2),
            old=old,new=new,actual=actual,old_hit=int(label(old,actual,12)!='miss'),new_hit=int(label(new,actual,12)!='miss')))
    return out

if __name__=='__main__':
    import sys
    for session in sys.argv[1:]:
        rows=replay(Path('sessions')/session)
        if not rows:continue
        path=Path('analysis')/session
        path.mkdir(exist_ok=True,parents=True)
        write(path,'lap-review.csv',rows)
        for g in (0,1):
            q=[r for r in rows if r['geometry']==g]
            print(session,'geometry',g,len(q),sum(r['old_hit'] for r in q),sum(r['new_hit'] for r in q))

