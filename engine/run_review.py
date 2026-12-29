"""Evaluate a rolling choice on paired, already settled forecasts only."""
from pathlib import Path
from research import records,write,label
from sector_density import summarize,observations

def rank(history):
    if len(history)<30:return 'limited'
    def cost(model):
        run=failed=peak=misses=0
        for row in history[-80:]:
            hit=row[model+'_hit']
            run=0 if hit else run+1
            failed+=run>=7
            peak=max(peak,run)
            misses+=not hit
        return failed,peak,misses
    return min(('limited','math','astra'),key=cost)

def review(name):
    folder=Path('analysis')/name
    times={spin:end for _,end,_,_,_,spin in observations(Path('sessions')/name)}
    history=[]
    for r in records(folder/'density-replay.csv'):
        if r['width']!='12':continue
        t=float(r['at'])
        choice=rank([p for p in history if p['end']<t])
        q=dict(spin=r['spin'],end=times[r['spin']],actual=int(r['actual']),choice=choice)
        for k in ('limited','math','astra'):
            q[k]=int(r[k])
            q[k+'_hit']=int(r[k+'_hit'])
        q.update(selected=q[choice],selected_hit=q[choice+'_hit'])
        history.append(q)
    write(folder,'rolling-choice.csv',history)
    for k in ('limited','selected'):print(name,summarize(history,k))

if __name__=='__main__':
    import sys
    for name in sys.argv[1:]:review(name)
