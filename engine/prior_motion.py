"""Before new ball motion, compare previous-spin geometry with earlier rounds."""
import math,csv
from pathlib import Path
from calibrate import ORDER
from early import sector
from rpm_review import readings,adjusted

from paired_result import records
from continuation import previous
from engine_reload import load
astra=load('astra_trial')
dealer_update=load("dealer").update

def examples(folder):
    spins={r['spin']:r for r in records(folder/'spins.csv')}
    out=[]
    for row in records(folder/'scores.csv'):
        r=spins.get(row.get('spin'))
        if not r or not r.get('zero_final_deg') or not r.get('wheel_last_valid_rpm'):continue
        if row.get('result_source')!='history' or row.get('conflict')!='False' or not row.get('banner'):continue
        pocket=int(row['banner'])
        out.append(dict(spin=int(row['spin']),pocket=pocket,begin=float(r['start_s']),at=float(r['end_s']),
            speed=float(r['wheel_last_valid_rpm']),start=float(r['wheel_early'] or r['wheel_last_valid_rpm']),
            angle=(float(r['zero_final_deg'])/360+ORDER.index(pocket)/37)%1))
    return out

def predict(past,width):
    if not past:return
    prev=past[-1]
    candidates=[]
    for a,b in zip(past,past[1:]):
        if not 20<b['at']-a['at']<58:continue
        direction=1 if a['speed']>0 else -1
        shift=(ORDER.index(b['pocket'])-ORDER.index(a['pocket']))*direction
        distance=abs(abs(a['speed'])-abs(prev['speed']))/2
        distance+=abs((abs(a['start'])-abs(a['speed']))-(abs(prev['start'])-abs(prev['speed'])))/3
        distance+=2*abs((a['angle']-prev['angle']+.5)%1-.5)
        if a['speed']*prev['speed']<0:distance+=.75
        candidates.append((shift,1/(1+distance)**2))
    if len(candidates)<5:return
    # Estimate an offset from the previous pocket. Use the opposite rotation
    # convention for mirrored examples. The new ball's path isn't known yet.
    def weight(i):
        return sum(w*math.exp(-.5*(((s-i+18)%37-18)/3)**2) for s,w in candidates)
    offset=max(range(37),key=weight)
    index=(ORDER.index(prev['pocket'])+(1 if prev['speed']>0 else -1)*offset)%37
    return dict(previous=prev['pocket'],rpm=prev['speed'],end_angle=round(360*prev['angle'],1),
                training=len(candidates),centre=ORDER[index],picks=sector(index,width))

def score(d,actual):
    return 'exact' if actual==d['centre'] else 'sector' if actual in d['picks'] else 'miss'

def append(path,d):
    with path.open('a',newline='') as f:
        out=csv.DictWriter(f,fieldnames=d)
        if not f.tell():out.writeheader()
        out.writerow(d)

def streak(rows):
    current=longest=verified=0
    for row in rows:
        verdict=row.get('verdict')
        if verdict not in ('miss','sector','exact'):continue
        verified+=1
        current=current+1 if verdict=='miss' else 0
        longest=max(current,longest)
    return dict(current=current,longest=longest,verified=verified)

def refresh_streaks(source,t):
    s=source.session
    if t<getattr(s,'streak_check',0):return
    s.streak_check=t+.5
    paths=[s.folder/'scores.csv',s.folder/'prior-results.csv',s.folder/'score-review.csv',s.folder/'prior-recovered.csv']
    key=tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in paths)
    if key!=getattr(s,'streak_key',None):
        motion=records(paths[0])
        prior=records(paths[1])
        s.streaks=dict(motion=streak(motion),prior=streak(prior))
        for name,rows in [('motion',motion),('prior',prior)]:
            s.streaks[name]['hits']=sum(r['verdict'] in ('exact','sector') for r in rows)
        if paths[2].exists():
            source.board.counts={k:sum(r['verdict']==k for r in motion) for k in source.board.counts}
            source.board.send(counts=source.board.counts.copy())
        s.streak_key=key
        s.streak_push=0
    if t>=getattr(s,'streak_push',0):
        data=dict(streaks=s.streaks)
        if getattr(s,'prior',None):data['prior']=s.prior
        source.board.send(**data)
        s.streak_push=t+2

def training_rows(s):
    since=getattr(s,'shift_start',0)
    past=[p for p in examples(s.folder) if p['begin']>=since]
    older,offset=previous(s.folder)
    if older and not since:
        # Negative ids avoid locking historical RPM against a new spin with the same id.
        earlier=[dict(r,spin=-r['spin'],at=r['at']-offset,begin=r['begin']-offset)
                 for r in examples(older) if r['at']<offset-60]
        past=earlier+past
    return past

def show_progress(source,t):
    s=source.session
    if not (s.folder/'astra-enabled').exists():return
    if getattr(s,'astra_job',None):return
    past=training_rows(s)
    pairs=sum(20<b['at']-a['at']<58 for a,b in zip(past,past[1:]))
    card=getattr(s,'astra_card',None)
    if card and card['at']>=getattr(s,'shift_start',0) and t-card['at']<48:return
    reason='Need verified results' if pairs<5 else 'Waiting for countdown'
    if pairs<5 and past and t-past[-1]['at']>=58:
        reason='Gap too long · need a new pair'
    if pairs<5 and len(past)>1 and past[-1]['at']-past[-2]['at']>=58 and t-past[-1]['at']<58:
        reason='Waiting for next verified result'
    if pairs>=5 and (not past or t-past[-1]['at']>22):reason='Waiting for verified spin'
    source.board.send(astraProgress=dict(pairs=pairs,reason=reason))

def update(source,t,tick):
    s=source.session
    try:dealer_update(source,t)
    except OSError as err:
        s.dealer_poll=t+30
        source.board.send(note='Dealer input unavailable: '+str(err))
    if getattr(s,'live_job',None):
        try:astra.poll_live(source,t)
        except Exception as err:source.board.send(note='Astra Live response error '+type(err).__name__)
    if getattr(s,'astra_job',None) or t>=getattr(s,'astra_push',0):
        try:
            astra.poll(source,t)
            show_progress(source,t)
        except Exception as err:
            s.astra_push=t+5
            source.board.send(note='Astra comparison paused: '+type(err).__name__)
    refresh_streaks(source,t)
    if t<getattr(s,'prior_check',0) and tick is None:return
    s.prior_check=t+.5
    pending=getattr(s,'prior',None)
    if pending and 'verdict' not in pending:
        latest=records(s.folder/'scores.csv')
        if latest and int(latest[-1]['spin'])>pending['after']:
            r=latest[-1]
            actual=int(r['banner']) if r['banner'] and r['conflict']=='False' and r['result_source'] in ('history','banner') and 0<float(r['banner_s'])-pending['at']<42 else None
            pending['verdict']=score(pending,actual) if actual is not None else 'unverified'
            pending['actual']=actual
            append(s.folder/'prior-results.csv',dict(at=pending['at'],spin=r['spin'],centre=pending['centre'],actual=actual,verdict=pending['verdict'],motion_verdict=r['verdict']))
            source.board.send(prior=pending)
        elif t-pending['at']>42:
            pending['verdict']='unverified'
            source.board.send(prior=pending)
    if tick is None or not 10<=tick<=22 or not s.history:return
    if pending and (t-pending['at']<24 or 'verdict' not in pending):return
    past=training_rows(s)
    if not past or not 1<t-past[-1]['at']<22:return
    latest=records(s.folder/'scores.csv')[-1]
    if past[-1]['spin']!=int(latest['spin']):return
    width=getattr(s,'width',7)
    original=predict(past,width)
    if not original:return
    updated,rpm=adjusted(past,records(s.folder/'prior.csv'),readings(s.folder),t)
    d=predict(updated,width) if rpm is not None else original
    append(s.folder/'rpm-locks.csv',dict(at=round(t,3),previous_rpm=past[-1]['speed'],live_rpm=rpm,
        original_centre=original['centre'],original_sector=' '.join(map(str,original['picks'])),
        selected=d['centre'],source='live' if rpm is not None else 'previous'))
    d.update(at=round(t,3),timer=tick,after=past[-1]['spin'])
    append(s.folder/'prior.csv',dict(d,picks=' '.join(map(str,d['picks']))))
    d['shift']=getattr(s,'shift',0)
    d['liveRPM']=rpm is not None
    s.prior=d
    source.board.send(prior=d)
    if (s.folder/'astra-enabled').exists():
        try:astra.start(source,d,updated if rpm is not None else past)
        except Exception as err:
            source.board.send(note='Astra request failed: '+type(err).__name__)

