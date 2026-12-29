"""Replay early speed locks in time order. Does not modify session logs."""
from pathlib import Path
from research import records,write,seven_report,VALID
from speed_trial import predict

def replay(folder):
    def get(name):return records(folder/(name+'.csv'))
    prior=get('prior')
    early={r['at']:r for r in get('early')}
    breaks=[float(r['seconds']) for r in get('dealers') if r['event'] in ('inferred','handover')]
    rows=[]
    for s in sorted(get('scores'),key=lambda s:float(s['locked_s'] or 0)):
        if s['verdict'] not in VALID or s['conflict']!='False' or len(s['sector'].split())!=12:continue
        e=early.get(s['locked_s'])
        if not e or e['centre']!=s['center']:continue
        at=float(e['at'])
        since=max([0]+[x for x in breaks if x<=at])
        anchor=int(e['centre'])
        for p in reversed(prior):
            if since<=float(p['at'])<=at:
                if at-float(p['at'])<float(p['timer'])-1 and len(p['picks'].split())==12:
                    anchor=int(p['centre'])
                break
        past=[r for r in rows if since<=r['at']<r['resultAt']<at]
        v=predict(past,dict(e,centre=int(e['centre'])),anchor,12)
        rows.append(dict(spin=s['spin'],at=at,resultAt=float(s['banner_s']),width=12,
             Motion=int(e['centre']),first=float(e['first_rpm']),view=s['method'],wheel=v['rotor'],
             actual=int(s['banner']),**v))
    return rows

if __name__=='__main__':
    import sys
    out=[]
    for name in sys.argv[1:]:
        rows=replay(Path('sessions')/name)
        write(Path('analysis')/name,'speed-replay.csv',rows)
        for w in (12,8):
            for r in seven_report(rows,w):
                if r['scored']:
                    print(name,w,r['model'],r['scored'],r['hits'],r['longest_misses'],r['failed'],r['windows'])
                    out.append(dict(session=name,**r))
    write(Path('analysis'),'speed-comparison.csv',out)
