// ブラウザーなしでも本文の成立条件と従来評価を確認する。
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const read=name=>fs.readFileSync(path.join(__dirname,'..',name),'utf8');
const html=read('pace.html');
const data=JSON.parse(html.match(/<script[^>]*id="theory-data"[^>]*>([\s\S]*?)<\/script>/)[1]);
const ctx=vm.createContext({data});
for(const name of ['race-context.js','pace-ratings.js','pace-forecast.js'])vm.runInContext(read(name),ctx);
const run=(code, input)=>{
  ctx.input=input;
  return JSON.parse(vm.runInContext('JSON.stringify('+code+')',ctx));
};
const build=t=>run('PaceForecast.build(RaceContext.normalize(input),data)',t);
const tokyo={course:'ooi2000',raceId:'tokyoDaishoten',formation:'tanki',pace:'H',shape:'lull',
  event:'early',bias:'front',tb:'flat',going:'heavy',clock:'standard'};
test('東京大賞典: 前有利でも仕掛ける中団と後方は条件付き',()=>{
  const f=build(tokyo);
  assert.deepEqual(f.verdicts,[
    ['有利になりやすい脚質','先行'],['条件次第','逃げ・中団（動く1頭）・後方'],['不利になりやすい脚質','']
  ]);
  assert.match(f.pick,/無理なく先行.*長い直線で脚を持続/);
  assert.match(f.tips.join(''),/進出後の余力/);
  assert.match(f.reason,/脚抜き・砂の抵抗も断定しない/);
  assert.match(f.basic.join(''),/単騎Hは想定.*追走負荷と前との差/);
  assert.match(f.basic.join(''),/独立した裏づけではない/);
  assert.match(f.tips.join(''),/緩みで前との差を縮められるか/);
  assert.match(f.tips.join(''),/応戦しない場合.*仕掛けを待つ馬.*複数馬の連鎖は別想定/);
  assert.equal(f.ref,null);
});
test('H一定型とH中緩み型のまくりの条件は区別する',()=>{
  const lull=build({...tokyo,event:'makuri'});
  const steady=build({...tokyo,event:'makuri',shape:'steady'});
  assert.match(lull.tips.join(''),/後方からまくる馬.*緩みで前との差を縮め/);
  assert.doesNotMatch(steady.tips.join(''),/緩みで前との差を縮め/);
  assert.notEqual(lull.reason,steady.reason);
  const base=build({...tokyo,event:'base'});
  assert.doesNotMatch(base.tips.join(''),/複数馬の連鎖/);
});
test('108通りで従来2軸値、4脚質、仕掛け対象と本文を検証',()=>{
  let n=0;
  for(const p of data.patterns)for(const event of ['base','early','makuri'])for(const bias of ['none','front','closer']){
    const t={...p,event,bias};
    const f=build(t);
    assert.deepEqual(f.rows,run('PaceRatings.evaluate(RaceContext.normalize(input))',t));
    for(const row of f.rows)assert.equal(f.verdicts.filter(([,v])=>v.includes(row.style)).length,1);
    if(event!=='base'){
      assert.doesNotMatch(f.verdicts[0][1],/動く1頭/);
      assert.match(f.tips.join(''),/同じ脚質の全馬には適用しない/);
    }
    if(bias==='front')assert.doesNotMatch(f.verdicts[0][1],/後方/);
    assert.doesNotMatch(JSON.stringify(f),/undefined|NaN/);
    n++;
  }
  assert.equal(n,108);
});
