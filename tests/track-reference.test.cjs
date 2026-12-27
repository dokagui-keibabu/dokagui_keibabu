'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const test=require('node:test'),path=require('node:path');
const base=path.join(__dirname,'..');
const source=fs.readFileSync(path.join(base,'track-reference.js'),'utf8');
const helpers=require('../track-reference.js');
const at=new Date('2026-12-27T12:00:00+09:00'),day='2026-12-27',prev='2026-12-26';
const stamp=day+'T10:00:00+09:00';
const jra='https://www.jra.go.jp/keiba/baba/';
const result='https://www.jra.go.jp/datafile/seiseki/';
const yes={schema:1,status:'ready',updated_at:stamp,meetings:[]};
function example(){
  const axis={total:6,compared:5,faster:0,standard:1,slower:4,verdict:'かかる'};
  const g={date:prev,as_of:stamp,source_url:result,time:axis,last3f:axis,
    position:{races:6,known:18,front:10,middle:5,back:3,rule:'3着以内馬を4角順位で分類（試験用）'}};
  const meeting={venue:'nakayama',date:day,schedule_source:result,weather:{as_of:stamp,source_url:'https://www.jma.go.jp/',forecast:{date:day,summary:'晴れ（試験）',rain_mm:0}},
    surfaces:{turf:{going:{date:day,value:'稍重',as_of:stamp,source_url:jra},cushion:{date:day,value:8.9,as_of:stamp,source_url:jra},previous:g,
      articles:[{venue:'nakayama',surface:'turf',topic:'内外TB',view_type:'観測',viewpoint:'試験記者',observed_date:prev,published_at:stamp,reviewed_at:stamp,publisher:'試験媒体',title:'試験記事',summary:'試験用の見解',url:'https://sports.yahoo.co.jp/example'}]},
      dirt:{going:{date:day,value:'重',as_of:stamp,source_url:jra},moisture:{date:day,goal:12.1,corner:13.2,as_of:stamp,source_url:jra}}}};
  return {...yes,meetings:[meeting,{venue:'nakayama',date:'2026-12-28',schedule_source:result}]};
}
test('JST day boundary, valid schedules and source URL',()=>{
  assert.equal(helpers.jstDate(new Date('2026-01-01T14:59:59Z')),'2026-01-01');
  assert.equal(helpers.jstDate(new Date('2026-01-01T15:00:00Z')),'2026-01-02');
  assert.equal(helpers.validFeed({schema:1,status:'unconfigured',meetings:[]},at).length,0);
  assert.equal(helpers.validFeed(example(),at).length,2);
  assert.throws(()=>helpers.validFeed({...yes,updated_at:'2026-12-28T00:00:00+09:00'},at));
  assert.throws(()=>helpers.validFeed({...yes,meetings:[{venue:'nakayama',date:'2026-02-30',schedule_source:result}]},at));
  assert.equal(helpers.sourceURL('https://www.jra.go.jp.evil.test/a'),null);
  assert.equal(helpers.sourceURL('https://name@www.jra.go.jp/a'),null);
  assert.equal(helpers.sourceURL('javascript:alert(1)'),null);
});
test('meeting selected automatically and override only for same venue',()=>{
  const items=example().meetings;
  assert.equal(helpers.selectMeeting(items,'nakayama',day).meeting.date,day);
  assert.equal(helpers.selectMeeting(items,'nakayama',day,'2026-12-28').meeting.date,'2026-12-28');
  assert.equal(helpers.selectMeeting(items,'nakayama','2026-12-25').meeting.date,day);
  assert.equal(helpers.selectMeeting(items,'nakayama','2026-12-30').meeting.date,'2026-12-28');
  assert.equal(helpers.selectMeeting(items,'hanshin',day).meeting,null);
  assert.equal(helpers.selectMeeting(items,'nakayama','2027-02-10').meeting,null);
});
test('counts validated; empty comparisons never considered flat',()=>{
  assert.ok(helpers.validSummary({total:6,compared:5,faster:0,standard:1,slower:4,verdict:'かかる'},12));
  assert.ok(!helpers.validSummary({total:6,compared:0,faster:0,standard:0,slower:0,verdict:'標準'},12));
  assert.ok(!helpers.validSummary({total:6,compared:6,faster:4,standard:4,slower:0,verdict:'速い'},12));
  assert.ok(helpers.validSummary({total:6,compared:0,faster:0,standard:0,slower:0,verdict:'判定保留'},12));
});
class N {
  constructor(tag='div',text=''){this.tag=tag;this.textContent=text;this.children=[];this.dataset={};this.events={};this.value='';this.classList={add:()=>{}};}
  append(...xs){for(const n of xs){n.parent=this;this.children.push(n);}}
  after(n){const p=this.parent; if(!p)throw Error('no parent');n.parent=p;p.children.splice(p.children.indexOf(this)+1,0,n);}
  replaceChildren(...xs){this.children=[];this.textContent='';this.append(...xs);}
  closest(){return this.parent;}
  querySelector(tag){return this.all().find(n=>n.tag===tag)||null;}
  get isConnected(){return true;}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(n=>n!==this);}
  addEventListener(k,fn){this.events[k]=fn;}
  text(){return this.textContent+this.children.map(n=>n.text()).join(' ');}
  all(){return [this,...this.children.flatMap(n=>n.all())];}
}
async function simulate(pace,feed,provider){
  const root=new N(),ids=new Map(),listeners={};
  const names=pace?['courseChoice','going','cushion','dirtInputs','tb','bias','clock','finish']:['course','going','cushion','dirt-observation','tb','tag-position-none','tag-clock-none','tag-finish-none'];
  for(const id of names){const parent=new N('label'),x=new N('input');root.append(parent);parent.append(x);ids.set(id,x);}
  const course=ids.get(pace?'courseChoice':'course');course.value='nakayama2000';ids.get('going').value='good';ids.get('tb').value='flat';
  const doc={getElementById:k=>ids.get(k)||null,createElement:t=>new N(t),createTextNode:t=>new N('#text',t),addEventListener:(k,fn)=>listeners[k]=fn};
  class FixedDate extends Date{constructor(...args){super(...(args.length?args:[at.getTime()]));}static now(){return at.getTime();}}
  let data=feed;const ctx=vm.createContext({document:doc,Date:FixedDate,Intl,URL,console,RaceContext:{courses:{nakayama2000:[],nakayama1200:[],hanshin1600:[],sonoda1400:[],urawa2000:[],nagoya2000:[]},isDirt:k=>['nakayama1200','sonoda1400','urawa2000','nagoya2000'].includes(k)},fetch:async()=>data instanceof Error?Promise.reject(data):{ok:true,json:async()=>data},setInterval:()=>{},queueMicrotask,DKWeatherReference:provider});
  vm.runInContext(source,ctx);listeners.DOMContentLoaded();
  await new Promise(r=>setImmediate(r));
  const val=k=>root.all().find(n=>n.dataset.trackReference===k);
  const change=v=>{course.value=v;listeners.change();};
  return {root,ids,val,change,feed:v=>data=v,refresh:async()=>{await val('date').all().find(n=>n.textContent==='情報を更新').onclick();await new Promise(r=>setImmediate(r));}};
}
for(const pace of [false,true])test((pace?'pace':'course')+' displays reference independently of user inputs',async()=>{
  const x=await simulate(pace,example());
  assert.match(x.val('date').text(),/2026\/12\/27/);
  assert.match(x.val('date').text(),/配信データ更新/);assert.match(x.val('date').text(),/配信済みデータの再読込/);
  assert.match(x.val('going').text(),/稍重/);assert.match(x.val('going').text(),/晴れ（試験）/);
  assert.match(x.val('cushion').text(),/8.9/);
  assert.match(x.val('time').text(),/6競走中 5競走/);
  assert.match(x.val('position').text(),/前方 10頭/);
  assert.match(x.val('tb').text(),/試験用の見解/);
  assert.equal(x.ids.get('going').value,'good');assert.equal(x.ids.get('tb').value,'flat');
  x.change('nakayama1200');
  assert.match(x.val('going').text(),/重/);assert.equal(x.val('cushion').hidden,true);
  assert.match(x.val('moisture').text(),/12.1%/);assert.doesNotMatch(x.val('tb').text(),/試験用の見解/);
  x.change('hanshin1600');assert.match(x.val('going').text(),/未取得/);assert.doesNotMatch(x.val('going').text(),/稍重/);
  x.change('nakayama2000');x.feed(new Error('offline'));await x.refresh();
  assert.match(x.val('date').text(),/取得に失敗/);assert.doesNotMatch(x.val('date').text(),/配信データ更新/);assert.match(x.val('time').text(),/未取得/);assert.doesNotMatch(x.val('time').text(),/かかる/);
});
test('future observations and wrong surface never display', async()=>{
  const f=example();f.meetings[0].surfaces.turf.going.as_of='2026-12-27T14:00:00+09:00';
  f.meetings[0].surfaces.turf.articles[0].surface='dirt';
  f.meetings[0].surfaces.turf.previous.as_of='2026-12-25T10:00:00+09:00';
  const x=await simulate(true,f);
  assert.match(x.val('going').text(),/未取得/);assert.doesNotMatch(x.val('tb').text(),/試験用の見解/);
  assert.match(x.val('time').text(),/未取得/);
});
test('public feed contains no data by default',()=>{
  const f=JSON.parse(fs.readFileSync(path.join(base,'track-reference-data.json'),'utf8'));
  assert.deepEqual(f,{schema:1,status:'unconfigured',updated_at:null,meetings:[]});
  for(const name of ['course_tb.html','pace.html']){
    const html=fs.readFileSync(path.join(base,name),'utf8');
    assert.equal((html.match(/src="track-reference.js"/g)||[]).length,1);
    assert.equal((html.match(/href="track-reference.css"/g)||[]).length,1);
  }
});

test('live weather independent of schedule feed, avoids stale venue and never changes inputs',async()=>{
  const pending=[];
  const provider={load:({venue})=>new Promise(resolve=>pending.push({venue,resolve}))};
  const x=await simulate(true,{schema:1,status:'unconfigured',meetings:[]},provider);
  x.change('hanshin1600');
  const make=(area)=>({target:day,verified:false,station:area,forecast:{summary:'晴れ',area,issued:stamp,periods:[{start:6,end:12,pop:0}]},forecastURL:'https://www.jma.go.jp/',latest:null,observed:[{date:prev,mm:null}],confirmed:false,sourceURLs:[],amedasURL:'https://www.jma.go.jp/',retrieved:stamp});
  pending.filter(p=>p.venue==='hanshin').forEach(p=>p.resolve(make('兵庫南部')));
  await new Promise(r=>setImmediate(r));
  pending.filter(p=>p.venue==='nakayama').forEach(p=>p.resolve(make('千葉北西部')));
  await new Promise(r=>setImmediate(r));
  assert.match(x.val('going').text(),/兵庫南部/);
  assert.doesNotMatch(x.val('going').text(),/千葉北西部/);
  assert.match(x.val('going').text(),/開催未確認/);assert.match(x.val('going').text(),/日別降水量：未取得/);
  assert.equal(x.ids.get('going').value,'good');assert.equal(x.ids.get('tb').value,'flat');
});

test('measurement prior day displayed explicitly; past going never promoted',async()=>{
  const f=example(),s=f.meetings[0].surfaces.turf;
  delete s.cushion;
  s.prior_measurements={
    cushion:{date:prev,as_of:prev+'T09:00:00+09:00',source_url:jra,value:8.1},
    moisture:{date:prev,as_of:prev+'T05:30:00+09:00',source_url:jra,goal:12.1,corner:12.2},
    going:{date:prev,as_of:prev+'T10:00:00+09:00',source_url:jra,value:'重'}
  };
  delete s.going;
  const x=await simulate(true,f);
  assert.match(x.val('cushion').text(),/8.1（前日測定・参考）/);
  assert.match(x.val('going').text(),/馬場状態：未取得/);
  assert.match(x.val('going').text(),/12.1%/);
  assert.doesNotMatch(x.val('going').text(),/公式馬場状態：重/);
  s.prior_measurements.cushion.date='2026-12-25';
  await x.refresh();
  assert.match(x.val('cushion').text(),/未取得/);
});
test('an observation timestamp cannot be from another day',()=>{
  assert.equal(helpers.observation({date:day,as_of:prev+'T10:00:00+09:00',source_url:jra},{date:day},at),false);
  assert.equal(helpers.observation({date:prev,as_of:stamp,source_url:jra},{date:prev},at),false);
});


test('article search is tailored to venue, surface, topic and exact reference-period intent',()=>{
  const sunday=helpers.articleWindow({date:day},prev,at);
  assert.deepEqual(sunday,{start:prev,end:day,target:day,verified:true});
  const saturday=helpers.articleWindow({date:prev},null,at);
  assert.equal(saturday.start,'2026-12-20');assert.equal(saturday.end,prev);assert.equal(saturday.verified,false);
  const future=helpers.articleWindow({date:'2027-01-03'},null,at);
  assert.equal(future.end,day);assert.ok(future.start<=future.end);
  for(const [v,k,t,word] of [['nakayama','turf','内外TB','中山競馬場 芝'],['hanshin','dirt','時計','阪神競馬場 ダート'],['sonoda','dirt','前後TB','園田競馬場 ダート']]){
    const u=new URL(helpers.articleSearchURL(v,k,t,sunday)),q=u.searchParams.get('q');
    assert.ok(q.includes(word));assert.match(q,/after:2026-12-25 before:2026-12-28/);
  }
});
test('only verified prior meeting, date, surface, source and reviewed viewpoints are accepted',()=>{
  const m=example().meetings[0],s={...m.surfaces.turf,kind:'turf'},a=s.articles[0];
  assert.equal(helpers.referenceDate([m],m,s,at),prev);
  assert.equal(helpers.referenceDate([m],m,{},at),null);
  assert.equal(helpers.referenceDate([m,{venue:'nakayama',date:prev,schedule_source:jra}],m,{},at),prev);
  for(const bad of [{reviewed_at:null},{reviewed_at:'2026-12-27T13:00:00+09:00'},{observed_date:'2026-12-20'},{observed_date:'2026-12-28'},{surface:'dirt'},{venue:'hanshin'},{url:'https://keiba.sponichi.co.jp.evil.test/a'},{view_type:'その他'},{forecast_date:day}]){
    assert.equal(helpers.selectArticles({...s,articles:[{...a,...bad}]},'内外TB',m,prev,at).length,0);
  }
  assert.equal(helpers.selectArticles(s,'内外TB',m,null,at).length,0);
  const forecast={...a,observed_date:null,forecast_date:day,view_type:'見通し',summary:'試験予想'};
  const curr={...a,observed_date:day,summary:'当日の試験観測'};
  const rows=helpers.selectArticles({...s,articles:[forecast,curr,a,a]},'内外TB',m,prev,at);
  assert.deepEqual(rows.map(x=>x.summary),['当日の試験観測','試験用の見解','試験予想']);
});
test('all four article topics have links even if feed is unavailable; article view does not change selection',async()=>{
  for(const pace of [true,false]){
    const x=await simulate(pace,{schema:1,status:'unconfigured',meetings:[]});
    for(const [slot,topic] of [['tb','内外TB'],['position','前後TB'],['time','時計'],['last3f','上がり']]){
      const links=x.val(slot).all().filter(n=>n.tag==='a');
      assert.ok(links.some(n=>n.textContent.includes('中山・芝の'+topic+'記事を探す')));
      assert.match(x.val(slot).text(),/確認済みの参考記事：なし/);
    }
    x.change('nakayama1200');
    assert.match(x.val('tb').text(),/中山・ダート/);
    x.change('hanshin1600');assert.match(x.val('tb').text(),/阪神・芝/);
    assert.equal(x.ids.get('tb').value,'flat');
  }
});
test('multiple article viewpoints remain separate, most recent actual observation visible with publisher',async()=>{
  const f=example(),s=f.meetings[0].surfaces.turf,a=s.articles[0];
  s.articles.push({...a,observed_date:day,viewpoint:'別の試験騎手',publisher:'別の試験媒体',summary:'逆の見解'});
  const x=await simulate(true,f);
  assert.match(x.val('tb').text(),/記事による参考見解（2件）/);
  assert.match(x.val('tb').text(),/別の試験騎手（別の試験媒体）/);
  assert.match(x.val('tb').text(),/逆の見解/);assert.match(x.val('tb').text(),/試験用の見解/);
  assert.match(x.val('tb').text(),/TB・時計の確定判定ではありません/);
});
test('offline candidate merger only appends checked articles and preserves official data',()=>{
  const {attachArticles}=require('../scripts/reviewed-track-articles.cjs');
  const f=example(),m=f.meetings[0],a=m.surfaces.turf.articles[0];
  const b={...a,meeting_date:day,topic:'時計'};
  const r=attachArticles(f,[b],at);
  assert.equal(r.meetings[0].surfaces.turf.articles.length,2);
  assert.equal(f.meetings[0].surfaces.turf.articles.length,1);
  assert.deepEqual(r.meetings[0].surfaces.turf.previous,m.surfaces.turf.previous);
  assert.deepEqual(r.meetings[0].surfaces.turf.cushion,m.surfaces.turf.cushion);
  assert.throws(()=>attachArticles(f,[{...b,meeting_date:'2026-12-25'}],at));
  assert.throws(()=>attachArticles(f,[{...b,reviewed_at:null}],at));
  assert.throws(()=>attachArticles(f,[b,b],at));
});

function rawResult(race_no=1,d=prev,kind='turf'){
  return {race_no,distance:1200,track:(kind==='turf'?'芝':'ダート')+'・右',going:'稍重',age_group:'2歳',race_class:'未勝利',
    start_at:d+'T09:00:00+09:00',winning_ticks:720,last3f_ticks:360,early_m:600,early_ticks:360,record_status:'record',
    field_size:6,podium:[{finish:1,corner:1,popularity:5},{finish:2,corner:4,popularity:1},{finish:3,corner:5,popularity:2}],
    leaders:[{finish:1,popularity:5}],source_url:'https://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sde010620260508'+String(race_no).padStart(2,'0')+d.replaceAll('-','')+'/AA'};
}
function rawGroup(rows,d=prev){
  const axis={total:rows.length,compared:0,faster:0,standard:0,slower:0,verdict:'判定保留'};
  return {date:d,as_of:stamp,source_url:result,coverage:{expected:12,confirmed:rows.length,excluded:1,unknown:11-rows.length},race_rows:rows,time:{...axis,records:rows.filter(x=>x.record_status==='record').length,record_ties:0},last3f:axis};
}
test('raw official race rows are validated independently from benchmarks',()=>{
  const r=rawResult(),g=rawGroup([r]);
  assert.equal(helpers.validRaceRows(g,'turf',at).length,1);
  assert.equal(helpers.validRaceRows(g,'dirt',at),null);
  for(const bad of [{record_status:'fast'},{winning_ticks:120},{last3f_ticks:700},{source_url:result},{source_url:r.source_url.replace('20261226','20261225')},{start_at:day+'T09:00:00+09:00'},{podium:[{finish:1,corner:9,popularity:1}]}]){
    assert.equal(helpers.validRaceRows(rawGroup([{...r,...bad}]),'turf',at),null);
  }
  assert.equal(helpers.validRaceRows(rawGroup([r,r]),'turf',at),null);
  assert.deepEqual(helpers.positionFacts([r]),{races:1,known:3,front:1,back:2,leaderRaces:1,leadersTop3:1,nonfavRaces:1,nonfavTop3:1});
  assert.equal(helpers.timeText(1242),'2:04.2');assert.equal(helpers.timeText(361),'36.1秒');
});
test('both tools display actual clocks, record marks, podium position and source without adopting an unsupported benchmark',async()=>{
  for(const pace of [true,false]){
    const f=example(),m=f.meetings[0];m.surfaces.turf.previous=rawGroup([rawResult()]);
    const x=await simulate(pace,f);
    assert.match(x.val('time').text(),/基準時計未整備/);
    assert.match(x.val('time').text(),/1:12.0/);assert.match(x.val('time').text(),/1R レコード/);
    assert.match(x.val('last3f').text(),/36.0秒/);
    assert.match(x.val('position').text(),/4角3番手以内 1頭/);
    assert.match(x.val('position').text(),/4番人気以下 1\/1競走/);
    assert.match(x.val('position').text(),/1着：4角1番手（5人気）/);
    assert.ok(x.val('time').all().some(n=>n.href===rawResult().source_url));
    assert.equal(x.ids.get('tb').value,'flat');
    x.change('nakayama1200');assert.doesNotMatch(x.val('time').text(),/1:12.0/);
  }
});
test('Saturday never substitutes Friday for previous Sunday',()=>{
  const sat={venue:'nakayama',date:prev,schedule_source:jra},fri={...sat,date:'2026-12-25'},sun={...sat,date:'2026-12-20'};
  assert.equal(helpers.referenceDate([fri,sat],sat,{},at),null);
  assert.equal(helpers.referenceDate([sun,fri,sat],sat,{},at),'2026-12-20');
});
test('incomplete position info leaves raw clock display intact; tied leaders excluded from single leader count',()=>{
  const r={...rawResult(),field_size:null,podium:null,leaders:null};
  assert.ok(helpers.validRaceRows(rawGroup([r]),'turf',at));
  assert.equal(helpers.positionFacts([r]).races,0);
  const two={...rawResult(),leaders:[{finish:1,popularity:5},{finish:6,popularity:1}]};
  assert.equal(helpers.positionFacts([two]).leaderRaces,0);
});

function narURL(v,d,n){
  const code={urawa:18,sonoda:27,nagoya:24}[v];
  const u=new URL('https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/'+(n?'RaceMarkTable':'RaceList'));
  u.searchParams.set('k_babaCode',code);u.searchParams.set('k_raceDate',d.replaceAll('-','/'));if(n)u.searchParams.set('k_raceNo',n);
  return u.href;
}
function localGroup(v='nagoya',d=prev){
  const r={...rawResult(1,d,'dirt'),track:'ダート・'+(v==='urawa'?'左':'右'),early_m:null,early_ticks:null,source_url:narURL(v,d,1)};
  return {...rawGroup([r],d),source_url:narURL(v,d),coverage:{expected:11,confirmed:1,excluded:0,unknown:10}};
}
test('NAR uses actual meeting number, exact source identity and nullable timing',()=>{
  for(const v of ['nagoya','sonoda','urawa']){
    const g=localGroup(v);
    assert.equal(helpers.validRaceRows(g,'dirt',at,v).length,1);
    assert.equal(helpers.validRaceRows(g,'turf',at,v),null);
    assert.equal(helpers.validRaceRows(g,'dirt',at,'nakayama'),null);
    assert.equal(helpers.validRaceRows(g,'dirt',at,v==='nagoya'?'sonoda':'nagoya'),null);
    const r=g.race_rows[0];
    for(const x of [{source_url:narURL(v,'2026-12-25',1)},{source_url:narURL(v,prev,2)},{early_ticks:200},{last3f_ticks:0},{source_url:r.source_url+'&k_raceNo=1'}])
      assert.equal(helpers.validRaceRows({...g,race_rows:[{...r,...x}]},'dirt',at,v),null);
    assert.equal(helpers.validRaceRows({...g,race_rows:[{...r,last3f_ticks:null}]},'dirt',at,v).length,1);
    assert.equal(helpers.validRaceRows({...g,coverage:{...g.coverage,expected:12}},'dirt',at,v),null);
  }
});
test('NAR weekend reference is same venue latest within seven days, not JRA Sunday rule',()=>{
  const target={venue:'sonoda',date:prev,schedule_source:narURL('sonoda',prev)};
  const fri={...target,date:'2026-12-25',schedule_source:narURL('sonoda','2026-12-25')};
  const sun={...target,date:'2026-12-20',schedule_source:narURL('sonoda','2026-12-20')};
  assert.equal(helpers.referenceDate([target,fri,sun],target,{},at),'2026-12-25');
  assert.equal(helpers.referenceDate([target,{...fri,venue:'urawa'}],target,{},at),null);
  assert.equal(helpers.referenceDate([target,{...sun,date:'2026-12-18'}],target,{},at),null);
});
test('both tools show NAR actual race data with missing laps and no fabricated values',async()=>{
  for(const pace of [true,false]){
    const current=localGroup('nagoya',day),previous=localGroup('nagoya',prev);
    const f={...yes,meetings:[{venue:'nagoya',date:day,schedule_source:narURL('nagoya',day),surfaces:{dirt:{current,previous}}}]};
    const x=await simulate(pace,f);x.change('nagoya2000');
    assert.match(x.val('date').text(),/同場の直近開催・7日以内/);
    assert.match(x.val('time').text(),/1\/11競走/);
    assert.match(x.val('time').text(),/1:12.0/);
    assert.match(x.val('time').text(),/前半時計：未掲載・未取得/);
    assert.match(x.val('last3f').text(),/36.0秒/);assert.match(x.val('position').text(),/4角3番手以内 1頭/);
    assert.ok(x.val('time').all().some(n=>n.href===current.race_rows[0].source_url));
    assert.equal(x.ids.get('going').value,'good');assert.equal(x.ids.get('tb').value,'flat');
    x.change('sonoda1400');assert.doesNotMatch(x.val('time').text(),/1:12.0/);
  }
});
