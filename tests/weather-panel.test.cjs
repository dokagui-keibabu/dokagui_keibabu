'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const api=require('../weather-reference.js');
const {venueOf,mm,summary,createController,weatherIcon,monthOf}=require('../weather-panel.js');
test('all 12 shared courses have a mapped forecast and observation location',()=>{
  const context=vm.runInNewContext(fs.readFileSync(__dirname+'/../race-context.js','utf8')+'\nRaceContext.courses');
  assert.equal(Object.keys(context).length,12);
  for(const course of Object.keys(context))assert.ok(Object.hasOwn(api.venues,venueOf(course)),course);
  assert.deepEqual(api.venues.ooi,['130000','130010','東京地方','44166','羽田','44','0371','a1']);
});
test('rainfall total explicitly distinguishes partial and missing observations',()=>{
  assert.deepEqual(summary({observed:[{mm:0},{mm:1.5},{mm:null}]}),{total:'1.5 mm',coverage:'2/3日',complete:false});
  assert.deepEqual(summary({observed:[{mm:null}]}),{total:'未取得',coverage:'0/1日',complete:false});
  assert.deepEqual(summary({observed:[{mm:0}]}),{total:'0.0 mm',coverage:'1/1日',complete:true});
  assert.equal(mm(null),'未取得');
});
test('changing course/date clears stale data; late responses cannot overwrite current venue',async()=>{
  const calls=[],pending=[],view=[];
  const update=createController({...api,load(args){calls.push(args);return new Promise(resolve=>pending.push(resolve));}},{
    clear(){view.push('clear');},loading(v){view.push('loading '+v);},show(r){view.push(r);},error(){view.push('error');}
  });
  const t='2026-12-29',a=update('nakayama2000',t),b=update('ooi2000',t);
  pending[1]('ooi');await b;pending[0]('nakayama');await a;
  assert.deepEqual(view,['loading nakayama','loading ooi','ooi']);
  await update('ooi2000',t);assert.equal(calls.length,2);
  const c=update('ooi2000','2026-12-30');await update('',t);pending[2]('stale');await c;
  assert.equal(view.at(-1),'clear');
  assert.deepEqual(calls[2],{venue:'ooi',target:'2026-12-30'});
});
test('same venue refreshes only on explicit request or date change',async()=>{
  let calls=0;const view={clear(){},loading(){},show(){},error(){}};
  const update=createController({...api,async load(){calls++;return {}; }},view);
  await update('nakayama1200','2026-12-29');await update('nakayama2500','2026-12-29');
  assert.equal(calls,1);await update('nakayama2500','2026-12-29',true);assert.equal(calls,2);
});

test('天気の実際の文言からアイコンを表示し、未取得を晴れにしない',()=>{
 assert.equal(weatherIcon('晴れ'),'☀️');assert.equal(weatherIcon('くもり 時々 雨'),'☁️ ☔️');
 assert.equal(weatherIcon('雪 のち 晴れ'),'❄️ ☀️');assert.equal(weatherIcon(null),'—');
 assert.equal(monthOf('2027-01-04'),'1');assert.equal(monthOf('2026-12-29'),'12');assert.equal(monthOf(''),null);
});
