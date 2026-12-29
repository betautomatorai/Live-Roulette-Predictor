const {ipcRenderer}=require('electron')
const $=id=>document.getElementById(id)
let dealer=null,comparing=false
async function confirmDealer(same){
  const name=$('dealerName').value.trim()
  if(!dealer||!active)return
  if(!same&&(!name||/^[=+@-]/.test(name))){
    $('dealerName').focus()
    $('dealerName').placeholder='Enter alias'
    return
  }
  $('dealerSet').disabled=$('dealerSame').disabled=true
  try{
    const res=await fetch('http://127.0.0.1:'+dealer.port+'/dealer',{
      method:'POST',credentials:'omit',referrerPolicy:'no-referrer',
      body:JSON.stringify({token:dealer.token,name,same})})
    if(!res.ok)throw Error()
    $('dealerName').value=''
    $('dealerStatus').textContent='Saving…'
  }catch{
    $('dealerStatus').textContent='Dealer update failed'
    $('dealerSet').disabled=$('dealerSame').disabled=false
  }
}
let active=false,loaded=false,last=0,count=0
// Existing browser processes can hot-load the dashboard without restarting capture.
// New processes enforce the deadline in the main process even if this UI stalls.
const quietLimit=300000
let quietSince=null,mainWatch=false,lastSignal=-1,warning='',replaying=false
function watchCapture(v){
  if('active' in v){
    mainWatch=!!v.mainWatch
    quietSince=v.active?Date.now():null
    lastSignal=-1
    warning=''
    replaying=!!v.replaying
    if(v.active&&!mainWatch&&v.frames!==0){
      try{
        const prior=JSON.parse(sessionStorage.getItem('captureWatch'))
        if(prior){quietSince=prior.since;lastSignal=prior.signal}
      }catch{}
    }
    if(!v.active){try{sessionStorage.removeItem('captureWatch')}catch{}}
    if(v.active&&!mainWatch)saveWatch()
  }
  if(v.replayDone)replaying=false
  if(quietSince==null||replaying)return
  let stamp=v.early?.at??v.speedSample?.at??v.prediction?.at
  if(Number.isFinite(v.ball)&&v.ball!==0&&v.still<.5)stamp=v.t
  if(v.verdict&&!v.verdict.conflict&&Number.isInteger(v.verdict.banner)&&
     ['exact','sector','miss','skipped'].includes(v.verdict.verdict))stamp=v.verdict.banner_s
  if(!Number.isFinite(stamp)||stamp<=lastSignal)return
  lastSignal=stamp
  quietSince=Date.now()
  if(mainWatch)ipcRenderer.send('action','capture-data')
  else saveWatch()
  if(warning&&$('note').textContent===warning)$('note').textContent='Wheel data resumed.'
  warning=''
}
function saveWatch(){
  try{sessionStorage.setItem('captureWatch',JSON.stringify({since:quietSince,signal:lastSignal}))}catch{}
}
function checkCapture(){
  if(quietSince==null)return
  const left=Math.ceil((quietLimit-(Date.now()-quietSince))/1000)
  if(left>60)return
  if(left>0){
    warning='No wheel data. WheelLab will close in '+left+'s unless data resumes.'
    $('note').textContent=warning
  }else if(!mainWatch){
    quietSince=null
    try{sessionStorage.removeItem('captureWatch')}catch{}
    window.close()
  }
}
setInterval(checkCapture,1000)
const rpm=v=>v==null?'—':Math.abs(v).toFixed(1)+' RPM '+(v<0?'CCW':'CW')
let lastSpeed=null
function speedHeader(v){
  if('active' in v||v.still>3||v.verdict){
    lastSpeed=null
    $('ball').textContent=v.still>3?'Paused':'Scanning'
  }
  if(!active||v.still>3)return
  const early=v.early||v.speedSample
  const value=early?.current_rpm??v.ball
  const t=early?.at??v.t
  if(Number.isFinite(value)&&Number.isFinite(t)){
    lastSpeed={value,t}
    $('ball').textContent=rpm(value)+(early?' early':'')
  }else if('ball' in v){
    const age=lastSpeed?t-lastSpeed.t:Infinity
    $('ball').textContent=age>=0&&age<12?'Last '+rpm(lastSpeed.value)+' ('+Math.ceil(age)+'s)':'Scanning'
  }
}
window.addEventListener('DOMContentLoaded',()=>{
  for(let n=5;n<=18;n++)$('width').add(new Option(n+' pockets',n,false,n===7))
  $('width').onchange=()=>{
    ipcRenderer.send('action','width',Number($('width').value))
    if(!document.querySelector('#chips .pick'))choose([])
    $('note').textContent='Next forecast covers '+$('width').value+' pockets. Locked forecasts stay unchanged.'
  }
  $('aiSettings').onclick=()=>ipcRenderer.send('action','ai-settings')
  $('dealerSet').onclick=()=>confirmDealer(false)
  $('dealerSame').onclick=()=>confirmDealer(true)
  $('dealerName').onkeydown=e=>{if(e.key==='Enter'&&!e.repeat)confirmDealer(false)}
  bindResearch()
  buildDial()
  new ResizeObserver(plot).observe($("graph"))
  const go=()=>ipcRenderer.send('action','go',$('url').value)
  $('go').onclick=go
  $('url').onkeydown=e=>{if(e.key==='Enter')go()}
  $('url').onfocus=()=>$('url').select()
  for(const id of ['back','forward','reload','logs','report','sound','trackers','ask'])$(id).onclick=()=>ipcRenderer.send('action',id)
  $('start').onclick=()=>ipcRenderer.send('action',active?'stop':'start')
  ipcRenderer.on('state',(_,v)=>{
    watchCapture(v)
    if(v.width)$('width').value=String(v.width)
    updatePanel(v)
    if(v.width&&!document.querySelector('#chips .pick'))choose([])
    if('url' in v)$('url').value=v.url
    if('loaded' in v){loaded=v.loaded;if(!active)$('phase').textContent=loaded?'Ready to scan':'Open a table'}
    if('active' in v){
      active=v.active;last=count=0
      $('start').textContent=active?'Stop':'Start'
      $('start').classList.toggle('running',active)
      $('trackers').disabled=$('ask').disabled=!active
      $('fps').textContent='— fps'
    }
    $('start').disabled=!loaded&&!active
    if('muted' in v)$('sound').textContent=v.muted?'Muted':'Sound on'
    if('phase' in v)$('phase').textContent=active&&dealer?.idle>=90?'No tracked spin for '+Math.floor(dealer.idle/60)+' min · check table':v.still>3?'No visible motion • check stream':v.phase
    speedHeader(v)
    if('wheel' in v)$('rotor').textContent=v.still>3?'—':rpm(v.wheel)
    if('rounds' in v)$('rounds').textContent=v.rounds+' segments'
    if(v.t-last>=1){$('fps').textContent=Math.round((v.frames-count)/(v.t-last))+' fps';last=v.t;count=v.frames}
    if(v.result)$('note').textContent='Segment '+v.result.spin+' • '+v.result.status+' • '+v.result.full_turns+' overhead turns • '+v.result.angled_turns+' angled turns'
    if(v.note)$('note').textContent=$('note').title=v.note
  })
})
const order=[0,32,15,19,4,21,2,25,17,34,6,27,13,36,11,30,8,23,10,5,24,16,33,1,20,14,31,9,22,18,29,7,28,12,35,3,26]
const step=360/37
let samples=[],rotation=0
function svg(parent,name,attrs,label){
  const el=document.createElementNS('http://www.w3.org/2000/svg',name)
  for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v)
  if(label!=null)el.textContent=label
  parent.append(el)
  return el
}
function buildDial(){
  order.forEach((n,i)=>{
    const g=svg($('pockets'),'g',{id:'n'+n,transform:'rotate('+i*step+')'})
    svg(g,'path',{d:'M-13 -153 A154 154 0 0 1 13 -153 L9.8 -116 A116 116 0 0 0 -9.8 -116 Z',fill:!i?'#138265':i%2?'#b63847':'#233648',stroke:'#0b1622','stroke-width':1.5})
    svg(g,'text',{y:-129,'text-anchor':'middle'},n)
    svg(g,'circle',{cy:-161,r:7,fill:'#fff',stroke:'#fbaf4b','stroke-width':3,visibility:'hidden'})
  })
  choose([])
}
function choose(picks,actual=null){
  const center=picks[Math.floor((picks.length-1)/2)]
  const size=picks.length||Number($('width').value)||7
  $('chips').style.gridTemplateColumns='repeat('+(size>9?Math.ceil(size/2):size)+',1fr)'
  $('chips').classList.toggle('dense',size>9)
  $('lockedWidth').textContent=picks.length?picks.length+' locked':''
  $('center').textContent=center??'–'
  if(center!=null&&!liveMotion){
    const angle=-order.indexOf(center)*step
    rotation=angle+360*Math.round((rotation-angle)/360)
    $('pockets').style.transform='rotate('+rotation+'deg)'
  }
  for(const n of order){
    const el=$('n'+n)
    const angle=((order.indexOf(n)*step+rotation)%360+360)%360
    el.children[1].setAttribute('transform',angle>95&&angle<265?'rotate(180 0 -134)':'')
    el.classList.toggle('chosen',picks.includes(n))
    el.classList.toggle('target',center===n)
    el.lastElementChild.setAttribute('visibility',actual===n?'visible':'hidden')
  }
  $('chips').replaceChildren()
  for(let i=0;i<size;i++){
    const chip=document.createElement('span')
    chip.textContent=picks[i]??'·'
    chip.className=(picks.length&&picks[i]===center?'centre ':'')+(picks.length?'pick':'')+(picks[i]===actual?' landed':'')
    $('chips').append(chip)
  }
}
function show(title,reason,actual=null,key=''){
  $('verdict').textContent=title
  $('reason').textContent=reason
  $('actual').textContent=actual??'–'
  $('response').className=key
  void $('response').offsetWidth
  $('response').classList.add('reveal')
}
function plot(){
  const w=$('graph').clientWidth-43,h=66
  if(w<=0)return
  const now=samples.at(-1)?.t??0
  const top=Math.max(60,...samples.map(s=>Math.ceil(Math.max(Math.abs(s.ball),Math.abs(s.wheel))/30)*30))
  const grid=$('grid')
  grid.replaceChildren()
  for(let i=0;i<=3;i++){
    const y=10+i*h/3
    svg(grid,'line',{x1:29,x2:w+29,y1:y,y2:y,stroke:'#29404f'})
    svg(grid,'text',{x:0,y:y+4},top-i*top/3)
  }
  for(let i=0;i<=6;i++)svg(grid,'text',{x:29+w*i/6,y:93,'text-anchor':'middle'},i===6?'Now':(5*i-30)+'s')
  for(const key of ['wheel','ball']){
    let path='',lastT=-Infinity
    for(const s of samples){
      if(s[key]==null||s.still>3){lastT=-Infinity;continue}
      const x=29+w*(1-(now-s.t)/30),y=10+h*(1-Math.abs(s[key])/top)
      path+=(s.t-lastT>.8?'M':'L')+x+' '+y+'h0.01'
      lastT=s.t
    }
    $(key+'Path').setAttribute('d',path)
  }
}
let liveMotion=null,ballSample=null,paint=false,resultShown=false
function stopMotion(){
  liveMotion=ballSample=null
  $('liveBall').setAttribute('visibility','hidden')
  $('pockets').style.transition=''
}
function renderMotion(){
  paint=false
  const now=performance.now()
  if(!liveMotion||now-liveMotion.received>260){stopMotion();return}
  const m=liveMotion
  rotation=90+360*m.zero+m.rotor*6*Math.min(.09,(now-m.received)/1000)
  $('pockets').style.transition='none'
  $('pockets').style.transform='rotate('+rotation+'deg)'
  const ball=$('liveBall')
  if(ballSample&&now-ballSample.received<150){
    const b=ballSample
    const degrees=90+360*b.angle+b.speed*6*Math.min(.095,(now-b.received)/1000)
    ball.setAttribute('transform','rotate('+degrees+') translate(0 '+(b.seated?-113:-165)+')')
    ball.setAttribute('visibility','visible')
  }else ball.setAttribute('visibility','hidden')
  paint=true
  requestAnimationFrame(renderMotion)
}
function paintAstraScores(rows){
  const scored=rows.filter(r=>r.AstraLive!=null && r.actual!=null &&
    (r.liveTiming==='on_time'||r.liveTiming==='research'))
  for(const [id,kind] of [['timed','on_time'],['study','research']]){
    const s=statsFor(scored.filter(r=>r.liveTiming===kind),'AstraLive')
    $(id+'Hits').textContent=s.hits+'/'+s.n
    $(id+'Miss').textContent=s.n-s.hits
    $(id+'Rate').textContent=s.rate
    $(id+'Run').textContent=s.n?s.run:'–'
    $(id+'Max').textContent=s.n?s.peak:'–'
  }
  const bar=$('astraOutcome'),r=scored.at(-1)
  bar.hidden=!r
  if(!r){delete bar.dataset.key;return}
  const hit=statsFor([r],'AstraLive').hits===1
  const exact=r.actual===r.AstraLive
  const key=[r.spin,r.at,r.actual,r.AstraLive,r.width].join('/')
  $('astraBadge').textContent=(exact?'EXACT HIT':hit?'SECTOR HIT':'MISS')+' · '+r.actual
  $('astraSpin').textContent='Spin '+r.spin+' · '+(r.liveTiming==='on_time'?'On time':'Research')
  bar.dataset.result=exact?'exact':hit?'hit':'miss'
  if(hit && bar.dataset.key!==key && !window.matchMedia('(prefers-reduced-motion: reduce)').matches)
    bar.animate([{transform:'scale(.96)',opacity:.55},{transform:'scale(1)',opacity:1}],{duration:380,easing:'ease-out'})
  bar.dataset.key=key
}
function showLiveAstra(v){
  if(v.active)paintAstraScores([])
  if(v.research)paintAstraScores(v.research.rows)
  const title=$('liveAstraTitle'), timing=$('liveAstraTiming'), numbers=$('liveAstraNumbers')
  const card=$('liveAstraCard')
  if('active' in v || v.comparing===false || v.early ||
     (v.comparing && ['Paused','Standby'].includes(timing.textContent))){
    title.textContent='Astra Live'
    timing.textContent=v.active===false?'Standby':v.comparing===false?'Paused':'Waiting'
    numbers.textContent=v.active===false?'Capture stopped':v.comparing===false?'Enable Compare Astra':'Waiting for the next motion sample'
    card.dataset.at=''
  }
  const a=v.astraLive
  if(a){
    card.dataset.at=String(a.at)
    if(v.research?.rows.some(r=>r.at===a.at))card.dataset.settled=String(a.at)
    title.textContent=(card.dataset.settled===String(a.at)?'Last Astra':'Astra Live')+(a.centre==null?'':' · '+a.centre)
    const label={on_time:'On time',research:'Research only',waiting:'Computing…',late:'Too late'}[a.state]||a.state
    timing.textContent=label+(a.elapsed==null?'':' · '+Number(a.elapsed).toFixed(1)+'s')
    numbers.textContent=a.picks?.join('  ')||(a.state==='waiting'?'Processing live motion':'No sector returned')
  }
  if(v.verdict && card.dataset.at && (v.verdict.locked_s==null || Number(card.dataset.at)<=v.verdict.locked_s)){
    card.dataset.settled=card.dataset.at
    title.textContent=title.textContent.replace('Astra Live','Last Astra')
  }
}
function modelResult(id,r){
  const el=$(id)
  el.replaceChildren()
  if(!r){
    el.textContent='No verified result yet'
    el.dataset.result='waiting'
    delete el.dataset.key
    return
  }
  const key=[r.session,r.spin,r.step,r.actual,r.hit].join('/')
  const label=document.createElement('b')
  label.textContent=(r.hit?'HIT':'MISS')+' · '+r.actual
  el.dataset.result=r.hit?'hit':'miss'
  el.append(label,'Last scored · '+(r.step?'Step '+r.step+' · ':'')+'Spin '+r.spin)
  el.title='Scored pockets · '+r.picks.join(' ')
  if(r.hit && key!==el.dataset.key && !window.matchMedia('(prefers-reduced-motion: reduce)').matches)
    el.animate([{opacity:.5,transform:'scale(.97)'},{opacity:1,transform:'scale(1)'}],{duration:400})
  el.dataset.key=key
}
function miniResult(m){
  const previous=$('miniPrevious')
  previous.replaceChildren()
  const result=m?.result
  if(m?.latest!=null && m.latest!==result?.spin && m.skipped){
    modelResult('miniOutcome',null)
    $('miniOutcome').textContent='Spin '+m.latest+' · Unscored · no verified result'
    if(result)previous.textContent='Last scored · Spin '+result.spin+' · '+(result.hit?'HIT':'MISS')+' · '+result.actual
    previous.dataset.stale='true'
    return
  }
  previous.dataset.stale='false'
  modelResult('miniOutcome',result)
  if(!result)return
  for(const group of result.groups||[result.picks]){
    const tag=document.createElement('span')
    const hit=group.includes(result.actual)
    tag.dataset.result=hit?'hit':'miss'
    tag.textContent=group.join(' ')+' · '+(hit?'HIT':'MISS')
    previous.append(tag)
  }
}
function updatePanel(v){
  if(v.active){
    $('motionSummary').textContent=$('priorSummary').textContent=''
    modelResult('goalOutcome',null)
  }
  if(v.miniSectors || v.active){
    const m=v.miniSectors
    miniResult(m)
    $('miniGroups').replaceChildren()
    $('miniSample').textContent=m?.error?'Unavailable':m?m.n+' past results':'Waiting for grid'
    $('miniHistory').textContent=m?.error||'Waiting for readable history'
    $('miniHits').textContent=$('miniRun').textContent=''
    if(m?.groups){
      for(const g of m.groups){
        const line=document.createElement('div'),label=document.createElement('b')
        label.textContent=g.picks.join('  ')
        line.append(label,' × '+g.hits)
        $('miniGroups').append(line)
      }
      $('miniHistory').textContent='Past '+m.seen+'/'+m.n+' · Live '+m.total+' scored / '+m.skipped+' unscored'
      $('miniHits').textContent=m.hits+' hit · '+(m.total-m.hits)+' miss · '+ratio(m.hits,m.total)
      $('miniRun').textContent='Misses '+m.run+' / max '+m.peak
    }
  }
  if(v.goal180){
    const g=v.goal180
    modelResult('goalOutcome',g.result)
    $('goalTrial').dataset.failed=String(g.peak>2)
    $('goalStatus').textContent=g.error?'Unavailable':'Next '+g.step+'/180'
    $('goalNumbers').textContent=g.error||g.picks.join(' ')
    $('goalHits').textContent=g.error?'–':g.hits+' hit · '+(g.total-g.hits)+' miss · '+ratio(g.hits,g.total)
    $('goalRun').textContent=g.error?'–':'Scored run '+g.run+' / max '+g.peak
    $('goalLast').textContent=g.error?'':'Trial · '+g.total+' scored'
    $('goalBreaks').textContent=g.error?'':(g.skipped??'–')+' unscored · '+g.breaches+' runs over 2'
  }
  showLiveAstra(v)
  if('active' in v){
    $('astraBox').hidden=true
    $('astraPair').textContent='Waiting for paired results'
    $('astraStats').textContent=''
  }
  if(v.astraProgress){
    const p=v.astraProgress
    $('astraBox').hidden=false
    $('astraBox').classList.remove('hit')
    $('astraTime').textContent=p.pairs<5?p.pairs+' / 5 pairs':p.pairs+' pairs'
    $('astraCentre').textContent='–'
    $('astraState').textContent=p.reason
    $('astraState').dataset.result='waiting'
    $('astraSector').textContent=p.pairs<5?'Pair = verified spins >20s and <58s apart':'Needs recent result + 10–22s countdown'
    $('astraBox').title='Astra runs with the previous-spin forecast once enough recent measurements are available.'
  }
  if(v.astra&&comparing){
    const a=v.astra
    $('astraBox').hidden=false
    $('astraBox').classList.toggle('hit',['sector','exact'].includes(a.result))
    $('astraCentre').textContent=a.centre??'–'
    $('astraState').dataset.result=a.result==='miss'?'miss':['sector','exact'].includes(a.result)?'hit':'waiting'
    $('astraTime').textContent=a.pairs+' pairs · '+(a.elapsed==null?'…':a.elapsed.toFixed(1)+'s')
    $('astraState').textContent=a.result?({sector:'Sector hit',exact:'Exact hit',miss:'Miss',unverified:'Unverified'}[a.result]+(a.actual==null?'':' · '+a.actual)):({waiting:'Computing…',locked:'Locked',timeout:'Timed out',late:'Too late'}[a.state]||a.state)
    $('astraSector').textContent=a.picks?.join(' ')||('Math centre '+a.math+' · '+a.width+' pockets')
    $('astraBox').title='Compared with the previous-spin model. Only verified, on-time pairs count.'
  }
  if(v.paired){
    const p=v.paired
    $('astraPair').textContent=p.hits+' hit · '+(p.total-p.hits)+' miss · '+ratio(p.hits,p.total)+' · Math '+p.baseline+'/'+p.total
    $('astraStats').textContent='Miss run '+p.run+'/'+p.peak+' · Late '+p.late+' · Errors '+p.failed
    $('astraPair').title='Exact hits   Astra '+p.exact+' / Math '+p.baseExact
  }
  if('comparing' in v||'active' in v){
    comparing=!!v.comparing
    if(!comparing)$('astraBox').hidden=true
    $('compare').title='Send numeric history and live motion in up to two Astra requests per round. This setting is remembered across captures.'
    $('compare').disabled=!v.dealer
    $('compare').textContent=comparing?'Pause Astra':'Compare Astra'
    $('compare').classList.toggle('enabled',comparing)
  }
  if('active' in v||v.dealer){
    dealer=v.dealer||null
    const status=$('dealerStatus'),d=dealer
    const label=d?(d.alias||'Unassigned')+' · '+Math.floor(d.age/60)+' min':'Dealer'
    const inferred=d?.reason==='Likely handover'
    $('dealerSame').textContent=inferred?'Undo':'Same'
    $('dealerSame').title=inferred?'Same dealer returned · restore previous shift':'Keep current shift'
    status.textContent=inferred?'Likely change · '+d.alias:d?.reason?'Check dealer · '+(d.reason==='30 min check'?'30 min':d.reason==='Position changed'?'movement' :'RPM'):d&&!d.alias?(d.visible?'Dealer in view':'Dealer not visible'):label
    status.title=label+(d?.visible?' / In view':' / Not visible')+(d?.reason?' / '+d.reason+' / Confirm the same dealer or enter the new alias':'')
    status.classList.toggle('check',!!d?.reason)
    $('dealerName').disabled=$('dealerSet').disabled=$('dealerSame').disabled=!d
    $('dealerSame').hidden=!d?.reason
    if(!d)$('dealerName').value=''
    $('dealerName').placeholder=d?.alias?'New alias':'Dealer alias'
    if(d?.shift&&$('priorCenter').textContent==='-')$('priorInfo').textContent='New shift · need 5 pairs'
  }
  if(v.active||v.streaks){
    for(const k of ['motion','prior']){
      const el=$(k+'Run'),s=v.streaks?.[k]
      if(s?.hits!=null)$(k+'Summary').textContent=s.hits+' hit · '+(s.verified-s.hits)+' miss · '+ratio(s.hits,s.verified)+'  |  Run '+s.current+' / max '+s.longest
      el.textContent=s?.verified?s.current+' / '+s.longest:'-'
      el.classList.toggle('missing',!!s?.current)
      el.title=s?.verified?s.verified+' verified forecasts':'No verified forecasts'
    }
  }
  if(v.active||v.prior){
    const p=v.prior
    $('priorScore').dataset.result=p?.verdict==='miss'?'miss':['exact','sector'].includes(p?.verdict)?'hit':'waiting'
    if(p&&dealer?.shift&&p.shift!==dealer.shift&&p.verdict){
      $('priorCenter').textContent='-'
      $('priorPicks').textContent=$('priorScore').textContent=''
      $('priorInfo').textContent='New shift · need 5 pairs'
      return
    }
    $('priorCenter').textContent=p?.centre??'-'
    $('priorInfo').textContent=p?'From '+p.previous+' / '+Math.abs(p.rpm)+(p.liveRPM?' live RPM / ':' last RPM / ')+p.timer+'s':'Waiting for countdown'
    if(p?.training)$('priorInfo').textContent+=' · '+p.training+' pairs'
    $('priorPicks').textContent=p?p.picks.join('  '):''
    $('priorScore').textContent=p?(p.verdict?({exact:'Exact hit',sector:'Sector hit',miss:'Miss',unverified:'Unverified'}[p.verdict]+(p.actual==null?'':' '+p.actual)):'Locked'):''
    $('before').classList.toggle('matched',['exact','sector'].includes(p?.verdict))
  }
  if(v.active||v.spinStart||v.early){
    resultShown=false
    $('award').classList.remove('win')
  }
  if(v.motion){
    if(resultShown)return
    liveMotion={...v.motion,received:performance.now()}
    if(liveMotion.angle!=null)ballSample=liveMotion
    if(!paint)renderMotion()
    return
  }
  if(v.active===false||v.verdict||v.checking)stopMotion()
  if(v.verdict){
    resultShown=true
    const d=v.verdict
    if((d.verdict==='exact'||d.verdict==='sector')&&d.banner!=null&&!d.conflict){
      $('awardName').textContent=d.verdict==='exact'?'EXACT HIT':'SECTOR HIT'
      $('awardNumber').textContent=d.banner
      $('award').classList.add('win')
    }
  }
  if(v.active){
    samples=[];plot()
    v.counts={exact:0,sector:0,miss:0,unverified:0,skipped:0}
    $('segment').textContent='Scanning'
    $('detail').textContent='Awaiting spin'
    choose([])
    show('Finding the wheel','Waiting for overhead motion')
  }
  if(Number.isFinite(v.t)){
    if(samples.at(-1)?.t===v.t)return
    samples.push(v)
    samples=samples.filter(s=>s.t>=v.t-30)
    plot()
  }
  if(v.spinStart){
    $('segment').textContent='Spin '+v.spinStart
    $('dial').classList.add('tracking')
    $('detail').textContent='Sampling'
    choose([])
    show('Measuring motion','First 3 seconds of tracking')
  }
  if(v.early){
    $('segment').textContent='Early'
    $('detail').textContent=v.early.countdown?'Timer at lock '+v.early.countdown+'s':'Estimate'
    choose(v.early.picks)
    show(v.early.kind||'Early estimate','Ball '+Math.abs(v.early.current_rpm)+' / rotor '+Math.abs(v.early.wheel_rpm)+' RPM')
  }
  if(v.prediction){
    const p=v.prediction
    choose(p.picks||[])
    $('dial').classList.remove('tracking')
    $('detail').textContent=p.picks?'Locked':'No call'
    if(p.early)show('Early forecast locked',(p.kind||'Rear lap')+(p.countdown?' / timer '+p.countdown+'s at lock':' / time unconfirmed'))
    else show(p.picks?'Forecast locked':'Weak tracking',p.used+' ball samples · 3 s window')
  }
  if(v.checking){
    $('dial').classList.remove('tracking')
    show('Reading result','Checking the displayed number')
  }
  if(v.verdict){
    const d=v.verdict
    const titles={exact:'Exact hit',sector:'Sector hit',miss:'Miss',skipped:'No forecast',unverified:'Unverified'}
    choose(d.sector?d.sector.split(' ').map(Number):[],d.banner)
    $('detail').textContent=d.center==null?'No call':'Locked'
    $('dial').classList.remove('tracking')
    show(titles[d.verdict],d.conflict?'Wheel and banner disagree':d.banner==null?'No confirmed result':'Displayed result · Spin '+d.spin,d.banner,d.verdict)
  }
  if(v.counts){
    const c=v.counts
    for(const key of ['exact','sector','miss'])$(key).textContent=c[key]
    $('other').textContent=c.unverified+c.skipped
    $('total').textContent=(c.exact+c.sector+c.miss)+' scored'
  }
  if(v.active===false)$('dial').classList.remove('tracking')
}

let calendarLock=null,liveReply=null,labDensity=null,labData=null,labLock=null,labPage='Models'
function bindResearch(){
  const toggle=()=>{
    const open=$('labPane').hidden
    $('labPane').hidden=!open
    $('forecastPane').hidden=open
    $('labToggle').setAttribute('aria-expanded',String(open))
    if(open)paintLab()
  }
  $('labToggle').onclick=$('labBack').onclick=toggle
  document.querySelectorAll('[data-lab]').forEach(button=>button.onclick=()=>{
    labPage=button.dataset.lab
    $('labBody').scrollTop=0
    paintLab()
  })
  for(const id of ['labWindow','labScope','labView','labShift'])$(id).onchange=paintLab
}
function updateResearch(v){
  if(v.active){
    labData=null;labLock=null;labDensity=null;liveReply=null;calendarLock=null
    $('labView').value=$('labShift').value=''
  }
  if(v.active||v.early||v.active===false)$('labQuality').textContent='Experiment'
  if(v.research){
    labData=v.research
    const options=(id,items)=>{
      const el=$(id),old=el.value
      if(el.matches(':focus'))return
      while(el.options.length>1)el.remove(1)
      for(const [value,text] of items)el.add(new Option(text,String(value)))
      if(items.some(([k])=>String(k)===old))el.value=old
    }
    options('labView',[...new Set(labData.rows.map(r=>r.view))].map(k=>[k,k.replaceAll('_',' ')]))
    options('labShift',labData.events.map(([s,n],i)=>[s,(i+1)+' · '+n]))
  }
  if(v.panchang)calendarLock=v.panchang
  if(v.astraLive&&!(labDensity?.at>v.astraLive.at))liveReply=v.astraLive
  if(v.astra?.at>liveReply?.at)liveReply=null
  if(v.astraLive||v.astra||v.active){
    const a=liveReply
    const timing={on_time:'On time',research:'Research only',waiting:'Computing',late:'Too late'}
    const label=a?(timing[a.state]||a.state):'Waiting for ball'
    $('astraLive').textContent='Live '+(a?.centre!=null?a.centre+' / ':'')+label+(a?.elapsed!=null?' / '+fmt(a.elapsed)+'s':'')
    $('astraLive').title=a?.picks?.join(' ')||label
  }
  const densityChanged=v.astra&&(v.astra.at!==labDensity?.at||v.astra.state!==labDensity?.state||v.astra.result!==labDensity?.result)
  if(densityChanged)labDensity=v.astra
  if(v.researchLock){
    labLock=v.researchLock
    $('labQuality').textContent=labLock.quality+' signal'
    $('labQuality').title='Quality of last motion measurement, not prediction accuracy'
  }
  if((densityChanged||v.panchang||v.astraLive||v.active||v.research||v.researchLock||v.width)&&!$('labPane').hidden)paintLab()
}
function element(parent,kind,text,cls){
  const node=document.createElement(kind)
  if(cls)node.className=cls
  if(text!=null)node.textContent=text
  parent.append(node)
  return node
}
function card(title,accent=false){
  const c=element($('labBody'),'div',null,'labCard'+(accent?' accent':''))
  element(c,'h3',title)
  return c
}
function line(c,a,b,cls=''){
  const r=element(c,'div',null,'row')
  element(r,'span',a,cls)
  element(r,'b',b)
}
function table(c,headers,rows){
  const el=element(c,'table')
  ;[headers,...rows].forEach((row,i)=>{
    const tr=element(el,'tr')
    row.forEach(value=>{const cell=element(tr,i?'td':'th',value);cell.title=value})
  })
}
const labModels=['Motion','Math','Astra','Blend','Calibrated','Adaptive','Limited','Speed','AstraLive','LiveEarly']
const pocketDiff=(x,y)=>(order.indexOf(y)-order.indexOf(x)+55)%37-18
const fmt=(v,n=1)=>v==null||!Number.isFinite(v)?'–':v.toFixed(n)
const ratio=(a,n)=>n?(100*a/n).toFixed(1)+'%':'–'
const average=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:null
function statsFor(rows,name='Motion'){
  const sample=rows.filter(r=>r[name]!=null)
  let hits=0,exact=0,run=0,peak=0
  const errors=sample.map(r=>{
    const d=pocketDiff(r[name],r.actual)
    const ok=d>=-Math.floor((r.width-1)/2)&&d<=Math.floor(r.width/2)
    if(ok)hits++
    if(!d)exact++
    run=ok?0:run+1
    peak=Math.max(peak,run)
    return Math.abs(d)
  })
  return {n:sample.length,hits,exact,run,peak,rate:ratio(hits,sample.length),mae:fmt(average(errors))}
}
function chart(c,values,color,bar=false){
  const v=values.filter(Number.isFinite)
  if(!v.length){element(c,'p','Waiting for a usable trace');return}
  const lo=Math.min(0,...v),hi=Math.max(0.001,...v),step=226/values.length
  const g=svg(c,'svg',{viewBox:'0 0 266 72',role:'img','aria-label':'Measurements in chronological order'})
  const y=n=>5+56*(hi-n)/(hi-lo)
  for(const n of [hi,lo]){
    svg(g,'text',{x:0,y:y(n)+4},fmt(n,hi-lo<5?2:0))
    svg(g,'path',{d:'M35 '+y(n)+'h228',stroke:'#354e62'})
  }
  if(lo<0)svg(g,'path',{d:'M35 '+y(0)+'h228',stroke:'#8298ac'})
  let prev=null
  values.forEach((n,i)=>{
    if(!Number.isFinite(n)){prev=null;return}
    const x=36+(i+.5)*step
    if(prev&&!bar)svg(g,'line',{x1:prev.x,y1:prev.y,x2:x,y2:y(n),stroke:color,'stroke-width':1.4})
    const mark=bar?svg(g,'rect',{x:x-step*.36,y:Math.min(y(n),y(0)),width:step*.72,height:Math.max(1,Math.abs(y(n)-y(0))),rx:1,fill:n>0?'#f6b979':color}):svg(g,'circle',{cx:x,cy:y(n),r:2.25,fill:color})
    svg(mark,'title',{},fmt(n,2))
    prev={x,y:y(n)}
  })
}
function sevenStats(rows,key,width){
  let run=0,peak=0,failed=0,hits=0,n=0
  for(const r of rows){
    if(r[key]==null)continue
    const d=key==='individual'?0:pocketDiff(r[key],r.actual)
    const hit=key==='individual'?r.individual.slice(0,width).includes(r.actual):d>=-Math.floor((width-1)/2)&&d<=Math.floor(width/2)
    run=hit?0:run+1
    if(run>=7)failed++
    if(hit)hits++
    peak=Math.max(run,peak)
    n++
  }
  return {n,run,peak,failed,hits,windows:Math.max(0,n-6)}
}
function sevenCard(width){
  const c=card('Hit within seven · '+width+' pockets',true)
  const rows=labData.rows.filter(r=>r.width===12)
  const keys=['Math','Astra','Limited','individual','Motion','Blend','Calibrated','Adaptive','Speed','AstraLive','LiveEarly']
  const stats=keys.map(k=>sevenStats(rows,k,width))
  const alerts=keys.flatMap((k,i)=>stats[i].run>=7?[(k==='individual'?'Any '+width:k)+' ('+stats[i].run+')']:[])
  if(alerts.length)element(c,'p','Seven misses reached by '+alerts.join(', ')).style.color='#ff998d'
  table(c,['Trial','Hits','Now','Peak','Failed / total'],keys.map((k,i)=>{
    const q=stats[i]
    return [k==='individual'?'Any '+width:k,q.hits+'/'+q.n+(q.n?' ('+(100*q.hits/q.n).toFixed(1)+'%)':''),q.n?q.run:'–',q.n?q.peak:'–',q.windows?q.failed+'/'+q.windows:'–']
  }))
  element(c,'p',rows.length+' verified 12-pocket rounds. Each model counts only its scored picks. Eight misses fail two overlapping windows. Skipped and unverified rounds are excluded.')
}
function modelView(rows){
  let c=card('Forecast performance',true)
  table(c,['Model','Hits','Rate','Exact','Miss run'],labModels.map(k=>{
    const q=statsFor(rows,k)
    return [k,q.hits+'/'+q.n,q.rate,q.exact,q.n?q.run+' / '+q.peak:'–']
  }))
  element(c,'p','Hits include exact. Miss run shows current / longest for each model in this selection.')
  element(c,'p','Limited moves the math centre by up to two pockets. Use Limited vs Math to compare the same rounds.')
  c=card('Recent results')
  table(c,['Model','10','25','50','100'],labModels.map(name=>[name,...[10,25,50,100].map(n=>{
    const z=rows.filter(r=>r[name]!=null)
    return z.length<n?'–':statsFor(z.slice(-n),name).rate
  })]))
  element(c,'p','Each column uses the last N scored calls. A dash means fewer than N calls.')
  c=card('Distance from result')
  table(c,['Model','Mean error','Last pick','Actual'],labModels.map(name=>{
    const last=rows.filter(r=>r[name]!=null).at(-1)
    return [name,statsFor(rows,name).mae,last?.[name]??'–',last?.actual??'–']
  }))
  element(c,'p','Shortest distance around the wheel, in pockets.')
  c=card('Last 10 motion calls')
  table(c,['Spin','Pick','Actual','Offset','Clock'],rows.slice(-10).reverse().map(r=>{
    const gap=pocketDiff(r.Motion,r.actual)
    return [r.spin,r.Motion,r.actual,(gap>0?'+':'')+gap,r.tick==null?'–':r.tick+'s']
  }))
  element(c,'p','Positive offsets run clockwise. Clock is the countdown read at lock.')
}
function launchPanel(rows,width,filtered){
  const scored=rows.filter(r=>r.launch)
  const live=!filtered&&labLock?.width===width&&labLock.launch
  const last=scored.at(-1)
  const m=live||last?.launch
  if(!filtered&&labData.traces?.length){
    const raw=card('Rear rim sightings',true)
    const g=svg(raw,'svg',{viewBox:'0 0 260 61',role:'img','aria-label':'Recent rear rim traces'})
    svg(g,'path',{d:'M 12 52 Q 130 -25 248 52',stroke:'#42647a','stroke-width':6,fill:'none'})
    const dots=labData.traces.slice(-12)
    const dot=(angle,color,r,opacity)=>{
      const u=Math.sin(angle*Math.PI/180)/.9
      svg(g,'circle',{cx:130+118*u,cy:13.5+38.5*u*u,r,opacity,fill:color})
    }
    dots.forEach((t,i)=>{
      dot(t.angle,'#64f2da',3,.25+.75*(i+1)/dots.length)
      if(t.hold!=null)dot(t.hold,'#ffbd65',5,1)
    })
    const q=dots.at(-1)
    line(raw,'Latest trace at '+fmt(q.at)+'s',rpm(q.rpm))
    element(raw,'p','Mint shows first movement. Gold marks possible holds. Multiple traces may belong to one spin. '+(q.zero?'Green reference recorded.':'Green zero unseen.'))
  }
  const c=card('Ball start and release',true)
  if(!m){element(c,'p','Waiting for a visible starting trace.');return}
  const view=live?(labLock.view||m.view):last.view
  const wide=view==='wide_view'
  const pos=angle=>{
    const a=(angle+(wide?90:0))*Math.PI/180
    return {cx:130+82*Math.sin(a),cy:92-76*Math.cos(a)}
  }
  const g=svg(c,'svg',{viewBox:'0 0 260 180',role:'img','aria-label':'Ball starting positions in camera coordinates'})
  svg(g,'ellipse',{cx:130,cy:92,rx:82,ry:76,fill:'#0b1924',stroke:'#325362','stroke-width':10})
  for(let i=0;i<36;i++)svg(g,'circle',{...pos(i*10),r:1,fill:'#7393a3'})
  const samples=scored.filter(r=>r.view===view).slice(-25)
  for(const r of samples)svg(g,'circle',{...pos(r.launch.angle),r:3,fill:'#94a8fa',opacity:.62})
  svg(g,'circle',{...pos(m.angle),r:5,fill:'#65efd3',stroke:'#092028'})
  if(m.hold!=null)svg(g,'circle',{...pos(m.hold),r:7,fill:'none',stroke:'#ffc477','stroke-width':3})
  const text=(y,t,color,size)=>svg(g,'text',{x:130,y,'text-anchor':'middle',fill:color,'font-size':size},t)
  text(77,m.crossing?'TIMED CROSSING':m.hold==null?'FIRST MOTION':'POSSIBLE HOLD','#a5bccb',10)
  text(100,fmt(m.hold??m.angle,1)+'°',m.hold==null?'#65efd3':'#ffc477',20)
  text(119,rpm(m.rpm),'#bfced7',10)
  line(c,live?'Latest lock':'Last plotted spin '+last.spin,(view||'unknown').replaceAll('_',' '))
  line(c,m.crossing?'Mint / timing line':'Mint / first motion',fmt(m.angle)+'°')
  line(c,'Gold / possible hold',m.hold==null?'Unseen':fmt(m.hold)+'° for '+fmt(m.dwell,2)+'s')
  line(c,'Offset from green zero',fmt(m.phase)+'°')
  line(c,'Relative speed',rpm(m.relative))
  element(c,'p','Violet dots show recent first sightings from this view. Angles are camera-relative. A possible hold needs a stationary spot followed by movement.')
  const hit=(p,r)=>Array.isArray(p)?p.includes(r.actual):(()=>{
    const d=pocketDiff(p,r.actual)
    return d>=-Math.floor((width-1)/2)&&d<=Math.floor(width/2)
  })()
  const panel=card('Start adjustment',true)
  table(panel,['Model','Base','New','Hits / calls'],[...labModels,'individual'].map(k=>{
    const subset=scored.filter(r=>r.launch.base[k]!=null&&r.launch.version===m.version)
    const hits=key=>subset.filter(r=>hit(r.launch[key][k],r)).length
    const display=p=>Array.isArray(p)?p.length+' picks':p??'-'
    return [k==='individual'?'Any '+width:k,display(m.base[k]),display(m.adjusted[k]),subset.length?hits('base')+' to '+hits('adjusted')+' / '+subset.length:'-']
  }))
  if(m.adjusted.individual)element(panel,'p','Adjusted numbers '+m.adjusted.individual.join('  '))
  const matched=scored.filter(r=>r.launch.version===m.version)
  element(panel,'p','Local adjustments compare matched rounds from this version. '+matched.filter(r=>r.tick>=2).length+' of '+matched.length+' showed at least 2 seconds on the clock. Original picks stay locked.')
  const runs=card('Matched miss streaks',true)
  const metrics=(list,key,k)=>{
    let peak=0,run=0,failed=0
    for(const r of list){
      run=hit(r.launch[key][k],r)?0:run+1
      peak=Math.max(peak,run)
      if(run>=7)failed++
    }
    return {peak,failed}
  }
  const columns=[...labModels,'individual'].flatMap(k=>{
    const list=matched.filter(r=>r.launch.base[k]!=null&&r.launch.adjusted[k]!=null)
    if(!list.length)return []
    const a=metrics(list,'base',k),b=metrics(list,'adjusted',k)
    return [[k==='individual'?'Any '+width:k,list.length,a.peak+' to '+b.peak,
      list.length>=7?a.failed+' to '+b.failed:'-']]
  })
  if(columns.length)table(runs,['Model','Calls','Peak','Fails'],columns)
  else element(runs,'p','Waiting for paired results.')
  element(runs,'p','Original to adjusted. Each seven consecutive scored misses adds one failure. Gaps without a paired result are excluded.')
  line(runs,'Possible holds',matched.filter(r=>r.launch.hold!=null).length+' / '+matched.length)

}
function trackingView(rows){
  const last=rows.at(-1),recent=rows.slice(-25)
  let c=card('First observed ball speed · RPM',true)
  chart(c,recent.map(r=>r.ball==null?null:Math.abs(r.ball)),'#6cedd2')
  element(c,'p','Up to 25 spins, oldest first. The first visible pass may follow release.')
  c=card('Change in speed · RPM/s')
  for(const [name,key] of [['Ball','ballSlope'],['Rotor','wheelSlope']]){
    line(c,name+' · last spin',fmt(last?.[key],2))
    chart(c,recent.map(r=>r[key]),'#66ddc9',true)
  }
  element(c,'p','Negative means slowing. Gaps have too little tracking data. Slopes use the later camera segment.')
  c=card('Motion signal quality')
  table(c,['Signal','Calls','Misses','Hit rate'],['Strong','Moderate','Limited','Unknown'].map(k=>{
    const q=statsFor(rows.filter(r=>r.quality===k))
    return [k,q.n,q.n-q.hits,q.rate]
  }))
  element(c,'p','Signal reflects trace length, green-zero freshness and countdown coverage. It is not a probability of winning.')
  c=card('Camera breakdown')
  const views=[...new Set(rows.map(r=>r.view))]
  table(c,['View','Calls','Hit rate','Error'],views.map(v=>{
    const q=statsFor(rows.filter(r=>r.view===v))
    return [v.replaceAll('_',' '),q.n,q.rate,q.mae]
  }))
  element(c,'p','Latest tracked camera '+(last?.camera??'–')+' · apparent tilt '+(last?.tilt||'–')+'°')
  c=card('Rim exit and landing')
  const drops=rows.filter(r=>r.drop!=null)
  line(c,'Inward traces',drops.length+' / '+rows.length)
  if(drops.length){
    table(c,['Spin','Inward','Final','Offset','Bend'],drops.slice(-6).reverse().map(r=>[r.spin,r.drop,r.actual,r.scatter,fmt(r.deviation)+'°']))
  }
  line(c,'Last rim pocket / result',(last?.last??'–')+' / '+(last?.actual??'–'))
  element(c,'p','Inward is the pocket under a possible inward trace. Bend measures deviation from the previous path. Neither confirms contact with a deflector.')
}
function dealerView(rows){
  let c=card('Shift comparison',true)
  const groups=labData.events.map(([start,name])=>[name,rows.filter(r=>r.shift===start)]).filter(([,g])=>g.length)
  for(const [name,g] of groups.slice().reverse()){
    const q=statsFor(g)
    line(c,name,q.hits+' / '+q.n+'  ·  '+q.rate)
    const calls=g.filter(r=>r.ball!=null)
    const avg=key=>fmt(average(calls.map(r=>Math.abs(r[key]))))
    element(c,'p','Ball '+avg('ball')+' RPM · rotor '+avg('wheel')+' RPM')
    element(c,'p','Ball CW '+calls.filter(r=>r.ball>0).length+' · CCW '+calls.filter(r=>r.ball<0).length+' · longest miss run '+q.peak)
  }
  element(c,'p','Auto labels indicate possible handovers. Use Undo if the same dealer returns.')
  c=card('First sighting · degrees')
  const values=rows.filter(r=>r.release!=='').slice(-25)
  chart(c,values.map(r=>Number(r.release)),'#c2acff')
  element(c,'p','Camera-relative first angle, not the exact point of release. Compare within the same camera view.')
  c=card('Results by shift and model')
  for(const [name,g] of groups.slice().reverse()){
    element(c,'b',name)
    table(c,['Model','Hits','Rate','Peak'],labModels.map(k=>{
      const q=statsFor(g,k)
      return [k,q.hits+'/'+q.n,q.rate,q.n?q.peak:'–']
    }))
  }
  c=card('Motion misses by speed')
  table(c,['Ball RPM','Calls','Misses','Run peak'],[[0,40],[40,60],[60,80],[80,Infinity]].map(([a,b])=>{
    const q=statsFor(rows.filter(r=>r.ball!=null&&Math.abs(r.ball)>=a&&Math.abs(r.ball)<b))
    return [b===Infinity?'80+':a+'–<'+b,q.n,q.n-q.hits,q.peak]
  }))
  element(c,'p','Run peaks use only calls in each speed band.')
  c=card('Motion misses by direction')
  table(c,['Rotor','Calls','Misses','Hit rate'],[1,-1].map(dir=>{
    const q=statsFor(rows.filter(r=>r.wheel*dir>0))
    return [dir>0?'CW':'CCW',q.n,q.n-q.hits,q.rate]
  }))
}
function paintLab(){
  document.querySelectorAll('[data-lab]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.lab===labPage)))
  const body=$('labBody'),scroll=body.scrollTop
  body.replaceChildren()
  if(!labData){element(body,'p','Waiting for the research tracker…');return}
  const width=Number($('width').value)
  let rows=labData.rows.filter(r=>r.width===width)
  const view=$('labView').value,shift=$('labShift').value
  rows=rows.filter(r=>(!view||view===r.view)&&(!shift||Number(shift)===r.shift))
  switch($('labScope').value){
    case 'matched':rows=rows.filter(r=>labModels.slice(0,4).every(k=>r[k]!=null));break
    case 'timed':rows=rows.filter(r=>r.tick>0);break
    case 'limited':rows=rows.filter(r=>r.Limited!=null&&r.Math!=null);break
    case 'trials':rows=rows.filter(r=>r.Adaptive!=null);break
  }
  const n=Number($('labWindow').value)
  if(n)rows=rows.slice(-n)
  element(body,'div',rows.length+' verified · '+width+' pockets · '+labData.excluded+' unscored in session','labCaption')
  const trial=labData.calendarTrial
  const local=calendarLock||trial?.latest
  if(labPage==='Models'&&local&&!view&&!shift){
    const c=card('Panchangam / Electronic City',true)
    line(c,local.lockIST.slice(11,19)+' IST',local.hora+' Hora')
    element(c,'p',[local.vara,local.tithi,local.nakshatra,local.yoga,local.karana,local.period].join(' / '))
    line(c,'Calendar centre',local.panchang)
    element(c,'b',local.panchang15)
    line(c,'Motion + calendar',local.motionPanchang)
    element(c,'b',local.motionPanchang15)
    if(trial?.n)for(const [key,label] of [['history','History'],['clock','Clock'],['panchang','Calendar'],['motion','Motion'],['motionPanchang','Combined']])line(c,label,trial.hits[key]+' / '+trial.n)
    element(c,'p','Independent 15-pocket trial. Totals cover all scored calls in this session. No established timing advantage.')
  }
  if(labPage==='Models'&&liveReply&&liveReply.width===width&&!view&&!shift){
    const c=card('GPT-6.3 Astra Live',true)
    const a=liveReply
    line(c,'Live response',a.state==='on_time'?'Within countdown':a.state==='research'?'Research only':a.state)
    if(a.picks)element(c,'b',a.picks.join('  '))
    const verified=labData.rows.find(r=>r.at===a.at&&r.AstraLive!=null)
    if(verified&&a.picks)line(c,'Verified result',verified.actual+' / '+(verified.actual===a.centre?'Exact':a.picks.includes(verified.actual)?'Sector hit':'Miss'))
    line(c,'Clock at request',a.timer?a.timer+' seconds':'Unknown')
    line(c,'Response time',a.elapsed!=null?fmt(a.elapsed,2)+'s':'Waiting')
    const paired=rows.filter(r=>r.AstraLive!=null&&r.Astra!=null)
    for(const k of ['Astra','AstraLive']){
      const q=statsFor(paired,k)
      line(c,k==='Astra'?'Early':'Live',q.hits+' / '+q.n+' hits')
    }
    element(c,'p','AstraLive counts verified responses before the result. LiveEarly requires at least one second left on the estimated clock. The early forecast stays locked.')
  }
  if(labPage==='Models'&&labDensity?.density&&labDensity.width===width&&!view&&!shift){
    const {centre,picks,training,weights}=labDensity.density
    const c=card('Limited · latest trial',true)
    const actual=labDensity.actual
    line(c,'Math '+labDensity.math+' → Limited '+centre,actual==null?(labDensity.result||'Locked'):(picks.includes(actual)?'Hit':'Miss')+' · '+actual)
    const g=svg(c,'svg',{viewBox:'0 0 259 50',role:'img','aria-label':'Relative pocket weights in wheel order'})
    const peak=Math.max(...weights)
    weights.forEach((w,i)=>{
      const height=45*w/peak
      const bar=svg(g,'rect',{x:i*7,y:47-height,width:5.6,height,rx:1,fill:order[i]===centre?'#ffc480':picks.includes(order[i])?'#68ebd2':'#436277'})
      svg(bar,'title',{},'Pocket '+order[i])
    })
    element(c,'p','Limited sector')
    element(c,'b',picks.join('  '))
    if(width===12){
      const narrow=picks.slice(2,10)
      element(c,'p','Inner 8'+(actual==null?'':narrow.includes(actual)?' \u00b7 Hit':' \u00b7 Miss'))
      element(c,'b',narrow.join('  '))
    }
    if(labDensity.density.individual){
      const single=labDensity.density.individual
      element(c,'p','Individual picks'+(actual==null?'':single.includes(actual)?' · Hit':' · Miss'))
      element(c,'b',single.join('  '))
    }
    element(c,'p',training+' earlier rounds · relative weights only. Centre stays within two pockets of Math.')
  }
  if(labPage==='Models'&&width===12){sevenCard(12);sevenCard(8)}
  if(labLock&&labLock.width===width&&!view&&!shift){
    const c=card('Latest trial · '+fmt(labLock.at,0)+'s into capture')
    const r=element(c,'div',null,'row')
    element(r,'span',labLock.quality+' signal','labBadge '+labLock.quality.toLowerCase())
    element(r,'span',labLock.countdown==null?'Clock unknown':labLock.countdown+'s at lock')
    line(c,'Calibrated centre',labLock.Calibrated??'Learning')
    line(c,'Adaptive centre',labLock.Adaptive==null?'No call':labLock.Adaptive+' · '+labLock.choice)
    if(labLock.Speed!=null){
      line(c,'Speed centre',labLock.Speed+' / '+labLock.samples+' similar rounds')
      const i=order.indexOf(labLock.Speed)
      element(c,'b',Array.from({length:width},(_,k)=>order[(i+k-Math.floor((width-1)/2)+37)%37]).join('  '))
      line(c,'Ball vs rotor',rpm(labLock.relative))
      line(c,'Ball at lock',rpm(labLock.ball))
      line(c,'Rotor at lock',rpm(labLock.rotor))
      line(c,'Shift baseline',labLock.baseline==null?'Learning':labLock.baseline+' RPM')
    }
    if(labLock.drag!=null){
      line(c,'Drag · '+(labLock.liveDrag?'live + history':'history'),fmt(labLock.drag,3)+' /s')
      line(c,'Rotor · '+(labLock.liveBrake?'live + history':'history'),fmt(labLock.rotorSlope,2)+' RPM/s')
    }
    element(c,'p',labLock.training+' comparable rounds · experimental only')
  }
  if(labPage==='Tracking')launchPanel(rows,width,view||shift||$('labScope').value!=='all')
  if(!rows.length)element(body,'p','No verified calls for this filter yet.')
  else if(labPage==='Models')modelView(rows)
  else if(labPage==='Tracking')trackingView(rows)
  else dealerView(rows)
  body.scrollTop=scroll
}

