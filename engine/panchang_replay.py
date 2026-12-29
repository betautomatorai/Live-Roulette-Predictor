"""Run from the WheelLab directory. Writes only analysis/panchang."""
from panchang_study import *
from review_scores import records
from collections import Counter,defaultdict
LAST='20261226-035642-562943'
def replay():
    events=[]
    for path in sorted((ROOT/'sessions').glob('*/scores.csv')):
        f=path.parent
        if f.name>LAST:continue
        revised={x['spin'] for x in read(f/'score-review.csv')}
        for r in records(path):
            if r['verdict'] not in ('exact','sector','miss') or r['conflict']!='False':continue
            at=float(r['locked_s']);end=float(r['banner_s'])
            assert at<end
            events.append((start(f)+timedelta(seconds=at),start(f)+timedelta(seconds=end),f,r,r['spin'] in revised))
    events.sort(key=lambda x:x[0])
    out=[];pending=[];past=[];frozen=[];blocks=defaultdict(list)
    for t,finish,f,r,revised in events:
        past.extend((tag,y) for end,tag,y in pending if end<t)
        pending=[x for x in pending if x[0]>=t]
        tag=calendar(t)
        m=int(r['center'])
        item=entry(f,r['locked_s'],t,tag,past,m)
        item.update(spin=r['spin'],view=r['method'],reviewed=int(revised),resultIST=finish.isoformat(timespec='milliseconds'),
                    boundary30s=int(any(signature(calendar(t+timedelta(seconds=sec)))!=signature(tag) for sec in [-30,30])))
        if f.name==LAST:
            if not frozen:frozen=past.copy()
            frozen_item=entry(f,r['locked_s'],t,tag,frozen,m)
            score(frozen_item,int(r['banner']))
            blocks['Last session frozen'].append(frozen_item)
        y=int(r['banner'])
        score(item,y)
        assert item['motion12Hit']==int(r['verdict']!='miss')
        if not revised:pending.append((finish,tag,y))
        out.append(item)
        blocks['All'].append(item)
        blocks[f.name].append(item)
        if not revised:blocks['Exclude reviewed'].append(item)
        if not item['boundary30s']:blocks['Away from boundaries'].append(item)
    DEST.mkdir(exist_ok=True,parents=True)
    write(DEST/'rounds.csv',out)
    write(DEST/'frozen.csv',blocks['Last session frozen'])
    return out,blocks

def summary(rows,scope):
    out=[]
    for w in [15,12]:
        for model in MODELS:
            key=model+str(w)+'Hit'
            hits=run=peak=windows=fail=n=0
            prev=None;changes=0;last=None
            for r in rows:
                if prev!=r['session']:prev=r['session'];run=n=0;last=None
                if last!=None and r[model]!=last:changes+=1
                last=r[model]
                n+=1;windows+=n>=7;hit=r[key];hits+=hit
                run=0 if hit else run+1;peak=max(run,peak);fail+=run>=7
            out.append(dict(sample=scope,width=w,model=model,calls=len(rows),hits=hits,pct=round(100*hits/len(rows),2),
                            peak=peak,failed=fail,windows=windows,changes=changes))
    return out

def reports(rows,blocks):
    result=[r for name,group in blocks.items() for r in summary(group,name)]
    write(DEST/'summary.csv',result)
    bins=defaultdict(list)
    for r in rows:
        t=datetime.fromisoformat(r['lockIST'])
        bins[t.replace(minute=t.minute//5*5,second=0,microsecond=0)].append(r)
    write(DEST/'five-minutes.csv',[dict(startIST=t.isoformat(),calls=len(g),contexts=len(set(signature(r) for r in g)),
          hora=' / '.join(dict.fromkeys(r['hora'] for r in g)),period=' / '.join(dict.fromkeys(r['period'] for r in g)),
          **{k+'15Hits':sum(r[k+'15Hit'] for r in g) for k in MODELS}) for t,g in bins.items()])
    for q in result:
        if q['sample'] in ('All',LAST,'Last session frozen') and (q['sample']=='All' or q['width']==15):print(*q.values())
    for group in [rows,blocks[LAST],blocks['Last session frozen']]:
        z=[(a,b) for a,b in zip(group,group[1:]) if a['session']==b['session']]
        print('pairs',len(z),'calendar changes',sum(signature(a)!=signature(b) for a,b in z),'changed',sum(a['panchang']!=b['panchang'] for a,b in z),'common',sum(r['panchang']==r['history'] for r in group))
    print('buckets',len(bins),'reviewed',sum(r['reviewed'] for r in rows),'boundary',sum(r['boundary30s'] for r in rows))
    for k in KEYS:print(k,Counter(r[k] for r in rows))
if __name__=='__main__':
    reports(*replay())

