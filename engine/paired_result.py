"""Recover delayed verified results without changing original predictions or scores."""
import csv
from review_scores import records as original

def records(path):
    rows=original(path)
    if path.name!='prior-results.csv':return rows
    recovered=original(path.parent/'prior-recovered.csv')
    if not recovered:return rows
    used={r['at'] for r in rows}
    rows.extend(r for r in recovered if r['at'] not in used)
    return sorted(rows,key=lambda r:float(r['at']))

def recover(folder,now):
    scores=original(folder/'scores.csv')
    by_spin={s['spin']:i for i,s in enumerate(scores)}
    used={r['at'] for r in original(folder/'prior-results.csv')}
    pending=[p for p in original(folder/'prior.csv') if p['at'] not in used and now-float(p['at'])>42]
    strip=folder/'verified-strip.csv'
    if not strip.exists():return []
    with strip.open(newline='') as stream:
        lines={r[0]:r[1:3] for r in csv.reader(stream) if len(r)>=3}
    result=[]
    for p in pending:
        i=by_spin.get(p['after'])
        if i is None or i+1>=len(scores):continue
        r=scores[i+1]
        if not r['banner_s'] or not r['locked_s'] or r['result_source']!='history':continue
        if r['conflict']!='False' or not r['banner'] or scores[i]['banner']!=p['previous']:continue
        at=float(p['at'])
        if not at<float(r['locked_s'])<float(r['banner_s'])<at+42:continue
        if lines.get(r['banner_s'])!=[r['banner'],p['previous']]:continue
        actual=r['banner']
        verdict='exact' if actual==p['centre'] else 'sector' if actual in p['picks'].split() else 'miss'
        result.append(dict(at=p['at'],spin=r['spin'],centre=p['centre'],actual=actual,
                           verdict=verdict,motion_verdict=r['verdict']))
    target=folder/'prior-recovered.csv'
    if result or target.exists():
        temp=target.with_suffix('.tmp')
        with temp.open('w',newline='') as stream:
            w=csv.DictWriter(stream,fieldnames='at spin centre actual verdict motion_verdict'.split())
            w.writeheader()
            w.writerows(result)
        temp.replace(target)
    return result
