"""Compare a pre-lock median RPM with the original previous-spin forecast."""
import csv, statistics
from pathlib import Path

def recent(samples,at,previous):
    valid=[(t,v) for t,v in samples if 0<=at-t<=1.5 and 4<abs(v)<27]
    if len(valid)<3 or at-valid[-1][0]>.6 or valid[-1][0]-valid[0][0]<.45:return
    readings=[v for t,v in valid]
    if max(readings)-min(readings)>2.5:return
    rpm=statistics.median(readings)
    if rpm*previous<=0 or abs(previous-rpm)>4:return
    return round(rpm,3)

def readings(folder):
    path=folder/'angled.csv'
    if not path.exists():return []
    with path.open(newline='') as f:
        return [(float(r['seconds']),float(r['wheel_rpm'])) for r in csv.DictReader(f) if r.get('wheel_rpm')]

def adjusted(past,prior,samples,at):
    # Only use readings up to each historical lock, never the result or subsequent RPM.
    locks={int(r['after']):float(r['at']) for r in prior if float(r['at'])<at}
    locks[past[-1]['spin']]=at
    rows=[]
    fresh=None
    for p in past:
        t=locks.get(p['spin'])
        fresh=recent(samples,t,p['speed']) if t is not None else None
        rows.append(dict(p,speed=fresh if fresh is not None else p['speed']))
    return rows,fresh

def compare(folder):
    from prior_motion import examples,records,predict,score
    prior=records(folder/'prior.csv')
    logged={r['at']:r for r in records(folder/'rpm-locks.csv')}
    past=examples(folder)
    samples=readings(folder)
    actuals={r['at']:r['actual'] for r in records(folder/'prior-results.csv') if r.get('actual') and r['verdict'] in ('exact','sector','miss')}
    rows=[]
    for row in prior:
        if row['at'] not in actuals:continue
        lock=logged.get(row['at'])
        if lock:
            if lock['source']!='live':continue
            original=dict(centre=int(lock['original_centre']),picks=list(map(int,lock['original_sector'].split())))
            selected=dict(centre=int(row['centre']),picks=list(map(int,row['picks'].split())))
            actual=int(actuals[row['at']])
            rows.append(dict(lock=row['at'],stored_rpm=lock['previous_rpm'],live_rpm=lock['live_rpm'],
                width=len(original['picks']),actual=actual,original=original['centre'],adjusted=selected['centre'],
                original_result=score(original,actual),adjusted_result=score(selected,actual),mode='live'))
            continue
        at=float(row['at'])
        older=[p for p in past if p['spin']<=int(row['after']) and p['at']<at]
        if not older or older[-1]['spin']!=int(row['after']):continue
        updated,rpm=adjusted(older,prior,samples,at)
        if rpm is None:continue
        picks=list(map(int,row['picks'].split()))
        candidate=predict(updated,len(picks))
        if not candidate:continue
        actual=int(actuals[row['at']])
        rows.append(dict(lock=at,stored_rpm=row['rpm'],live_rpm=rpm,width=len(picks),actual=actual,
                         original=row['centre'],adjusted=candidate['centre'],
                         original_result=score(dict(centre=int(row['centre']),picks=picks),actual),
                         adjusted_result=score(candidate,actual),mode='replay'))
    return rows

if __name__=='__main__':
    import sys
    folder=Path(sys.argv[1])
    rows=compare(folder)
    if rows:
        target=Path('analysis')/folder.name
        target.mkdir(parents=True,exist_ok=True)
        with (target/'rpm-comparison.csv').open('w',newline='') as out:
            writer=csv.DictWriter(out,fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    for key in ['original','adjusted']:
        print(key,len(rows),sum(r[key+'_result']!='miss' for r in rows),'including exact',sum(r[key+'_result']=='exact' for r in rows))
    print('Changed centres',sum(int(r['original'])!=r['adjusted'] for r in rows))
