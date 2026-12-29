"""Blind numeric comparison against the same previous-spin lock."""
import csv, json, queue, re, shutil, subprocess, tempfile, threading, time
from pathlib import Path
from calibrate import ORDER
from engine_reload import load
inputs=load("astra_inputs")
blend_trial=load("blend_trial")
density_trial=load("sector_density")
from paired_result import records

MODEL='gpt-6.3-astra'

def numeric(past,width):
    def state(r):
        return [r['pocket'],r['speed'],r['start'],round(r['angle']*360,1)]
    pairs=[state(a)+[b['pocket']] for a,b in zip(past,past[1:]) if 20<b['at']-a['at']<58]
    return dict(width=width,order=list(ORDER),current=state(past[-1]),pairs=pairs)

def infer(payload,timeout):
    # Historical model comparison is available for offline scoring only.
    return 'offline',None

def ask(inbox,payload,timer):
    try:answer=infer(payload,timer)
    except Exception:answer=('unavailable',None)
    inbox.put(answer)

def picks(centre,width):
    i=ORDER.index(centre)
    return [ORDER[(i+j-(width-1)//2)%37] for j in range(width)]

def start(source,d,past):
    s=source.session
    if getattr(s,'astra_job',None):return
    payload=numeric(past,len(d['picks']))
    payload.update(stage='early',countdown=d['timer'],freshRotor=bool(d.get('liveRPM')),
                   motion=None,**inputs.context(s,d['at']))
    inputs.audit(s,d['at'],payload)
    q=queue.Queue()
    info=dict(at=d['at'],timer=d['timer'],pairs=len(payload['pairs']),width=payload['width'],
              math=d['centre'],state='waiting',model=MODEL)
    s.astra_job=(info,q,time.monotonic())
    s.astra_card=info
    source.board.send(astra=info)
    threading.Thread(target=ask,args=(q,payload,d['timer']),daemon=True).start()

def summary(folder,export=False):
    paired=[]
    results={r['at']:r for r in records(folder/'prior-results.csv')}
    total=hits=baseline=exact=base_exact=late=failed=run=peak=0
    for lock in records(folder/'astra-locks.csv'):
        if lock['state']!='locked':
            if lock['state'] in ('timeout','late'):late+=1
            else:failed+=1
            continue
        r=results.get(lock['at'])
        if not r or r['verdict'] not in ('exact','miss','sector') or not r['actual']:continue
        total+=1
        actual=int(r['actual'])
        hit=actual in picks(int(lock['centre']),int(lock['width']))
        paired.append(dict(spin=r['spin'],lock=lock['at'],pairs=lock['pairs'],width=lock['width'],
            seconds=lock['elapsed'],astra=lock['centre'],math=lock['math'],actual=actual,
            astra_result='exact' if actual==int(lock['centre']) else 'sector' if hit else 'miss',
            math_result=r['verdict']))
        hits+=hit
        exact+=actual==int(lock['centre'])
        baseline+=r['verdict']!='miss'
        base_exact+=r['verdict']=='exact'
        run=0 if hit else run+1
        peak=max(peak,run)
    if paired and export:
        import io
        stream=io.StringIO()
        writer=csv.DictWriter(stream,fieldnames=paired[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(paired)
        path=folder/'astra-comparison.csv'
        try:
            if not path.exists() or path.read_text()!=stream.getvalue():
                temp=path.with_suffix('.tmp')
                temp.write_text(stream.getvalue())
                temp.replace(path)
        except OSError:pass
    return dict(total=total,hits=hits,baseline=baseline,exact=exact,baseExact=base_exact,
                late=late,failed=failed,run=run,peak=peak)

def poll(source,t):
    s=source.session
    job=getattr(s,'astra_job',None)
    if job:
        info,q,began=job
        elapsed=max(time.monotonic()-began,t-info['at'])
        if not q.empty() or elapsed>=info['timer']-1:
            state,centre=q.get_nowait() if not q.empty() else ('timeout',None)
            pending=getattr(s,'prior',None) or {}
            if state=='ready':
                state='locked' if (elapsed<info['timer']-1 and pending.get('at')==info['at']
                         and 'verdict' not in pending and (source.board.n is None or source.board.number is None)) else 'late'
            if state!='locked':centre=None
            info.update(state=state,centre=centre,elapsed=round(elapsed,3))
            s.astra_job=None
            with (s.folder/'astra-locks.csv').open('a',newline='') as out:
                writer=csv.DictWriter(out,fieldnames=info)
                if not out.tell():writer.writeheader()
                writer.writerow(info)
            if centre is not None:info['picks']=picks(centre,info['width'])
            s.astra_push=0
            if centre is not None:
                try:info['density']=density_trial.lock(s,info)
                except Exception as err:source.board.send(note='Density trial unavailable: '+type(err).__name__)
                try:info['blend']=blend_trial.lock(s.folder,info)
                except (ValueError,OSError,KeyError):source.board.send(note='Blend log unavailable')
    if t<getattr(s,'astra_push',0):return
    s.astra_push=t+1
    card=getattr(s,'astra_card',None)
    if not card:return
    p=getattr(s,'prior',None)
    if card['state']=='locked' and p and card['at']==p['at'] and 'verdict' in p:
        a=p.get('actual')
        card['actual']=a
        card['result']='unverified' if a is None else 'exact' if a==card['centre'] else 'sector' if a in card['picks'] else 'miss'
    totals=summary(s.folder,True)
    source.board.send(astra=card,paired=totals)
    if getattr(s,'blend_total',None)!=totals['total']:
        blend_trial.evaluate(s.folder)
        s.blend_total=totals['total']


def start_live(source,data,record,drag,brake):
    s=source.session
    at=data['at']
    if not (s.folder/'astra-enabled').exists() or getattr(s,'live_job',None):return
    if at-getattr(s,'last_live_at',-100)<24:return
    if source.board.n is not None and source.board.number is not None:return
    motion=inputs.motion(data,record,drag,brake)
    payload=dict(stage='live',width=record['width'],order=list(ORDER),motion=motion,
                 **inputs.context(s,at,motion))
    prior=getattr(s,'prior',None)
    if prior and 0<=at-prior['at']<24 and 'verdict' not in prior and prior['at']>=getattr(s,'shift_start',0):
        payload['previous']={k:prior.get(k) for k in ('previous','rpm','end_angle','liveRPM')}
    inputs.audit(s,at,payload)
    q=queue.Queue()
    info=dict(at=at,width=record['width'],timer=record['countdown'],model=MODEL,state='waiting')
    s.last_live_at=at
    s.live_job=(info,q,time.monotonic())
    s.live_card=info
    threading.Thread(target=ask,args=(q,payload,12),daemon=True).start()
    source.board.send(astraLive=info)

def poll_live(source,t):
    s=source.session
    job=getattr(s,'live_job',None)
    if not job:return
    info,q,began=job
    elapsed=max(t-info['at'],time.monotonic()-began)
    if q.empty() and elapsed<12:return
    state,centre=q.get_nowait() if not q.empty() else ('timeout',None)
    s.live_job=None
    if state=='ready':
        known=source.board.n is not None and source.board.number is not None
        if known or elapsed>=12 or any(r['locked_s']==str(info['at']) for r in records(s.folder/'scores.csv')):
            state='late'
        elif info['timer'] and elapsed<info['timer']-1:state='on_time'
        else:state='research'
    if state not in ('on_time','research'):centre=None
    info.update(state=state,centre=centre,elapsed=round(elapsed,3),received=round(info['at']+elapsed,3))
    with (s.folder/'astra-live.csv').open('a',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=info)
        if not out.tell():writer.writeheader()
        writer.writerow(info)
    if centre is not None:info['picks']=picks(centre,info['width'])
    source.board.send(astraLive=info)
