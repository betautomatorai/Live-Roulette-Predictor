"""Compare nested sectors. Preserve the locked centres and reset streaks per session."""
import csv
from pathlib import Path
from research import seven_report,write

def compare(paths):
    combined={}
    for path in paths:
        with path.open() as f:
            rows=[dict(width=12,spin=r['spin'],actual=int(r['actual']),Math=int(r['math']),
                       Astra=int(r['astra']),Limited=int(r['limited']),
                       individual=list(map(int,r['individual_picks'].split())))
                  for r in csv.DictReader(f) if r['width']=='12']
        for w in (8,12):
            for r in seven_report(rows,w):
                if not r['scored']:continue
                out=combined.setdefault((w,r['model']),dict(width=w,model=r['model'],scored=0,hits=0,peak=0,failed=0,windows=0))
                for k in ['scored','hits','failed','windows']:out[k]+=r[k]
                out['peak']=max(out['peak'],r['longest_misses'])
    for r in combined.values():r['hit_percent']=round(r['hits']*100/r['scored'],2)
    return list(combined.values())

if __name__=='__main__':
    import sys
    results=compare([Path('analysis')/x/'density-replay.csv' for x in sys.argv[1:]])
    write(Path('analysis'),'width-comparison.csv',results)
    for r in results:print(*r.values())
