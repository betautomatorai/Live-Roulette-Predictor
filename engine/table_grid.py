"""Read the visible Portuguese history grid. Persist numeric cells only."""
import csv
from collections import Counter
from engine_reload import load
History=load('history_strip').History

def sample(source,frame,t):
    if frame is None:return
    h,w=frame.shape[:2]
    p=min(w*.01835,h*.03655)
    if p<17:return
    reader=History(source.board.reader)
    data=[]
    # Follow a vertical shift by testing the row phase across multiple cells.
    def strength(d):
        score=0
        for j in (1,2,5,6):
            reader.fit=(11,w/2+10.97*p,h/2+(2.30+.88*j)*p+d,p)
            score+=sum(n is not None for n in reader.read(frame) or [])
        return score
    delta=max((0,-.29*p,.29*p,-.15*p,.15*p),key=strength)
    for j in range(8):
        reader.fit=(11,w/2+10.97*p,h/2+(2.30+.88*j)*p+delta,p)
        votes=[reader.read(frame,k) for k in (.45,.55,.65)]
        if not all(votes):return
        for cell in zip(*votes):
            n,count=Counter(cell).most_common(1)[0]
            data.append(n if count>=2 else None)
        for k in range(11):
            x=round(w/2+(10.97+k)*p)
            y=round(h/2+(2.30+.88*j)*p+delta)
            patch=frame[y-round(.31*p):y+round(.31*p),x-round(.43*p):x+round(.43*p)]
            if patch.size and data[j*11+k] is None:
                data[j*11+k]=digits(reader.reader,patch)
        if j==2 and sum(n is not None for n in data)<10:return
    if sum(n is not None for n in data)<36:return
    if getattr(source,'grid_cells',None)==data and t-getattr(source,'grid_clock',0)<6:return
    source.grid_clock=t
    source.grid_cells=data
    with (source.session.folder/'table-grid.csv').open('a',newline='') as f:
        csv.writer(f).writerow([round(t,3),*data])
    summarize(source.session.folder)

from grid_stats import summarize
digits=load('strip_digits').digits
