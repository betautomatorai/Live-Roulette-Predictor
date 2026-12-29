const fs=require('node:fs'),assert=require('node:assert'),vm=require('node:vm')
const src=fs.readFileSync('toolbar.cjs','utf8'),nodes={}
function element(){return {dataset:{},replaceChildren(){this.children=[];this.textContent=''},append(...args){this.children.push(...args)}}}
const $=id=>nodes[id]??=element()
const env={$,document:{createElement:element},window:{matchMedia:()=>({matches:true})}}
vm.runInNewContext(src.slice(src.indexOf('function modelResult('),src.indexOf('function updatePanel(')),env)
const result={spin:105,hit:0,actual:0,picks:[2,25,8,23],groups:[[2,25],[8,23]]}
env.miniResult({result,latest:105,skipped:20})
assert.equal($('miniOutcome').dataset.result,'miss')
env.miniResult({result,latest:115,skipped:30})
assert.match($('miniOutcome').textContent,/115.*Unscored/)
assert.match($('miniPrevious').textContent,/105.*MISS.*0/)
assert.equal($('miniPrevious').children.length,0)
env.miniResult({result:{...result,spin:116,actual:8,hit:1},latest:116,skipped:30})
assert.equal($('miniOutcome').dataset.result,'hit')
assert.equal($('miniPrevious').children[1].dataset.result,'hit')
