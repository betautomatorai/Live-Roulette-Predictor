"""Offline report for the recorded 25-26 December experiment."""
import json
from panchang_study import DEST,read,ORDER
rows=read(DEST/'rounds.csv')
stats=read(DEST/'summary.csv')
assert len(rows)==819 and sum(int(r['panchang15Hit']) for r in rows)==357
page="""<!doctype html><html lang=en><meta charset=utf-8><title>Electronic City | WheelLab calendar study</title><meta name=viewport content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}body{background:#091822;color:#edf5f9;margin:0;font:16px/1.55 system-ui}main{max-width:1050px;margin:auto;padding:4vw}h1{font-size:clamp(30px,4vw,52px);line-height:1.14;letter-spacing:-.045em;margin:16px 0}h2{letter-spacing:-.025em;margin-top:38px}p{color:#b9cdd7;max-width:850px}small,a,th,.mint{color:#6fe8cd}small{letter-spacing:.11em}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}article{min-width:0;padding:20px;border-radius:14px;background:#102836;border:1px solid #234250}strong{color:#ffe1a5}button,select{font:inherit;color:#fff;background:#173648;border:1px solid #4c6d80;border-radius:7px;padding:8px 12px;max-width:100%}button{cursor:pointer}.row{display:flex;gap:8px;justify-content:space-between;flex-wrap:wrap;margin:12px 0}table{border-collapse:collapse;font-size:14px;width:100%;white-space:nowrap}td,th{padding:10px;border-bottom:1px solid #325263;text-align:right}td:first-child,th:first-child{text-align:left}.scroll{overflow:auto}.focus{background:#18463f}.big{font-size:31px;letter-spacing:-1px}.chart{height:150px;display:flex;align-items:end;gap:2px;border-bottom:1px solid #487386}.chart i{background:#58d6be;flex:1}.chart i.high{background:#ffc573}#pockets{display:flex;flex-wrap:wrap;gap:4px;margin:14px 0}#pockets span{padding:5px 8px;background:#25485c;border-radius:5px}#pockets span.hit{background:#78eccd;color:#091822}input{width:100%;accent-color:#70dfcd} @media(max-width:700px){.pair{grid-template-columns:1fr}article{padding:14px}}
</style><main><small>WHEELLAB &nbsp; / &nbsp; ELECTRONIC CITY, BENGALURU &nbsp; / &nbsp; IST</small>
<h1>Does Panchangam change the forecast?</h1>
<p>25-26 December 2026 &middot; 819 verified rounds &middot; 5 sessions &middot; 120 five-minute intervals with data. The calendar model chose the same centre as ordinary history on 747 rounds. <strong>The data do not show a reliable timing advantage.</strong></p>
<div class=pair><article><small>CALENDAR WEIGHTING</small><div class=big>357 / 819</div>15-pocket hits, compared with 350 for history alone. It gained 10 hits and lost 3 on the same rounds.</article>
<article><small>COMBINED WITH MOTION</small><div class=big>340 / 819</div>15-pocket hits, compared with 343 for Motion alone. The longest miss streak grew from 14 to 17.</article></div>
<h2>Compare the models</h2><div class=row><select id=scope aria-label="Study sample"></select><select id=width aria-label="Sector size"><option value=15>15 pockets</option><option value=12>12 pockets</option></select></div>
<article class=scroll><table><thead><tr><th>Model</th><th>Hits / calls</th><th>Hit rate</th><th>Longest miss</th><th>Failed / windows</th><th>Pick changes</th></tr></thead><tbody id=results></tbody></table></article>
<p id=ref></p><p>Streaks and pick changes reset between sessions. Each seven consecutive scored misses fails one overlapping window. Skips and unverified rounds are excluded. The frozen replay uses only earlier sessions for the history weights.</p>
<h2>Explore each historical forecast</h2><p>Use the slider to inspect any of the 819 rounds from the chronological replay. This timeline always shows all sessions. The selected pocket count applies here too.</p>
<div class=row><button id=prev>Previous</button><b id=stamp></b><button id=next>Next</button></div>
<input type=range min=0 max=818 value=569 id=round aria-label="Round index">
<div class=pair><article id=tags></article><article><small>CALENDAR SECTOR</small><div id=pockets></div><div id=actual></div><p id=other></p></article></div>
<h2>How often did the timing change?</h2>
<p>There were 14 changes in the seven calendar labels across 814 consecutive pairs within sessions. The calendar prediction changed 20 times as earlier results accumulated. During the last 250 rounds, the context changed four times while History, Clock and Panchangam kept the same centre, 35.</p>
<article><small>LAST SESSION &middot; FIRST OBSERVATION AFTER EACH CHANGE</small><div id=transitions></div></article>
<h2>Would shifted calendar labels work too?</h2>
<article><div class=chart id=hist></div><div class=row><span id=min></span><strong>357 or more hits in gold</strong><span id=max></span></div>
<p>200 of 818 circular shifts matched or exceeded the original hit count. Each bar counts shifts by total hits. The wheel results stayed in chronological order. This is a sensitivity check. The shifts overlap and do not provide independent trials.</p></article>
<h2>How this experiment works</h2>
<p>Local lock times are estimated from each session folder timestamp plus elapsed seconds. At 12.85&deg; N, 77.67&deg; E, Swiss Ephemeris 2.10.03 uses Moshier positions, Lahiri sidereal longitude and an ideal horizon at sea level. Vara begins at sunrise. Day and night each have 12 equal Horas. Daylight eighths identify Rahu, Gulika and Yamaganda. Exact boundaries vary with sunrise conventions. 23 observations were within 30 seconds of a transition.</p>
<p>The calendar is a set of labels, with no traditional mapping to roulette numbers. The experiment assigns each earlier outcome weight 7 plus one per matching label across Vara, Tithi, Nakshatra, Yoga, Karana, Hora and period. History uses equal weights. Clock doubles the weight for the same civil hour. Each selects the 15-pocket sector with greatest weighted mass. Ties favor centres nearest zero in wheel order, then negative offsets. Combined models may move the original motion centre by at most two places. The 12-pocket replay narrows the same centre.</p>
<p>Only earlier settled outcomes enter the history. The first call defaults to centre zero without history. Six reviewed records are scored but excluded from training. The comparison uses two dates from an existing dataset, with no independent prospective validation. Repeated identical sectors, session effects and many exploratory comparisons make small differences uncertain.</p>
<p><a href="rounds.csv">Round ledger</a> &middot; <a href="five-minutes.csv">Five-minute groups</a> &middot; <a href="summary.csv">Comparisons</a> &middot; <a href="shift-check.csv">Shift test</a> &middot; <a href="frozen.csv">Frozen replay</a></p>
<p>References include <a href="https://www.electronic-city.in/about/geography">Electronic City geography</a>, <a href="https://vedicdrishti.in/panchang/bengaluru/2026-12-25">25 December Panchang</a>, <a href="https://vedicdrishti.in/panchang/bengaluru/2026-12-26">26 December Panchang</a> and <a href="https://www.epanchang.com/horai-calculator">Hora conventions</a>.</p></main>
<script>
const [rows,stats,order,shifts]=DATA,$=id=>document.getElementById(id)
const names={motion:'Motion',history:'History',clock:'Clock hour',panchang:'Panchangam',motionClock:'Motion + clock',motionPanchang:'Motion + Panchangam'}
for(const s of new Set(stats.map(x=>x.sample))){$('scope').add(new Option(s.match(/^2026/)?s.slice(6,8)+' Dec, '+s.slice(9,11)+':'+s.slice(11,13):s,s))}
function update(){
 const w=$('width').value
 $('results').innerHTML=stats.filter(r=>r.width===w&&r.sample===$('scope').value).map(r=>'<tr class="'+(r.model==='panchang'?'focus':'')+'">'+[names[r.model],r.hits+' / '+r.calls,r.pct+'%',r.peak,r.failed+' / '+r.windows,r.changes].map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')
 $('ref').textContent='Uniform single-zero reference for '+w+' pockets = '+(100*w/37).toFixed(2)+'%.'
 show()
}
function show(){
 const i=+$('round').value,r=rows[i],w=+$('width').value
 $('stamp').textContent=(i+1)+' / 819 | '+r.lockIST.slice(0,19).replace('T',' ')+' IST'
 $('tags').innerHTML='<small>'+r.vara.toUpperCase()+' / '+r.hora.toUpperCase()+' HORA</small><h3>'+r.tithi+' &middot; '+r.nakshatra+'</h3>'+r.yoga+' Yoga / '+r.karana+' Karana<p>'+r.period+' &middot; WheelLab spin '+r.spin+' &middot; '+r.training+' past results</p>'
 $('pockets').innerHTML=Array.from({length:w},(_,j)=>order[(order.indexOf(+r.panchang)+37+j-Math.floor((w-1)/2))%37]).map(n=>'<span class="'+(n===+r.actual?'hit':'')+'">'+n+'</span>').join('')
 $('actual').textContent='Result '+r.actual+' / '+(+r['panchang'+w+'Hit']?'Hit':'Miss')
 $('other').textContent='Centres for history '+r.history+', clock '+r.clock+', calendar '+r.panchang+', Motion '+r.motion+', combined '+r.motionPanchang+'.'
}
$('prev').onclick=()=>{$('round').stepDown();show()};$('next').onclick=()=>{$('round').stepUp();show()}
$('round').oninput=show;$('scope').onchange=$('width').onchange=update
let previous=''
for(const r of rows.slice(-250)){let key=[r.vara,r.hora,r.yoga,r.period].join(' / ');if(key!==previous)$('transitions').innerHTML+='<div class=row><b>'+r.lockIST.slice(11,19)+'</b>'+key+'</div>';previous=key}
const lo=Math.min(...shifts),hi=Math.max(...shifts),bars=Array.from({length:hi-lo+1},(_,i)=>shifts.filter(n=>n===lo+i).length)
$('hist').innerHTML=bars.map((v,i)=>'<i class="'+(lo+i>=357?'high':'')+'" title="'+(lo+i)+' hits / '+v+' shifts" style="height:'+100*v/Math.max(...bars)+'%"></i>').join('')
$('min').textContent=lo+' hits';$('max').textContent=hi+' hits';update()
</script></html>"""
payload=[rows,stats,ORDER,[int(x['hits']) for x in read(DEST/'shift-check.csv')[1:]]]
(DEST/'index.html').write_text(page.replace('=DATA','= '+json.dumps(payload,separators=(',',':'))),'utf8')

