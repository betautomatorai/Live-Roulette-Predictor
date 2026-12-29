"""Offline fixed clockwise mapping. Pocket zero's centre is at zero degrees."""
from jamakol_replay import SIGNS
from panchang_study import ORDER, DEST, read, write, pockets
from math import floor

def nearest(angle):
    return ORDER[floor(angle*37/360 + 0.5)%37]

def run():
    assert len(set(ORDER)) == len(ORDER) == 37 and ORDER[0] == 0
    groups = [[n for j,n in enumerate(ORDER) if j*12//37 == i] for i in range(12)]
    assert sum(groups, []) == list(ORDER)
    print(groups)
    output = []
    for r in read(DEST/'jamakol-rounds.csv'):
        i = SIGNS.index(r['arudam'])
        angle = 30*i + float(r['arudamDegree'])
        centers = dict(sign=nearest(30*i+15), degree=nearest(angle),
                       history=int(r['historyCenter']), weighted=int(r['threeSignsCenter']))
        q = {k:r[k] for k in ('session','spin','lockIST','arudam','actual')}
        actual = int(r['actual'])
        q.update(angle=round(angle,5), slice=' '.join(map(str,groups[i])),
                 sliceHit=int(actual in groups[i]), sliceSize=len(groups[i]))
        for name,c in centers.items():
            q[name+'Center'] = c
            for w in (12,15):
                key = name+str(w)
                q[key] = int(actual in pockets(c,w))
                if name in ('history','weighted'):
                    assert q[key] == int(r[('history' if name=='history' else 'threeSigns')+str(w)])
        output.append(q)
    print(output[0])
    reports = []
    for scope,rows in [('all',output), ('last250',output[-250:])]:
        for key in ['sliceHit']+[name+str(w) for w in (12,15) for name in centers]:
            peak = streak = hits = failed = 0
            prev = None
            for q in rows:
                if q['session'] != prev:
                    streak = 0
                prev = q['session']
                hits += q[key]
                streak = 0 if q[key] else streak+1
                peak = max(peak,streak)
                failed += streak>=7
            chance = sum(q['sliceSize'] if key=='sliceHit' else int(key[-2:]) for q in rows)/37/len(rows)
            reports.append(dict(scope=scope,method=key,n=len(rows),hits=hits,pct=round(100*hits/len(rows),2),
                                chancePct=round(100*chance,2),longestMiss=peak,sevenMissWindows=failed))
            print(*reports[-1].values())
    write(DEST/'jamakol-wheel.csv',output)
    write(DEST/'jamakol-wheel-summary.csv',reports)
if __name__ == '__main__':
    run()
