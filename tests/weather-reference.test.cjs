'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {venues,forecast,daily,latest,observationRange,load}=require('../weather-reference.js');
const now=new Date('2026-12-27T12:00:00+09:00');
const times=['2026-12-27T06:00:00+09:00','2026-12-27T12:00:00+09:00','2026-12-27T18:00:00+09:00','2026-12-28T00:00:00+09:00'];
function sample(v){return [{reportDatetime:'2026-12-27T05:00:00+09:00',timeSeries:[
  {timeDefines:[times[0],times[3]],areas:[{area:{code:v[1]},weathers:['晴れ','曇り']}]},
  {timeDefines:times,areas:[{area:{code:v[1]},pops:['10','40','90','20']}]}]}];}
test('all venues match explicit JMA areas; no forecast for wrong date',()=>{
  assert.equal(Object.keys(venues).length,9);
  for(const v of Object.values(venues)){
    const r=forecast(sample(v),v,'2026-12-27',now);
    assert.equal(r.summary,'晴れ');assert.deepEqual(r.periods,[{start:6,end:12,pop:10},{start:12,end:18,pop:40},{start:18,end:24,pop:90}]);assert.equal(r.rain_mm,undefined);
    assert.equal(forecast(sample(v),v,'2026-12-29',now),null);
  }
  const v=venues.nakayama,x=sample(v);x[0].reportDatetime='2026-12-27T17:00:00+09:00';assert.equal(forecast(x,v,'2026-12-27',now),null);
});
function cell(textContent,colSpan=1,tagName='TD'){return {textContent,colSpan,tagName};}
function parser(heading,rows){return class {parseFromString(){return {querySelectorAll:()=>[{textContent:heading}],querySelector:()=>({querySelectorAll:()=>rows.map(cells=>({cells}))})};}};}
test('AMeDAS rainfall column, station/month validation, missing not zero',()=>{
  const rows=[[cell('日',1,'TH'),cell('降水量',3,'TH')],[cell('1'),cell('0.0')],[cell('2'),cell('///')],[cell('3'),cell('4.5')],[cell('4'),cell('0.0]')]];
  const p=parser('船橋（千葉県)　2026年12月（日ごとの値）　主な要素',rows);
  assert.deepEqual(daily('',venues.nakayama,'2026-12',p),{'2026-12-01':0,'2026-12-02':null,'2026-12-03':4.5,'2026-12-04':null});
  assert.deepEqual(daily('',venues.tokyo,'2026-12',p),{});
  assert.deepEqual(daily('',venues.nakayama,'2026-11',p),{});
});
test('weather observatory rainfall column follows pressure columns',()=>{
  const p=parser('京都（京都府)　2026年12月（日ごとの値）',[[cell('日',1,'TH'),cell('気圧(hPa)',2,'TH'),cell('降水量(mm)',3,'TH')],[cell('1'),cell('999.9'),cell('1000'),cell('4.0')],[cell('2'),cell('999.9'),cell('1000'),cell('--')]]);
  assert.deepEqual(daily('',venues.kyoto,'2026-12',p),{'2026-12-01':4,'2026-12-02':0});
});
test('observation range only completed dates; actual prior date and fallback distinguished',()=>{
  assert.deepEqual(observationRange('2026-12-27','2026-12-26','2026-12-27'),{dates:['2026-12-26'],confirmed:true,truncated:false});
  const sat=observationRange('2026-12-26','2026-12-20','2026-12-26');
  assert.equal(sat.dates.length,6);assert.equal(sat.dates.at(-1),'2026-12-25');
  const fallback=observationRange('2026-12-28',undefined,'2026-12-27');assert.equal(fallback.dates.length,7);assert.equal(fallback.dates.at(-1),'2026-12-26');assert.equal(fallback.confirmed,false);
  const capped=observationRange('2026-12-27','2025-12-26','2026-12-27');assert.equal(capped.dates.length,31);assert.equal(capped.truncated,true);
});
test('latest: verified timestamps and observation quality; no invented zero',()=>{
  const raw={'20261227115000':{precipitation1h:[1.5,0],precipitation24h:[99,1]},'20261227121000':{precipitation1h:[123,0]}};
  assert.deepEqual(latest(raw,'2026-12-27T11:50:00+09:00',now),{asOf:'2026-12-27T11:50:00+09:00',h1:1.5,h24:null});
  assert.equal(latest(raw,'2026-12-27T12:10:00+09:00',now),null);
});
test('offline returns marked unavailable, never inferred rainfall',async()=>{
  const old=global.fetch;global.fetch=async()=>{throw Error('offline');};
  try{
    const r=await load({venue:'tokyo'},now);assert.equal(r.verified,false);assert.equal(r.forecast,null);assert.equal(r.latest,null);assert.equal(r.observed.length,7);assert.ok(r.observed.every(x=>x.mm===null));
  }finally{global.fetch=old;}
});
