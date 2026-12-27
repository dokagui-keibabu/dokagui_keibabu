const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
class Node{constructor(){this.children=[];this.textContent='';this.value='';this.events={};}append(...x){this.children.push(...x);}replaceChildren(...x){this.children=x;this.textContent='';}addEventListener(n,fn){this.events[n]=fn;}text(){return this.textContent+this.children.map(c=>c.text()).join(' ');}}
(async()=>{
 const ids=new Map(),doc={getElementById:id=>{if(!ids.has(id))ids.set(id,new Node());return ids.get(id);},createElement:t=>new Node()};
 doc.getElementById('surface').value='芝';doc.getElementById('cutoff').value='13';
 const ctx=vm.createContext({document:doc,URL,console});
 vm.runInContext(fs.readFileSync(path.join(__dirname,'../_research/tb-observations-preview.html'),'utf8').match(/<script>([\s\S]+)<\/script>/)[1],ctx);
 const inner=id=>doc.getElementById(id).text();
 assert.match(inner('objective'),/未確認/);
 if(process.argv[2]){
  const text=fs.readFileSync(process.argv[2],'utf8');
  doc.getElementById('file').files=[{size:text.length,text:async()=>text}];await doc.getElementById('file').events.change();
  assert.match(inner('meta'),/12R/);
  if(JSON.parse(text).previous_meeting){
   assert.match(inner('previous'),/2026-12-26/);assert.match(inner('previous'),/芝｜全6R/);assert.match(inner('previous'),/3\/6/);assert.match(inner('previous'),/8\/18/);assert.match(inner('previous'),/降水 0mm/);assert.doesNotMatch(inner('previous'),/ダート｜全5R/);
   doc.getElementById('cutoff').value='1';doc.getElementById('cutoff').events.change();assert.match(inner('previous'),/芝｜全6R/);assert.match(inner('objective'),/未確認/);
   doc.getElementById('surface').value='ダート';doc.getElementById('surface').events.change();assert.match(inner('previous'),/ダート｜全5R/);assert.match(inner('previous'),/9\/15/);assert.doesNotMatch(inner('previous'),/芝｜全6R/);
   doc.getElementById('surface').value='芝';doc.getElementById('surface').events.change();doc.getElementById('cutoff').value='13';doc.getElementById('cutoff').events.change();
  }
  assert.match(inner('side'),/見解が分かれる/);
  doc.getElementById('cutoff').value='11';doc.getElementById('cutoff').events.change();
  assert.match(inner('objective'),/2\/3/);assert.match(inner('objective'),/3\/9/);
  assert.doesNotMatch(inner('races'),/11R/);
  assert.match(inner('news'),/14:05/);
  doc.getElementById('cutoff').value='6';doc.getElementById('cutoff').events.change();
  assert.doesNotMatch(inner('news'),/14:05/);
  assert.match(inner('news'),/11:57/);
  doc.getElementById('surface').value='ダート';doc.getElementById('surface').events.change();
  assert.doesNotMatch(inner('news'),/石神/);
  assert.match(inner('news'),/湿ったダート/);
 }
 doc.getElementById('file').files=[{size:2,text:async()=>'{}'}];await doc.getElementById('file').events.change();
 assert.match(inner('error'),/読み込み不可/);assert.match(inner('objective'),/未確認/);assert.match(inner('previous'),/未取得/);
 console.log('TB preview DOM substitute checks passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
