"""Render local numeric session data as an accessible, standalone SVG."""
from html import escape
import csv

def chart(root):
    with (root/'samples.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))
    if not rows:return ''
    end=float(rows[-1]['seconds'])
    start=max(0,end-60)
    span=max(1,end-start)
    series=[[],[]]
    for row in rows:
        t=float(row['seconds'])
        if t>=start:
            for i,key in enumerate(['ball_rpm','wheel_rpm']):
                series[i].append((t,abs(float(row[key])) if row[key] else None,row['spin']))
    top=max(60,max((int((v or 0)/20)+1)*20 for line in series for _,v,_ in line))
    out=['<h2>Overhead speed</h2><section><strong>Ball</strong> &nbsp; <b>Rotor</b> &nbsp; RPM over the latest minute of overhead data. Gaps indicate missing readings.',
         '<svg viewBox="0 0 960 216" style="display:block;width:100%" fill="#adbecb" font-size="13" role="img" aria-label="Speed over session time">']
    for j in range(5):
        y=20+j*40
        out.append(f'<path stroke="#344856" d="M44 {y}H936"/><text x="4" y="{y+4}">{top*(4-j)/4:g}</text>')
    for j in range(7):
        out.append(f'<text text-anchor="middle" x="{44+j*892/6}" y="205">{start+j*span/6:.0f}s</text>')
    for line,color in zip(series,['#69e9ce','#ffc177']):
        path=[]
        previous=None
        for t,v,n in line:
            if v is None:
                previous=None
                continue
            cmd='L' if previous and previous[1]==n and t-previous[0]<.55 else 'M'
            path.append(f'{cmd}{44+892*(t-start)/span:.1f} {180-160*v/top:.1f}')
            previous=t,n
        out.append(f'<path d="{"".join(path)}" stroke="{color}" stroke-width="2" fill="none"/>')
    out.append('</svg></section>')
    with (root/'spins.csv').open(newline='') as f:
        calibrated=[r for r in csv.DictReader(f) if r.get('view_id')]
    if calibrated:
        out.append('<h2>Camera calibration</h2><section><p>View numbers group similar framing in this session. Tilt is estimated from the projected ring shape. Alignment measures the share of expected pocket colours that matched. It does not measure forecast accuracy.</p>')
        out.append('<table><tr><th>Spin</th><th>Method</th><th>View</th><th>Spins in view</th><th>Tilt (deg)</th><th>Axis (deg)</th><th>Alignment %</th><th>Tracked fps</th><th>Repeats</th></tr>')
        for r in reversed(calibrated):
            out.append('<tr>'+''.join('<td>'+escape(r.get(k) or '-')+'</td>' for k in ['spin','calibration','view_id','view_spins','apparent_tilt_deg','axis_deg','ring_agreement_pct','tracked_fps','repeated_frames'])+'</tr>')
        out.append('</table></section>')
    if (root/'scores.csv').exists():
        from review_scores import records
        scores=records(root/'scores.csv')
        valid=[s for s in scores if s.get('verdict') in ('exact','sector','miss')]
        exact=sum(s['verdict']=='exact' for s in valid)
        hits=sum(s['verdict']!='miss' for s in valid)
        out.append(f'<h2>Experimental forecasts</h2><section>{len(valid)} scored &nbsp; / &nbsp; {exact} exact &nbsp; / &nbsp; {hits} in sector including exact &nbsp; / &nbsp; {len(scores)-len(valid)} unscored')
        out.append('<p>Lock time is measured from session start. Results require a repeated banner with matching neighbours or a confirmed shift in the table history. Conflicting wheel readings are excluded. Chance coverage is the locked pocket count divided by 37.</p>')
        out.append('<table><tr><th>Spin</th><th>Lock (s)</th><th>Source</th><th>Centre</th><th>Sector</th><th>Result</th><th>Read from</th><th>Optical</th><th>Coverage %</th><th>Outcome</th></tr>')
        for s in reversed(scores):
            out.append('<tr>'+''.join('<td>'+escape(s.get(k) or '-')+'</td>' for k in ['spin','locked_s','method','center','sector','banner','result_source','optical','coverage','verdict'])+'</tr>')
        out.append('</table></section>')
    return ''.join(out)
