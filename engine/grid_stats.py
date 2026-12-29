"""Passive table history. Match overlapping windows and vote once per position."""
from collections import Counter,defaultdict
import csv
from calibrate import ORDER

def summarize(folder):
    votes=defaultdict(Counter)
    last=None
    end=0
    for row in csv.reader((folder/'table-grid.csv').open()):
        cur=[int(n) if n else None for n in row[1:]]
        if len(cur)!=88:continue
        if last:
            def match(k):
                pairs=[(a,b) for a,b in zip(last,cur[k:]) if a!=None and b!=None]
                good=sum(a==b for a,b in pairs)
                return good if good>=12 and good>=.84*len(pairs) else -1
            k=max(range(45),key=match)
            if match(k)<0:continue
            end+=k
        last=cur
        for j,n in enumerate(cur):
            if n!=None:votes[end-j][n]+=1
    if last is None:return
    values=[]
    for j in range(end,max(-88,end-500),-1):
        c=votes[j]
        if c:
            v,n=c.most_common(1)[0]
            if n>=3 and n>=.8*sum(c.values()):values.append((end-j+1,v,n))
    counts=Counter(v for _,v,n in values)
    ranking=sorted(ORDER,key=lambda v:(-counts[v],v))
    sectors=[(ORDER+ORDER)[i:i+12] for i in range(37)]
    scores=sorted([(sum(counts[x] for x in s),list(s)) for s in sectors],reverse=True)
    for name,header,data in [('results',['newestRank','number','reads'],values),('counts',['number','count'],[(v,counts[v]) for v in ranking]),('sectors',['count','pockets'],[(n,' '.join(map(str,s))) for n,s in scores])]:
        dest=folder/('live-grid-'+name+'.csv')
        tmp=dest.with_suffix('.tmp')
        with tmp.open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(header)
            w.writerows(data)
        tmp.replace(dest)
    return len(values),min(end+88,500),[(v,counts[v]) for v in ranking[:19]],scores[:3]
