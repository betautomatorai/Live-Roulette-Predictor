"""Numeric-only research views and prospective trials isolated from official scoring."""
import csv, math, json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from calibrate import ORDER
from paired_result import records
from engine_reload import load
goal180=load('goal180')
mini_sectors=load('browser_sectors')
astra_live=load('astra_trial')
launch=load("launch")
speed_model=load("speed_trial")

VALID={'sector','miss','exact'}

def write(folder,name,rows):
    if not rows:return
    target=folder/name
    tmp=target.with_suffix('.tmp')
    with tmp.open('w',newline='',encoding='utf8') as f:
        out=csv.DictWriter(f,fieldnames=rows[0])
        out.writeheader()
        out.writerows(rows)
    tmp.replace(target)

def append(file,row):
    with file.open('a',newline='') as f:
        out=csv.DictWriter(f,fieldnames=row)
        if not f.tell():out.writeheader()
        out.writerow(row)

def error(pick,actual):
    return (ORDER.index(int(actual))-ORDER.index(int(pick))+18)%37-18

def quality(e,tick):
    if not e:return 'Unknown'
    if not tick or float(tick)<2 or float(e['zero_age_s'])>.7 or float(e['span'])<.12:return 'Limited'
    return 'Strong' if float(e['span'])>=.22 and float(e['zero_age_s'])<=.3 else 'Moderate'

def stats(rows):
    current=peak=hits=exact=0
    for r in rows:
        current=current+1 if r['verdict']=='miss' else 0
        peak=max(peak,current)
        hits+=r['verdict']!='miss'
        exact+=r['verdict']=='exact'
    return dict(n=len(rows),hits=hits,exact=exact,run=current,peak=peak,
                error=round(sum(abs(x['error']) for x in rows)/len(rows),1) if rows else None)

def sample_speeds(samples):
    # Median per half-second reduces the influence of repeated frame estimates.
    bins=defaultdict(list)
    for t,v in samples:bins[int(t*2)].append((t,abs(v)))
    q=[(median(t for t,v in g),median(v for t,v in g)) for g in bins.values()]
    if len(q)<3 or q[-1][0]-q[0][0]<1:return None
    slopes=[(w-v)/(b-a) for i,(a,v) in enumerate(q) for b,w in q[i+1:] if b-a>=.7]
    return round(median(slopes),3) if slopes else None

def profiles(folder):
    # Summarize numeric traces from completed camera segments.
    grouped=defaultdict(list)
    with (folder/'samples.csv').open(newline='') as f:
        for r in csv.DictReader(f):
            if r.get('zero_turn') and r.get('spin'):
                grouped[r['spin']].append(r)
    result={}
    for spin,rows in grouped.items():
        ball=[(float(r['seconds']),float(r['ball_rpm'])) for r in rows if r['ball_rpm']]
        wheel=[(float(r['seconds']),float(r['wheel_rpm'])) for r in rows if r['wheel_rpm']]
        fixes=[r for r in rows if r['ball_rpm'] and r['ball_turn']]
        end=fixes[-1] if fixes else None
        last=ORDER[round(37*(float(end['ball_turn'])-float(end['zero_turn'])))%37] if end else None
        result[spin]=(sample_speeds(ball),sample_speeds(wheel),last)
    return result

def shifts(events):
    bounds=[(0,'Unassigned')]
    for r in events:
        event=r['event']
        if event=='reverted' and len(bounds)>1:bounds.pop()
        if event=='confirmed' and len(bounds)>1:bounds[-1]=(bounds[-1][0],r['alias'])
        if event in ('inferred','handover'):
            bounds.append((float(r['seconds']),r['alias'] or 'Anonymous'))
    return bounds

def seven_report(rows,width=12):
    eligible=[r for r in rows if r['width']==12]
    report=[]
    for model in ('Math','Astra','Limited','individual','Motion','Blend','Calibrated','Adaptive','Speed','AstraLive','LiveEarly'):
        n=run=peak=failed=hits=0
        last_failure=None
        for r in eligible:
            if r.get(model) is None:continue
            hit=(r['actual'] in r[model][:width] if model=='individual'
                 else label(r[model],r['actual'],width)!='miss')
            n+=1
            hits+=hit
            run=0 if hit else run+1
            peak=max(peak,run)
            if run>=7:
                failed+=1
                last_failure=r['spin']
        report.append(dict(model=model,width=width,scored=n,missing_on_valid_rounds=len(eligible)-n,
                           hits=hits,current_misses=run,longest_misses=peak,
                           windows=max(0,n-6),failed=failed,last_failed_spin=last_failure))
    return report

def launch_summary(comparisons):
    groups=defaultdict(list)
    for r in comparisons:
        key=(r['version'],r['width'],r['model'])
        groups[key+('all',)].append(r)
        if int(r['countdown'] or 0)>=2:groups[key+('clock_2s',)].append(r)
    out=[]
    for (version,width,model,scope),rows in groups.items():
        totals=dict(version=version,width=width,model=model,scope=scope,n=len(rows))
        for name in ('original','adjusted'):
            hits=peak=run=failed=0
            for r in rows:
                hit=int(r[name+'_hit'])
                hits+=hit
                run=0 if hit else run+1
                peak=max(run,peak)
                failed+=run>=7
            for field,value in [('hits',hits),('peak',peak),('run',run),('failed',failed)]:
                totals[name+'_'+field]=value
        totals['windows']=max(0,len(rows)-6)
        out.append(totals)
    return out

def snapshot(folder,cache=None):
    def get(name):return records(folder/(name+'.csv'))
    scores=get('scores')
    spins={r['spin']:r for r in get('spins')}
    traces=cache if cache is not None else {}
    if spins and (folder/'samples.csv').exists() and len(spins)!=traces.get('count'):
        traces['profile']=profiles(folder)
        traces['count']=len(spins)
    speed=traces.get('profile',{})
    early={r['at']:r for r in get('early')}
    ticks={r['seconds']:r['countdown'] for r in get('early-timing')}
    inward={r['spin']:r for r in get('inward')}
    windows=shifts(get('dealers'))
    trials={r['at']:r for r in get('research-locks')}
    live={r['at']:r for r in get('astra-live')}
    starts={r['at']:json.loads(r['measurement']) for r in get('launch-locks')}
    velocity={r['at']:r for r in get('speed-locks')}
    prior={r['spin']:r for r in get('prior-results')}
    astra={r['spin']:r for r in get('astra-comparison')}
    blend={r['spin']:r for r in get('blend-results')}
    density={r['at']:r for r in get('density-locks')}
    rounds=[]
    for s in scores:
        if s['verdict'] not in VALID:continue
        n=s['spin']
        t=s['locked_s']
        e=early.get(t)
        tick=ticks.get(t)
        seg=spins.get(n,{})
        start,alias=next(x for x in reversed(windows) if float(t)>=x[0])
        ba,wa,last=speed.get(n,(None,None,None))
        drop=inward.get(n)
        marker=ORDER[round(37*(float(drop['turn'])-float(drop['zero'])))%37] if drop else None
        actual=int(s['banner'])
        rpm=float(e['current_rpm']) if e else None
        method=s['method']
        model=trials.get(t,{})
        row=dict(spin=int(n),at=float(t),resultAt=float(s['banner_s']),width=len(s['sector'].split()),
            dealer=alias,shift=start,view=method,camera=seg.get('view_id') or '?',
            tilt=seg.get('apparent_tilt_deg') or '',tick=int(tick) if tick else None,
            quality=quality(e,tick),ball=rpm,wheel=float(e['wheel_rpm']) if e else None,
            ballSlope=ba,wheelSlope=wa,last=last,drop=marker,deviation=float(drop['deviation_deg']) if drop else None,
            scatter=error(marker,actual) if marker is not None else None,
            release=model.get('angle',''),actual=actual,Motion=int(s['center']),reason=model.get('choice',''))
        row['launch']=starts.get(t)
        reply=live.get(t)
        row['liveTiming']=reply['state'] if reply else ''
        if (reply and reply['state'] in ('on_time','research') and reply['centre']!=''
                and int(reply['width'])==row['width'] and row['at']<float(reply['received'])<row['resultAt']):
            row['AstraLive']=int(reply['centre'])
            if reply['state']=='on_time':row['LiveEarly']=int(reply['centre'])
        row['first']=float(e.get('first_rpm') or rpm) if e else None
        if t in velocity:row['Speed']=int(velocity[t]['Speed'])
        if n in prior and prior[n]['verdict'] in VALID and prior[n]['actual']==s['banner']:
            row['Math']=int(prior[n]['centre'])
            if n in astra:row['Astra']=int(astra[n]['astra'])
            if n in blend:row['Blend']=int(blend[n]['centre'])
            locked=density.get(prior[n]['at'])
            if locked and n in astra and int(locked['width'])==row['width']:
                row['Limited']=int(locked['centre'])
                if locked.get('individual'):
                    choices=list(map(int,locked['individual'].split()))
                    if len(choices)==len(set(choices))==row['width']:row['individual']=choices
        for name in ('Calibrated','Adaptive'):
            if model.get(name,'')!='':row[name]=int(model[name])
        rounds.append(row)
    widths={r['at']:len(r['picks'].split()) for r in get('prior')}
    for r in rounds:
        if 'Math' in r and widths.get(prior[str(r['spin'])]['at'])!=r['width']:
            for k in ['Math','Astra','Blend','Limited','individual']:r.pop(k,None)
    exported=[]
    for r in rounds:
        x=dict(r)
        x['launch']=json.dumps(r.get('launch'),separators=(',',':')) if r.get('launch') else ''
        for model in ['Motion','Math','Astra','Blend','Calibrated','Adaptive','Limited','Speed','AstraLive','LiveEarly']:
            x[model]=r.get(model)
            x[model+'Error']=error(x[model],r['actual']) if x[model] is not None else None
        x['individual']=' '.join(map(str,r.get('individual',[])))
        x['individualHit']=int(r['actual'] in r['individual']) if 'individual' in r else None
        exported.append(x)
    comparisons=[]
    for r in rounds:
        m=r['launch']
        if not m:continue
        for name,original in m['base'].items():
            adjusted=m['adjusted'][name]
            def hit(p):
                return int(r['actual'] in p if isinstance(p,list) else label(p,r['actual'],r['width'])!='miss')
            comparisons.append(dict(version=m.get('version',1),spin=r['spin'],at=r['at'],width=r['width'],model=name,
                countdown=r['tick'],view=r['view'],shift=r['shift'],hold=m['hold'],first_angle=m['angle'],
                zero_offset=m['phase'],ball=m['rpm'],rotor=m['rotor'],actual=r['actual'],
                original=original,adjusted=adjusted,original_hit=hit(original),adjusted_hit=hit(adjusted)))
    write(folder,'launch-comparison.csv',comparisons)
    write(folder,'launch-summary.csv',launch_summary(comparisons))
    write(folder,'research-rounds.csv',exported)
    write(folder,'seven-report.csv',seven_report(rounds)+seven_report(rounds,8))
    traces=[dict(at=float(x['at']),angle=float(x['angle']),hold=float(x['hold']) if x['hold'] else None,
                 rpm=float(x['rpm']),zero=x['zero_age']!='') for x in get('rim-starts')[-30:]]
    local=get('panchang-results')
    trialTotals={k:sum(int(r[k+'15Hit']) for r in local) for k in ('motion','clock','history','panchang','motionPanchang')}
    locks=get('panchang-locks')
    return dict(calendarTrial=dict(n=len(local),hits=trialTotals,latest=locks[-1] if locks else None),traces=traces,rows=rounds,excluded=len(scores)-len(rounds),session=folder.name,
                events=windows,observed=len(inward),samples=len(spins))

def status(source,t):
    s=source.session
    if t<getattr(s,'lab_check',0):return
    s.lab_check=t+.7
    try:
        if s.folder.parent==goal180.SESSIONS and t>=getattr(s,'mini_check',0):
            s.mini_check=t+2
            card=mini_sectors.trial(s.folder,t)
            if card:source.board.send(miniSectors=card)
    except Exception as exc:
        s.mini_check=t+10
        source.board.send(miniSectors={'error':type(exc).__name__})
    try:
        if s.folder.parent==goal180.SESSIONS and goal180.PLAN.exists():
            # Retire the legacy callback on an already-running worker.
            if getattr(source,'cycle',None) is not None:
                source.cycle=None
            scores=s.folder/'scores.csv'
            stamp=scores.stat().st_mtime_ns if scores.exists() else 0
            if stamp!=getattr(s,'goal_stamp',None) or t>=getattr(s,'goal_push',0):
                source.board.send(goal180=goal180.state())
                s.goal_stamp=stamp
                s.goal_push=t+5
    except Exception as exc:
        source.board.send(goal180={'error':type(exc).__name__})
    if not hasattr(s,'lab_worker'):
        s.lab_worker=ThreadPoolExecutor(max_workers=1)
        s.lab_cache={}
    future=getattr(s,'lab_future',None)
    if future is not None and future.done():
        s.lab_future=None
        try:
            s.lab_packet=future.result()
            s.lab_push=0
        except Exception as err:
            s.lab_key=None
            s.lab_check=t+8
            source.board.send(note='Research refresh delayed · '+type(err).__name__)
            return
    if not getattr(s,'lab_future',None):
        paths=[s.folder/(n+'.csv') for n in ['panchang-results','panchang-locks','astra-live','rim-starts','scores','prior-results','astra-comparison','blend-results','density-locks','dealers','score-review','prior-recovered','spins']]
        key=tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in paths)
        if key!=getattr(s,'lab_key',None):
            s.lab_key=key
            s.lab_future=s.lab_worker.submit(snapshot,s.folder,s.lab_cache)
    if hasattr(s,'lab_packet') and t>=getattr(s,'lab_push',0):
        source.board.send(research=s.lab_packet,researchLock=getattr(s,"last_research_lock",None),astraLive=getattr(s,'live_card',None))
        s.lab_push=t+10

def label(centre,actual,width):
    gap=error(centre,actual)
    return 'exact' if not gap else 'sector' if -((width-1)//2)<=gap<=width//2 else 'miss'

def rates(speeds,data):
    if not speeds:return None,None
    at=data['at']+.00051
    rotor,laps=speeds
    wheel=[(t,v) for t,v in rotor if 0<=at-t<=2.5 and v*data['wheel_rpm']>0 and abs(v-data['wheel_rpm'])<2.5]
    brake=None
    if len(wheel)>=6 and all(y[0]-x[0]<.45 for x,y in zip(wheel,wheel[1:])):
        slope=sample_speeds(wheel)
        if slope is not None and -.65<=slope<=0:brake=slope
    drag=None
    if len(laps)>=2:
        a,b=laps[-2:]
        if (a[1]==b[0] and 0<=at-b[1]<.55 and a[2]*data['current_rpm']>0
            and a[2]*b[2]>0 and b[1]>a[0]):
            k=2*math.log(abs(a[2]/b[2]))/(b[1]-a[0])
            if .015<k<.14:drag=k
    return drag,brake

def calibrate(rows,data,angle,zero,speeds=None):
    # Learn flight loss from paired early and later observations in the same view.
    ball=float(data['current_rpm'])
    wheel=float(data['wheel_rpm'])
    kind=data['kind'].lower().replace(' ','_')
    local=[r for r in rows if r['view']==kind and r['wheel'] and r['wheel']*wheel>0][-40:]
    rotor=[r['wheelSlope'] for r in local if r['wheelSlope'] is not None and -.65<=r['wheelSlope']<=0]
    loss=[-r['ballSlope']/27 for r in local if r['ballSlope'] is not None and -3.8<r['ballSlope']<-.45]
    current_drag,current_rate=rates(speeds,data)
    if (len(rotor)<5 and current_rate is None) or (len(loss)<5 and current_drag is None):return None,None,None
    drag=(sum(loss)+.0615*10)/(10+len(loss))
    rate=median(rotor) if rotor else current_rate
    if current_drag is not None:drag=.6*current_drag+.4*drag
    if current_rate is not None:rate=.5*current_rate+.5*rate
    remaining=max(.45,math.log(abs(ball)/24.5)/drag)
    travelled=ball*(1-math.exp(-drag*remaining))/(60*drag)
    change=math.copysign(1,wheel)*rate*remaining**2/120
    phase=zero+wheel*(data['zero_age_s']+remaining)/60+change
    return ORDER[round((angle+travelled-phase)*37)%37],round(drag,5),round(rate,4)

def trial(source,data,angle,zero,speeds=None):
    s=source.session
    at=data['at']
    width=len(data['picks'])
    tick=data.get('countdown')
    quality_label=quality(data,tick)
    since=getattr(s,'shift_start',0)
    rows=[r for r in getattr(s,'lab_packet',{}).get('rows',[]) if
          since<=r['at']<r['resultAt']<at and r['width']==width]
    calibrated,drag,brake=calibrate(rows,data,angle,zero,speeds)
    candidates={'Motion':data['centre']}
    prior=getattr(s,'prior',None)
    if (prior and 0<=at-prior['at']<prior['timer']-1 and prior.get('shift',0)==getattr(s,'shift',0)
        and 'verdict' not in prior and len(prior['picks'])==width):
        candidates['Math']=prior['centre']
        card=getattr(s,'astra_card',None)
        if card and card['at']==prior['at'] and card['state']=='locked' and card['at']+card['elapsed']<=at:
            candidates['Astra']=card['centre']
            if card.get('blend') is not None:candidates['Blend']=card['blend']
    # Freeze selection before the result. Require comparable historical forecasts.
    comparable=[r for r in rows if r['tick'] and r['tick']>=2 and all(k in r for k in candidates)]
    similar=[r for r in comparable if r['quality']==quality_label]
    pool=(similar if len(similar)>=20 else comparable)[-50:]
    if calibrated is not None and sum('Calibrated' in r for r in pool)>=20:
        candidates['Calibrated']=calibrated
        pool=[r for r in pool if 'Calibrated' in r]
    choice=None
    if tick and tick>=2 and len(pool)>=15 and len(candidates)>1:
        def hits(k):return sum(label(r[k],r['actual'],width)!='miss' for r in pool)
        choice=max(candidates,key=hits)
    record=dict(at=at,width=width,angle=round((angle%1)*360,2),zero=round((zero%1)*360,2),
                quality=quality_label,countdown=tick,drag=drag,rotorSlope=brake,Calibrated=calibrated,
                Adaptive=candidates.get(choice),choice=choice,training=len(pool),shift=since)
    append(s.folder/'research-locks.csv',record)
    current_drag,current_rate=rates(speeds,data)
    record.update(liveDrag=current_drag is not None,liveBrake=current_rate is not None)
    velocity=speed_model.predict(rows,data,candidates.get('Math',data['centre']),width)
    append(s.folder/'speed-locks.csv',dict(at=at,width=width,shift=since,countdown=tick,**velocity))
    record.update(velocity)
    record['view']=data['kind'].lower().replace(' ','_')
    if data.get('_start'):
        bases=dict(candidates,Speed=velocity['Speed'])
        if calibrated is not None:bases['Calibrated']=calibrated
        if choice:bases['Adaptive']=candidates[choice]
        # An existing lock may predate the first visible movement by the entire timer.
        # Include it only in the separate research comparison, never reopen the lock.
        if (prior and 0<=at-prior['at']<24 and 'verdict' not in prior
                and prior.get('shift',0)==getattr(s,'shift',0) and len(prior['picks'])==width):
            bases['Math']=prior['centre']
            card=getattr(s,'astra_card',None)
            if card and card['at']==prior['at'] and card['state']=='locked' and card['at']+card['elapsed']<=at:
                bases['Astra']=card['centre']
                if card.get('blend') is not None:bases['Blend']=card['blend']
                if card.get('density'):
                    bases.update(Limited=card['density']['centre'],individual=card['density']['individual'])
        measurement=launch.adjust(data,zero,velocity,drag,brake,bases)
        if measurement:
            measurement['view']=record['view']
            measurement['priorAt']=prior['at'] if 'Math' in bases else None
            append(s.folder/'launch-locks.csv',dict(at=at,width=width,shift=since,view=data['kind'],
                   countdown=tick,measurement=json.dumps(measurement,separators=(',',':'),allow_nan=False)))
            record['launch']=measurement
    try:astra_live.start_live(source,data,record,current_drag,current_rate)
    except Exception as err:source.board.send(note='Astra Live input error '+type(err).__name__)
    s.last_research_lock=record
    source.board.send(researchLock=record)
    append(s.folder/'research-rates.csv',dict(at=at,observed_drag=current_drag,observed_brake=current_rate,
            used_drag=drag,used_brake=brake))

