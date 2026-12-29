"""Fixed prospective wheel blend. It never changes either input forecast."""
import csv, math
from calibrate import ORDER
from review_scores import records

def blend_index(a,b,weight=.5):
    # Preserve the tested counterclockwise tie/rounding rule, including across zero.
    return math.floor(a+weight*((b-a+18)%37-18))%37

def lock(folder,info):
    if (info['state']!='locked' or info['width']!=12 or
        info['elapsed']>=info['timer']-2):return
    a,b=info['centre'],info['math']
    i=blend_index(ORDER.index(a),ORDER.index(b),.33)
    sector=[ORDER[(i+k)%37] for k in range(-5,7)]
    row=dict(at=info['at'],elapsed=info['elapsed'],astra=a,math=b,centre=ORDER[i],
             sector=' '.join(map(str,sector)))
    with (folder/'blend-locks.csv').open('a',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=row)
        if not out.tell():writer.writeheader()
        writer.writerow(row)
    return ORDER[i]

def evaluate(folder):
    locks=records(folder/'blend-locks.csv')
    results={r['lock']:r for r in records(folder/'astra-comparison.csv')}
    paired=[]
    for lock in locks:
        r=results.get(lock['at'])
        if not r or (r['astra'],r['math'],r['width'])!=(lock['astra'],lock['math'],'12'):continue
        v='exact' if lock['centre']==r['actual'] else 'sector' if r['actual'] in lock['sector'].split() else 'miss'
        paired.append(dict(spin=r['spin'],**lock,actual=r['actual'],blend_result=v,
                           astra_result=r['astra_result'],math_result=r['math_result']))
    if paired:
        import io
        buf=io.StringIO()
        w=csv.DictWriter(buf,fieldnames=paired[0],lineterminator='\n')
        w.writeheader()
        w.writerows(paired)
        target=folder/'blend-results.csv'
        if not target.exists() or target.read_text()!=buf.getvalue():
            temp=target.with_suffix('.tmp')
            temp.write_text(buf.getvalue())
            temp.replace(target)
    return paired
