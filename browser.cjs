const {app,BrowserWindow,WebContentsView,ipcMain,shell,session,powerSaveBlocker}=require('electron')
const path=require('node:path'), fs=require('node:fs'), readline=require('node:readline')
const {spawn}=require('node:child_process')
const {performance}=require('node:perf_hooks')
const test=false
const root=__dirname
const base=app.isPackaged?process.resourcesPath:root
const engine=path.join(base,'engine')
const runtime=path.join(base,app.isPackaged?'runtime':'.build','python')
const dataDir=path.join(app.getPath('appData'),'WheelLab-Research')
fs.mkdirSync(dataDir,{recursive:true})
app.setPath('userData',dataDir)
fs.mkdirSync(path.join(dataDir,'sessions'),{recursive:true})
const workerEnv={...process.env,WHEELLAB_DATA:dataDir}

const production=!process.argv.includes('--self-test')
if(production&&!app.requestSingleInstanceLock())app.quit()
if(process.argv.includes('--self-test')){
  app.disableHardwareAcceleration()
  app.setPath('userData',fs.mkdtempSync(path.join(app.getPath('temp'),'wheel-ui-')))
  process.on('uncaughtException',err=>{console.error(err);app.exit(1)})
}
app.setName('WheelLab Research')
app.setAppUserModelId('org.wheellab.research')
app.commandLine.appendSwitch('disable-background-timer-throttling')
app.commandLine.appendSwitch('disable-renderer-backgrounding')
app.commandLine.appendSwitch('disable-backgrounding-occluded-windows')
const safe={nodeIntegration:false,contextIsolation:true,sandbox:true,webSecurity:true,backgroundThrottling:false}
let win,view,web,worker,clock,block,waiting=false,busy=false,ending=false,closeAfter=false
let sectorWidth=7
let lastData=0
let goal180=null
let last=0,flags=0,loop=null,loaded=false,started=0,stats=[],recent='',lastPaint=0
let display=[],metrics={},reloadState='idle',history=[],lastCounts=null
function emit(v){
  if(v.active){display=[];history=[];metrics={};lastCounts=null;reloadState='idle';recent=''}
  if(v.frames)metrics=v
  if(v.counts)lastCounts=v.counts
  if(v.goal180)goal180=v.goal180
  if(v.t!=null){
    history.push(v)
    while(history.length>240||history[0]?.t<v.t-30)history.shift()
  }
  if(v.spinStart||v.early)display=[]
  if(v.spinStart||v.early||v.verdict||v.prediction||v.checking)display.push(v)
  if(v.note?.startsWith('Trackers reloaded'))reloadState='applied'
  if(v.note?.startsWith('Reload failed'))reloadState='failed'
  if(win&&!win.isDestroyed())win.webContents.send('state',v)
}
const {dialog}=require('electron')
const aiMode=path.join(dataDir,'ai-mode.txt')
function provider(){
  try{return fs.readFileSync(aiMode,'utf8').trim()}catch{return 'off'}
}
async function connectAI(){
  const result=await dialog.showMessageBox(win,{type:'question',title:'WheelLab · Connect AI',message:'Motion review · '+provider(),
    detail:'Optional. Ask Astra sends up to six numeric motion summaries. Your own account limits or API charges apply. Sign in with the official Codex CLI or set OPENAI_API_KEY before starting WheelLab. Disconnect disables reviews without signing you out of Codex.',
    buttons:['Cancel','Use Codex','Sign in with Codex','Use API key','Disconnect'],defaultId:0,cancelId:0})
  function save(name){fs.writeFileSync(aiMode,name);emit({note:'Motion reviews · '+name})}
  if(result.response===4)return save('off')
  if(result.response===3){
    if(!workerEnv.OPENAI_API_KEY)return emit({note:'Set OPENAI_API_KEY in your environment and restart WheelLab.'})
    return save('api')
  }
  if(![1,2].includes(result.response))return
  const args=[path.join(engine,'ai_review.py')]
  if(result.response===2)args.push('--login')
  const cli=spawn(path.join(runtime,'python.exe'),args,{cwd:dataDir,env:workerEnv,windowsHide:true,stdio:'ignore'})
  cli.on('error',()=>emit({note:'Cannot start sign-in.'}))
  cli.on('exit',code=>{
    if(code===0)save('codex')
    else emit({note:code===2?'Install Codex CLI on PATH first.':'Check Codex login in your terminal.'})
  })
}
function valid(input){
  try{const u=new URL(input);return ['https:','http:'].includes(u.protocol)&&!u.username&&!u.password}catch{return false}
}
function go(input){
  let url=String(input).trim()
  if(!url)return
  if(!/^[a-z][a-z0-9+.-]*:\/\//i.test(url))url='https://'+url
  if(!valid(url))return emit({note:'Enter an HTTP or HTTPS page address.'})
  web.loadURL(url).catch(()=>emit({note:'Page unavailable. Check the address and connection.'}))
}
function layout(){
  const [w,h]=win.getContentSize()
  view.setBounds({x:0,y:94,width:w-Math.round(Math.min(440,Math.max(304,w*.28))),height:Math.max(1,h-266)})
}
function finish(){
  if(ending||!worker)return
  ending=true
  if(!web.isDestroyed())web.endFrameSubscription()
  clearInterval(clock);clearTimeout(loop)
  if(block!=null){powerSaveBlocker.stop(block);block=null}
  worker.stdin.end()
  emit({note:'Finishing the current segment…'})
}
function submit(frame,child){
  if(worker!==child||ending||!waiting||frame.isEmpty())return
  const t=performance.now()
  if(frame.getSize().width>1600)frame=frame.resize({width:1600,quality:'good'})
  const buf=frame.toJPEG(92)
  const header=Buffer.alloc(16)
  header.writeUInt32LE(buf.length);header.writeUInt32LE(flags|(sectorWidth<<8),4);header.writeDoubleLE((t-started)/1000,8)
  flags=0;last=t;waiting=false
  child.stdin.write(header);child.stdin.write(buf)
}
function drive(){
  if(busy||!waiting||!worker||ending)return
  clearTimeout(loop)
  loop=setTimeout(async()=>{
    if(!waiting||busy||ending||!worker)return
    busy=true
    const child=worker
    try{
      const frame=await web.capturePage(undefined,{stayAwake:true,stayHidden:true})
      submit(frame,child)
    }catch(e){if(!ending)emit({note:'Waiting for browser frames. Check playback.'})}
    finally{busy=false;if(waiting&&!ending)drive()}
  },Math.max(2,(performance.now()-lastSubscription<450?145:30)-(performance.now()-last)))
}
let lastSubscription=0
function start(){
  if(worker||!loaded)return
  last=started=performance.now();lastPaint=started;ending=false;waiting=false;flags=0
  const child=spawn(path.join(runtime,'python.exe'),['-u',path.join(engine,'browser_worker.py'),test?'--test':'--live'],{cwd:dataDir,env:workerEnv,windowsHide:true,stdio:['pipe','pipe','pipe']})
  worker=child
  lastSubscription=0
  web.beginFrameSubscription(false,frame=>{
    const now=performance.now()
    lastSubscription=now
    if(!busy&&waiting&&now-last>25&&!ending)submit(frame,child)
  })
  block=powerSaveBlocker.start('prevent-app-suspension')
  lastData=Date.now()
  emit({active:true,mainWatch:true,note:'Scanning the browser page only. No video saved.',phase:'Finding wheel',frames:0,rounds:0,ball:null,wheel:null})
  child.stdin.on('error',()=>{})
  child.stderr.on('data',d=>{if(test)console.error(d.toString())})
  child.on('error',()=>emit({note:'Cannot launch the WheelLab Python environment.'}))
  readline.createInterface({input:child.stdout}).on('line',line=>{
    let v
    try{v=JSON.parse(line)}catch{return}
    if(v.ready){waiting=true;drive();return}
    if(v.folder&&/^\d{8}-\d{6}-\d+$/.test(v.folder))recent=v.folder
    if(v.folder&&!test&&!child.reportStarted&&!v.finished){
      child.reportStarted=true
      const report=spawn(path.join(runtime,'pythonw.exe'),[path.join(engine,'live_analysis.py'),recent,'--watch'],{cwd:dataDir,env:workerEnv,windowsHide:true,stdio:'ignore'})
      report.on('error',()=>emit({note:'Analysis report unavailable. Capture continues.'}))
      report.unref()
    }
    if(test&&v.note)console.log(v.note)
    if(v.frames){
      lastPaint=performance.now()
      if(test)stats.push({...v,min:win.isMinimized()})
    }
    emit(v)
  })
  clock=setInterval(()=>{
    if(!ending&&worker===child&&Date.now()-lastData>=300000){
      closeAfter=true
      finish()
      if(recent){
        try{fs.writeFileSync(path.join(dataDir,'sessions',recent,'auto-stop.json'),
          JSON.stringify({reason:'No wheel data for five minutes',lastData,stopped:Date.now()}))}catch{}
      }
      // Allow normal EOF handling and final log flush before handling a stuck worker.
      const deadline=setTimeout(()=>{if(worker===child&&ending)child.kill()},15000)
      child.once('close',()=>clearTimeout(deadline))
      return
    }
    if(performance.now()-lastPaint>3500)emit({phase:'Frames stalled',ball:null,wheel:null,note:'No recent page frames. Verify that the stream is playing.'})
  },1000)
  child.once('close',code=>{
    finish();worker=null;ending=false;waiting=false
    emit({active:false,phase:'Paused',note:code?'Tracker exited. Check the Python installation.':'Capture stopped. Numeric logs saved.',ball:null,wheel:null})

    if(closeAfter)win.destroy()
  })
}
app.whenReady().then(async()=>{
  win=new BrowserWindow({width:1280,height:860,minWidth:1040,minHeight:700,show:false,backgroundColor:'#0d1720',autoHideMenuBar:true,
    icon:path.join(root,'research.ico'),title:'WheelLab Research',webPreferences:{...safe,preload:path.join(root,'toolbar.cjs')}})
  win.webContents.on('will-navigate',e=>e.preventDefault())
  win.webContents.setWindowOpenHandler(()=>({action:'deny'}))
  const isolated=session.fromPartition('wheellab-volatile',{cache:false})
  isolated.setPermissionRequestHandler((wc,perm,cb)=>cb(false))
  isolated.setPermissionCheckHandler(()=>false)
  isolated.on('will-download',e=>e.preventDefault())
  view=new WebContentsView({webPreferences:{...safe,session:isolated}})
  win.contentView.addChildView(view);web=view.webContents
  web.setAudioMuted(true)
  web.on('will-navigate',(e,url)=>{if(!valid(url))e.preventDefault()})
  web.setWindowOpenHandler(({url})=>{if(valid(url))setImmediate(()=>go(url));return {action:'deny'}})
  web.on('did-navigate',(_,url)=>{
    loaded=valid(url)||test
    emit({url:valid(url)?url:'',loaded})
  })
  web.on('did-fail-load',(_,code,description,url,main)=>{if(main&&code!==-3)emit({note:'Navigation failed. '+description})})
  web.on('render-process-gone',()=>{finish();emit({note:'The page closed unexpectedly. Reload it to continue.'})})
  win.on('resize',layout);layout()
  win.on('close',e=>{if(worker){e.preventDefault();closeAfter=true;finish()}})
  win.on('closed',()=>{if(!web.isDestroyed())web.close();app.quit()})
  ipcMain.on('action',(e,action,arg)=>{
    if(e.sender!==win.webContents||e.senderFrame!==win.webContents.mainFrame)return
    if(action==='capture-data'&&worker&&!ending)lastData=Date.now()
    if(action==='width'&&Number.isInteger(arg)&&arg>=5&&arg<=18)sectorWidth=arg
    if(action==='go')go(arg)
    if(action==='back'&&web.navigationHistory.canGoBack())web.navigationHistory.goBack()
    if(action==='forward'&&web.navigationHistory.canGoForward())web.navigationHistory.goForward()
    if(action==='reload')web.reload()
    if(action==='start')start()
    if(action==='stop')finish()
    if(action==='report'){
      const html=path.join(dataDir,'analysis',recent,'live.html')
      if(recent&&fs.existsSync(html))shell.openPath(html)
      else emit({note:'The report is generated after the first segment closes.'})
    }
    if(action==='logs')shell.openPath(path.join(dataDir,'sessions',recent))
    if(action==='trackers'&&worker){flags|=1;reloadState='queued';emit({note:'Reload queued for the next camera break.'})}
    if(action==='ai-settings')connectAI().catch(()=>emit({note:'Connection preferences unavailable.'}))
    if(action==='ask'&&worker&&provider()==='off')return emit({note:'Use Connect AI to enable numeric reviews.'})
    if(action==='ask'&&worker){flags|=2;emit({note:'Requesting a numeric Astra review…'})}
    if(action==='sound'){web.setAudioMuted(!web.isAudioMuted());emit({muted:web.isAudioMuted()})}
  })
  await win.loadFile(path.join(root,'toolbar.html'))
  if(!production){
    const ui=await win.webContents.executeJavaScript("Boolean(document.querySelector('#miniSectors') && document.querySelector('#width').options.length===14)")
    const check=require('node:child_process').spawnSync(path.join(runtime,'python.exe'),[path.join(engine,'browser_worker.py'),'--self-test'],{cwd:dataDir,env:workerEnv,encoding:'utf8',timeout:50000,windowsHide:true})
    if(!ui||check.status!==0)console.error('Smoke test failed',ui,check.status,check.stderr)
    app.exit(ui && check.status===0?0:1)
    return
  }
  await web.loadFile(path.join(root,'welcome.html'))
  win.show()
})
