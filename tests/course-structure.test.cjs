const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const root=path.join(__dirname,'..');
const read=name=>fs.readFileSync(path.join(root,name),'utf8');
const html=read('course_tb.html');
const ctx=vm.createContext({});
vm.runInContext(read('race-context.js'),ctx);
vm.runInContext(html.slice(html.indexOf('const structureRows={'),html.indexOf('const rainStudy=')),ctx);
const keys=vm.runInContext('Object.keys(RaceContext.courses)',ctx);
const rows=vm.runInContext('structureRows',ctx);
test('全12コースの7項目に明示的な基本構造評価がある',()=>{
  assert.equal(keys.length,12);
  assert.deepEqual(Object.keys(rows).sort(),Array.from(keys).sort());
  for(const key of keys){
    assert.equal(rows[key].length,7,key);
    for(const [rating,reason] of rows[key]){
      assert.match(rating,/^(有利|やや有利|標準|やや不利|不利)$/);
      assert.ok(reason.length>0&&reason.length<=65,key+': '+reason);
    }
  }
});
test('各コースの構造差を反映し、生成ガイドもツール原本と同一',()=>{
  assert.equal(rows.nakayama2500[2][0],'不利');
  assert.equal(rows.ooi2000[2][0],'標準');
  assert.equal(rows.nakayama1200[2][0],'やや有利');
  assert.equal(rows.ooi2000[4][0],'有利');
  assert.equal(rows.urawa2000[6][0],'不利');
  for(const key of keys){
    const [,venue,distance]=key.match(/^([a-z]+)(\d+)$/);
    const [file]=fs.readdirSync(path.join(root,'courses')).filter(f=>f.startsWith(venue+'-')&&f.endsWith('-'+distance+'.html'));
    const expected=vm.runInContext('structureBias('+JSON.stringify(key)+')',ctx);
    assert.ok(read('courses/'+file).includes('<section>'+expected+'</section>'),key);
    assert.match(expected,/馬場・展開・能力差は含めない/);
    assert.match(expected,/点数への加算なし/);
  }
});
