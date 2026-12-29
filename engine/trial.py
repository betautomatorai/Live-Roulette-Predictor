"""Prospective motion-only experiment. Never uses the result to choose a forecast."""
import csv, math, sys
import numpy as np
from datetime import datetime
from calibrate import ORDER
from early import sector

def estimate(rows,reverse=False):
    start=rows[0][0]
    early=[r for r in rows if r[0]-start<=3]
    ball=[r for r in early if r[4] is not None]
    if len(ball)<20 or ball[-1][0]-start<2.25:return
    def fit(q,index):
        x=np.array([r[0]-start for r in q])
        y=np.unwrap(np.array([r[index] for r in q])*2*np.pi)/(2*np.pi)
        m,c=np.polyfit(x,y,1)
        return m,c,np.std(y-m*x-c)
    b,bc,be=fit(ball,4)
    w,wc,we=fit(early,5)
    if b*w>=0 or not 26<abs(b*60)<66 or be>.055 or we>.025:return
    # Empirical time of last visible rim detection from the initial 24 segments.
    end=np.interp(abs(b)*60,[26.8,27.5,28.5,29.5,30.5,31.5,33.2],[4,4.65,6.8,7.55,8.65,9.4,10.5])
    if abs(b*60)>33.2:
        # Smooth drag approximation, extrapolated beyond the original timing sample.
        end=10.5+np.log(abs(b*60)/33.2)*60/3.69
    # Treat the last visible pass as a proxy for impact. No bounce correction.
    ball_at_end=bc+3*b+math.copysign((end-3)*(abs(b)+27.3/60)/2,b)
    rotor=wc+w*end
    idx=round((ball_at_end-rotor)*37*(-1 if reverse else 1))%37
    return [ORDER[(idx+j)%37] for j in range(-3,4)]

def record(gate,t,done=None):
    session=getattr(getattr(sys.modules.get('__main__'),'source',None),'session',None)
    if session is None or not hasattr(session,'folder'):return
    if done is None:
        board=getattr(session.source,'board',None)
        if board and board.n==gate.n and board.forecast:
            gate.test_picks=None
            return
        picks=estimate(gate.rows,session.reverse)
        if picks:picks=sector(ORDER.index(picks[3]),getattr(session,'width',7))
        gate.test_picks=picks
        session.events.put(('prediction',dict(spin=gate.n,picks=picks,at=round(t,3),
            used=sum(r[4] is not None for r in gate.rows if r[0]-gate.rows[0][0]<=3))))
        if not picks:return
        kind='forecast'
        observed=''
        session.events.put(('note',f'Test #{gate.n} • centre {picks[(len(picks)-1)//2]} • sector '+', '.join(map(str,picks))+' • unverified'))
    else:
        picks=getattr(gate,'test_picks',None)
        gate.test_picks=None
        if not picks:return
        kind='unscored'
        observed=''
        if done[0]['status']=='settled' and len(gate.pocket) and gate.spread is not None and gate.spread<.5:
            a=np.array(gate.pocket)[:,1]
            pos=np.angle(np.exp(2j*np.pi*a).mean())*37/(2*np.pi)
            if abs(pos-round(pos))<.3:
                observed=ORDER[(round(pos)*(-1 if session.reverse else 1))%37]
                kind='optical_estimate'
    with (session.folder/'trials.csv').open('a',newline='') as f:
        log=csv.writer(f)
        if not f.tell():log.writerow(['local_time','segment','event','session_s','center','sector','optical_unconfirmed'])
        log.writerow([datetime.now().isoformat(timespec='milliseconds'),gate.n,kind,round(t,3),picks[(len(picks)-1)//2],' '.join(map(str,picks)),observed])

