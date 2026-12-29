"""Follow committed WheelLab measurements without accessing the feed."""
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from html import escape
import csv, io, json, time, sys, statistics as stats
import numpy as np
from session_chart import chart

HOME=Path(__import__('os').environ.get('WHEELLAB_DATA',Path(__file__).resolve().parent))

def group(root,name):
    data=defaultdict(list)
    with (root/(name+'.csv')).open(newline='') as f:
        for row in csv.DictReader(f):
            data[int(row['spin'])].append(row)
    return data

def crossings(rows,direction):
    # Independent checks at different meridians. Never add overlapping laps.
    xy=[(float(r['seconds']),float(r['ball_turn'])) for r in rows if r['ball_turn']]
    if len(xy)<8:return []
    x,y=np.array(xy).T
    best=[]
    for angle in np.arange(16)/16:
        offset=((y-angle+.5)%1-.5)*direction
        selected=np.flatnonzero(abs(offset)<.105)
        hits=[]
        for g in np.split(selected,np.where(np.diff(x[selected])>.2)[0]+1):
            if len(g)<4 or x[g[-1]]-x[g[0]]<.09:continue
            a,b=x[g],offset[g]
            if min(b)>0 or max(b)<0:continue
            speed,base=np.polyfit(a-a[0],b,1)
            if not .23<speed<1.75 or np.std(b-speed*(a-a[0]))>.012:continue
            hits.append((a[0]-base/speed,speed))
        laps=[]
        for (t0,m),(t1,n) in zip(hits,hits[1:]):
            dt=t1-t0
            if .6<dt<3.35 and .64<dt*m<1.4 and .64<dt*n<1.4:
                laps.append(round(float(60/dt),2))
        if len(laps)>len(best):best=laps
    return best

def analyze(root):
    spins=group(root,'spins')
    points=group(root,'samples')
    turns=group(root,'turns')
    results=[]
    for i,records in spins.items():
        r=records[0]
        data=points[i]
        if len(data)!=int(r['frames']):continue
        x=np.array([float(v['seconds']) for v in data])
        z=np.unwrap(np.array([float(v['zero_turn']) for v in data])*2*np.pi)/(2*np.pi)
        def rpm(mask):
            return round(float(np.polyfit(x[mask],z[mask],1)[0]*60),2)
        start=rpm(x<x[0]+3)
        end=rpm(x>x[-1]-3)
        alt=crossings(data,-np.sign(start))
        orig=[abs(float(v['ball_rpm'])) for v in turns[i]]
        gap=round(float(r['end_s'])-float(r['last_outer_detection_s']),2)
        results.append(dict(segment=i,status=r['status'],start_s=r['start_s'],rotor_start=start,rotor_end=end,
                            change=round(abs(end)-abs(start),2),original_turns=len(orig),
                            original_median=round(stats.median(orig),2) if orig else '',
                            check_turns=len(alt),check_median=round(stats.median(alt),2) if alt else '',
                            post_ball_seconds=gap,ball_pct=int(r['ball_coverage_pct']),
                            before_loss_pct=round(100*sum(bool(v['ball_rpm']) for v in data)/max(1,sum(t<=float(r['last_outer_detection_s']) for t in x)),1)))
    return results

def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(data,encoding='utf8')
    tmp.replace(path)

def render(root,rows,status):
    folder=HOME/'analysis'/root.name
    folder.mkdir(exist_ok=True,parents=True)
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=rows[0],lineterminator=chr(10))
    writer.writeheader()
    writer.writerows(rows)
    save(folder/'segments.csv',buf.getvalue())
    def median(k):return round(stats.median(abs(r[k]) for r in rows if r[k]!=''),2)
    counts=Counter(r['status'] for r in rows)
    slower=sum(r['change']<0 for r in rows)
    gained=[r['segment'] for r in rows if r['check_turns'] and not r['original_turns']]
    info=f"{len(rows)} segments | {dict(counts)} | rotor {median('rotor_start')} to {median('rotor_end')} RPM | {slower} slowing | ball {(median('original_median') if any(r['original_median'] for r in rows) else 'unavailable')} RPM | extra segments {gained}"
    html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><meta http-equiv=refresh content=12><title>WheelLab • Live analysis</title>
<style>body{max-width:1020px;margin:4% auto;padding:0 3%;background:#0d1821;color:#e3eff7;font:16px/1.55 system-ui}strong,a{color:#5bd9bc}section{background:#152632;padding:18px;overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}td,th{text-align:right;padding:8px;border-bottom:1px solid #334653}td:nth-child(2),th:nth-child(2){text-align:left}small,p{color:#bfd1df}b{color:#ffc177}</style>"""
    html+=f"""<img src="../../research.svg" width="44" style="vertical-align:middle" alt=""> <strong>WHEELLAB RESEARCH &nbsp; / &nbsp; {root.name}</strong><h1>Live tracking quality</h1>
    <p>Last capture update {escape(status['updated'])} · {escape(status['phase'])} · {status['frames']:,} frames. New segments appear when the tracker closes them.</p>
    <section><strong>{len(rows)} segments</strong> &nbsp; {counts['settled']} settled · {counts['incomplete']} incomplete · {counts['view lost']} lost view · {counts['interrupted']} interrupted
    <h2>Rotor median &nbsp; {median('rotor_start')} → {median('rotor_end')} RPM</h2>
    {slower} segments slowed between the first and last three seconds. The median of measured ball turn speeds per segment was {(median('original_median') if any(r['original_median'] for r in rows) else 'unavailable')} RPM.
    <p><b>Settlement is unconfirmed unless marked settled.</b> The detection timeout is ten seconds in v4. The last observed ball turn may be well before settlement.</p></section>
    {chart(root)}
    <h2>Completed segments</h2><p>Signed rotor RPM comes from the green zero. Positive is clockwise. Ball speeds are magnitudes. The check column independently times crossings at 16 positions and uses the single position with the most complete turns. These are estimates, not additional spins.</p>
    <section><table><tr><th>ID</th><th>End state</th><th>Rotor start</th><th>Rotor end</th><th>Ball</th><th>Check</th><th>Ball coverage</th><th>Gap</th></tr>"""
    for r in reversed(rows):
        html+=f"""<tr><td>{r['segment']}</td><td>{escape(r['status'])}</td><td>{r['rotor_start']}</td><td>{r['rotor_end']}</td><td>{r['original_median'] or '—'}</td><td>{r['check_median'] or '—'}</td><td>{r['ball_pct']}%</td><td>{r['post_ball_seconds']} s</td></tr>"""
    html+='</table></section><p>Coverage includes time after the ball leaves the outer track. Gap is time from the last outer detection to the end of the segment. No screenshots or video are collected by this report.</p><a href="segments.csv">Download numeric analysis</a>'
    save(folder/'live.html',html)
    return info

def follow(root,watch):
    key=None
    started=time.monotonic()
    while True:
        try:
            status=json.loads((root/'status.json').read_text())
            stale=status['phase']=='Stopped' or (datetime.now()-datetime.fromisoformat(status['updated'])).total_seconds()>120
            if watch and not (root/'spins.csv').exists():
                if stale:break
                time.sleep(6)
                continue
            modified=(root/'spins.csv').stat().st_mtime_ns
            if key!=modified:
                rows=analyze(root)
                key=modified
            if rows:
                info=render(root,rows,status)
                if not watch:print(info)
            if status['phase']=='Stopped' or (datetime.now()-datetime.fromisoformat(status['updated'])).total_seconds()>120:break
        except (OSError,ValueError,KeyError,IndexError):
            key=None
            if not watch:raise
            if time.monotonic()-started>120:break
        if not watch:break
        time.sleep(6)

if __name__=='__main__':
    follow(HOME/'sessions'/sys.argv[1],'--watch' in sys.argv)

