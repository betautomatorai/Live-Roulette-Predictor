"""Descriptive scans of the browser's deduplicated table history."""
from collections import Counter
from functools import lru_cache
import csv
from calibrate import ORDER

def best(counts):
    # Every legal selection has a gap among its first five positions.
    # Cut the circle there and solve the remaining line with a gap between runs.
    options=[]
    for gap in range(5):
        wheel=tuple(ORDER[(i+gap+1)%37] for i in range(36))
        @lru_cache(None)
        def solve(i,left):
            if left==0:return (0,0,())
            if 36-i<left or left==1:return (-9999,0,())
            answer=solve(i+1,left)
            for length in range(2,min(left,4)+1):
                group=wheel[i:i+length]
                score,neg,groups=solve(i+length+1,left-length)
                answer=max(answer,(score+sum(counts[x] for x in group),neg-1,(group,)+groups))
            return answer
        options.append(solve(0,12))
    return max(options)[2]

def scan(folder):
    file=folder/'live-grid-results.csv'
    if not file.exists():return None
    with file.open(newline='') as f:raw=list(csv.DictReader(f))
    if not raw:return None
    rows={int(r['newestRank']):int(r['number']) for r in raw}
    assert len(rows)==len(raw) and set(rows.values())<=set(ORDER)
    counts=Counter(rows.values())
    groups=best(counts)
    ring=list(ORDER)*2
    def total(group):return sum(counts[x] for x in group)
    single=max((ring[i:i+12] for i in range(37)),key=total)
    return dict(n=len(rows),span=max(rows),newest=min(rows),hits=sum(map(total,groups)),
                groups=[dict(picks=list(g),hits=total(g)) for g in groups],
                single=single,singleHits=total(single),stamp=file.stat().st_mtime)

import json
import time

def trial(folder,t):
    # Keep a frozen browser seed, then append each later settled outcome once.
    # Never count a scrolled, unaligned history page as new spins.
    path=folder/'mini-sectors.json'
    source=folder/'scores.csv'
    if not source.exists():return
    with source.open(newline='') as f:
        scores=list(csv.DictReader(f))
    if path.exists():
        data=json.loads(path.read_text())
    else:
        grid=folder/'live-grid-results.csv'
        if not grid.exists():return
        with grid.open(newline='') as f:
            seed=list(csv.DictReader(f))
        if len(seed)<12:return
        data=dict(seed=[int(r['number']) for r in reversed(seed)],last=max([int(r['spin']) for r in scores]+[0]),
                  span=max(int(r['newestRank']) for r in seed),rounds=[],skipped=0)
    def select():
        values=(data['seed']+[x['actual'] for x in data['rounds']])[-500:]
        counts=Counter(values)
        groups=best(counts)
        data.update(groups=[dict(picks=list(g),hits=sum(counts[v] for v in g)) for g in groups],
                    n=len(values),locked=time.time(),lockedAt=t)
    if 'groups' not in data:select()
    changed=not path.exists()
    for r in scores:
        spin=int(r['spin'])
        if spin<=data['last']:continue
        data['last']=spin
        changed=True
        if r['conflict']!='False' or not r['banner'].isdigit() or not r['banner_s'] or float(r['banner_s'])<=data['lockedAt']:
            data['skipped']+=1
            continue
        actual=int(r['banner'])
        picks=[v for g in data['groups'] for v in g['picks']]
        data['rounds'].append(dict(spin=spin,locked=data['locked'],picks=picks,
                                   groups=[g['picks'] for g in data['groups']],actual=actual,hit=int(actual in picks)))
        select()
    if changed:
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(data))
        tmp.replace(path)
    run=peak=hits=0
    for r in data['rounds']:
        hits+=r['hit']
        run=0 if r['hit'] else run+1
        peak=max(peak,run)
    return dict(groups=data['groups'],n=data['n'],seen=sum(g['hits'] for g in data['groups']),
                total=len(data['rounds']),hits=hits,run=run,peak=peak,skipped=data['skipped'],
                latest=data['last'],result=data['rounds'][-1] if data['rounds'] else None,
                last=data['rounds'][-1]['actual'] if data['rounds'] else None)
