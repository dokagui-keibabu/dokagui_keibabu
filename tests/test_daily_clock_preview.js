/* Offline DOM substitute: no network, no official result fixtures in repository. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
class Node {
 constructor(tag='div'){this.tag=tag;this.children=[];this.textContent='';this.value='';this.events={};}
 append(...x){this.children.push(...x);}
 replaceChildren(...x){this.children=x;this.textContent='';}
 addEventListener(name,fn){this.events[name]=fn;}
 text(){return this.textContent+this.children.map(c=>c.text()).join(' ');}
}
(async()=>{
 const ids=new Map(),doc={getElementById:id=>{if(!ids.has(id))ids.set(id,new Node());return ids.get(id);},createElement:t=>new Node(t)};
 doc.getElementById('surface').value='芝';doc.getElementById('cutoff').value='13';
 const ctx=vm.createContext({document:doc,URL,console});
 const source=fs.readFileSync(path.join(__dirname,'../_research/daily-clock-preview.html'),'utf8').match(/<script>([\s\S]+)<\/script>/)[1];
 vm.runInContext(source,ctx);
 const inner=id=>doc.getElementById(id).text();
 assert.match(inner('dataLabel'),/架空/);
 assert.match(inner('races'),/レコードタイ/);
 assert.match(inner('summary'),/混在/);
 doc.getElementById('cutoff').value='11';doc.getElementById('cutoff').events.change();
 assert.doesNotMatch(inner('races'),/レコードタイ/);
 assert.match(inner('summary'),/かかる/);
 assert.match(inner('rangeNote'),/振り返り/);
 doc.getElementById('surface').value='ダート';doc.getElementById('surface').events.change();
 assert.match(inner('races'),/確定レースなし/);
 assert.match(inner('summary'),/ありません/);
 // Optionally verify a private locally acquired snapshot; not a repository fixture.
 if(process.argv[2]){
  const text=fs.readFileSync(process.argv[2],'utf8');
  doc.getElementById('surface').value='芝';
  doc.getElementById('file').files=[{size:text.length,text:async()=>text}];
  await doc.getElementById('file').events.change();
  assert.match(inner('dataLabel'),/JRA公式/);
  assert.match(inner('metadata'),/確定 12\/12R/);
  assert.match(inner('races'),/2:33.0/);
  assert.match(inner('races'),/37.0秒/);
  assert.match(inner('races'),/基準.*不足/);
  doc.getElementById('cutoff').value='11';doc.getElementById('cutoff').events.change();
  assert.doesNotMatch(inner('races'),/2:33.0/);
 }
 doc.getElementById('file').files=[{size:2,text:async()=>'{}'}];
 await doc.getElementById('file').events.change();
 assert.match(inner('loadError'),/読み込み不可/);assert.match(inner('dataLabel'),/架空/);
 console.log('DOM substitute checks passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
