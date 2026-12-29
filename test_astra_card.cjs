const fs=require('node:fs'),assert=require('node:assert'),vm=require('node:vm')
const src=fs.readFileSync('toolbar.cjs','utf8'), nodes={}
let flashes=0
const $=id=>nodes[id]??={dataset:{},animate(){flashes++}}
const env={$,window:{matchMedia:()=>({matches:false})}}
vm.runInNewContext(src.match(/const order=\[.*\]/)[0]+'\n'+src.slice(src.indexOf('const pocketDiff='),src.indexOf('function chart('))+src.slice(src.indexOf('function paintAstraScores'),src.indexOf('function showLiveAstra')),env)
const rows=[]
function push(actual,AstraLive,liveTiming='research'){
  rows.push({actual,AstraLive,liveTiming,spin:rows.length+1,width:8})
  env.paintAstraScores(rows)
}
push(0,0)
assert.equal($('astraBadge').textContent,'EXACT HIT · 0')
push(19,26)
assert.equal($('astraBadge').textContent,'SECTOR HIT · 19')
env.paintAstraScores(rows)
assert.equal(flashes,2)
push(4,26)
push(20,0)
push(0,0,'on_time')
push(0,null)
push(0,0,'late')
assert.equal($('studyRun').textContent,2)
push(32,0)
assert.equal($('studyRun').textContent,0)
assert.equal($('studyMax').textContent,2)
assert.equal($('studyHits').textContent,'3/5')
assert.equal($('timedHits').textContent,'1/1')
if(process.argv[2]){
  const records=JSON.parse(fs.readFileSync(0,'utf8').replace(/^\uFEFF/,''))
  env.paintAstraScores(records)
  console.log(Object.fromEntries(Object.entries(nodes).map(([k,v])=>[k,v.textContent])))
}
