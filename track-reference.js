/* Read-only input assistance. The public feed contains evidence and counts, never benchmark tables.
   It does not call the existing calculation, copy, records or analytics functions. */
(() => {
  'use strict';
  const venues = {nakayama:'中山',hanshin:'阪神',kyoto:'京都',tokyo:'東京',chukyo:'中京',urawa:'浦和',sonoda:'園田',nagoya:'名古屋'};
  const local = new Set(['urawa','sonoda','nagoya']);
  const officialResult = 'https://www.jra.go.jp/datafile/seiseki/';
  const officialBaba = 'https://www.jra.go.jp/keiba/baba/';
  const localResult = 'https://www.keiba.go.jp/';
  const weatherSource = 'https://www.jma.go.jp/';
  const newsSource = 'https://sports.yahoo.co.jp/list/news?genre=keiba';
  const searchSource = 'https://www.google.com/search';
  const officialHosts = new Set(['www.jra.go.jp','jra.jp','app.jra.jp','www.keiba.go.jp','www.urawa-keiba.jp','www.sonoda-himeji.jp','www.nagoyakeiba.com','www.jma.go.jp','www.data.jma.go.jp','data.jma.go.jp']);
  const articleHosts = new Set(['sports.yahoo.co.jp','news.yahoo.co.jp','www.nikkansports.com','www.sponichi.co.jp','hochi.news','umatoku.hochi.co.jp','www.sanspo.com','www.tokyo-sports.co.jp','the-ans.jp','tospo-keiba.jp']);
  const dateFormat = new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',year:'numeric',month:'2-digit',day:'2-digit'});
  const dateParts = new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Tokyo',year:'numeric',month:'2-digit',day:'2-digit'});
  const timeFormat = new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  function jstDate(now) {
    const parts=Object.fromEntries(dateParts.formatToParts(now).map(x=>[x.type,x.value]));
    return parts.year+'-'+parts.month+'-'+parts.day;
  }
  function validDate(d) {
    return typeof d==='string' && /^\d{4}-\d\d-\d\d$/.test(d) && !Number.isNaN(Date.parse(d)) && new Date(d).toISOString().slice(0,10)===d;
  }
  function dateLabel(d) {return validDate(d)?dateFormat.format(new Date(d+'T12:00:00+09:00')):'未確認';}
  function validStamp(s,now) {
    return typeof s==='string' && /T\d\d:\d\d.*(?:Z|[+-]\d\d:\d\d)$/.test(s) && Number.isFinite(Date.parse(s)) && Date.parse(s)<=now.getTime();
  }
  function timeLabel(s) {return timeFormat.format(new Date(s));}
  function sourceURL(raw,hosts=officialHosts) {
    try {const u=new URL(raw);return u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&hosts.has(u.hostname)?u.href:null;}catch{return null;}
  }
  function plain(v,max=220){return typeof v==='string'&&v.trim()&&v.length<=max?v.trim():null;}
  function number(v,max=100){return typeof v==='number'&&Number.isFinite(v)&&v>=0&&v<=max?v:null;}
  function count(v,max=12){return Number.isInteger(v)&&v>=0&&v<=max;}
  function group(v){return typeof v==='object'&&v!==null&&!Array.isArray(v)?v:{};}
  function validFeed(raw,now){
    if(raw?.schema!==1||!Array.isArray(raw.meetings)||raw.meetings.length>200)throw Error('feed format');
    if(raw.status==='unconfigured' && raw.meetings.length===0)return [];
    if(raw.status!=='ready'||!validStamp(raw.updated_at,now))throw Error('feed time');
    const seen=new Set();
    return raw.meetings.map(m=>{
      if(!m||!Object.hasOwn(venues,m.venue)||!validDate(m.date)||!sourceURL(m.schedule_source))throw Error('meeting identity');
      const id=m.venue+'/'+m.date;
      if(seen.has(id))throw Error('duplicate meeting');seen.add(id);
      return m;
    });
  }
  function selectMeeting(meetings,venue,today,chosen){
    const list=meetings.filter(x=>x.venue===venue).sort((a,b)=>a.date.localeCompare(b.date));
    const nearby=list.filter(m=>Math.abs(Date.parse(m.date)-Date.parse(today))<=7*86400000);
    return {meeting:nearby.find(m=>m.date===chosen)||nearby.find(m=>m.date===today)||nearby.find(m=>m.date>today)||[...nearby].reverse().find(m=>m.date<today)||null,nearby};
  }
  function node(tag,text,cls){const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;}
  function line(root,text,cls){root.append(node('p',text,cls));}
  function link(root,url,label){const a=node('a',label);a.href=url;a.target='_blank';a.rel='noopener noreferrer';root.append(a);return a;}
  function details(root,label){const d=node('details');d.append(node('summary',label));root.append(d);return d;}
  function title(root,text){root.append(node('b',text));}
  function anchor(id,closest){const x=document.getElementById(id);return closest?x?.closest(closest):x;}
  function slot(at,key,inside=false){
    if(!at)return null;
    const x=node('aside',null,'dk-track-reference');x.dataset.trackReference=key;x.hidden=true;
    if(inside)at.append(x);else at.after(x);return x;
  }
  function newsLink(root,venue){
    const u=new URL(searchSource);
    u.searchParams.set('q',venues[venue]+'競馬場 馬場 傾向 騎手コメント');
    u.searchParams.set('tbm','nws');u.searchParams.set('tbs','qdr:w');
    link(root,u.href,'最近の関連記事を検索');root.append(document.createTextNode(' ／ '));link(root,newsSource,'競馬ニュース一覧');
  }
  function officialFor(venue,kind){return local.has(venue)?localResult:kind==='baba'?officialBaba:officialResult;}
  function observation(v,meeting,now){
    return !!v&&!!meeting&&v.date===meeting.date&&validStamp(v.as_of,now)&&sourceURL(v.source_url)&&jstDate(new Date(v.as_of))===v.date;
  }
  function priorObservation(v,meeting,now){
    if(!meeting||!validDate(meeting.date))return false;
    const prior=new Date(Date.parse(meeting.date)-86400000).toISOString().slice(0,10);
    return observation(v,{date:prior},now);
  }
  function validMeasurement(info,kind){
    if(!info)return false;
    return kind==='going'?['良','稍重','重','不良'].includes(info.value):
      kind==='cushion'?number(info.value,30)!==null&&info.value>0:
      kind==='moisture'&&number(info.goal)!==null&&number(info.corner)!==null;
  }
  function articleList(root,surface,topic,meeting,previous,now){
    if(!meeting)return false;
    if(!validDate(previous)||previous>=meeting.date)previous=null;
    const list=Array.isArray(surface.articles)?surface.articles:[];
    const rows=list.filter(a=>a&&a.topic===topic&&a.venue===meeting?.venue&&a.surface===surface.kind&&
      [meeting.date,previous].includes(a.observed_date)&&validStamp(a.published_at,now)&&jstDate(new Date(a.published_at))>=a.observed_date&&jstDate(new Date(a.published_at))<=meeting.date&&validDate(a.observed_date)&&plain(a.publisher,50)&&plain(a.title,160)&&plain(a.summary)&&sourceURL(a.url,articleHosts)).slice(0,5);
    if(!rows.length)return false;
    line(root,rows[0].summary);
    const d=details(root,'関係者の見解・関連記事 '+rows.length+'件');d.classList.add('dk-ref-articles');
    rows.forEach(a=>{
      const p=node('p');p.append(node('span',a.publisher+' ｜ '+timeLabel(a.published_at)+' 配信・'+dateLabel(a.observed_date)+'の見解','dk-ref-meta'),document.createElement(' '));
      link(p,sourceURL(a.url,articleHosts),a.title);
      p.append(document.createElement(' — '+a.summary));d.append(p);
    });return true;
  }
  function measurement(root,meeting,surface,kind,now,venue){
    let info=surface[kind],prior=false;
    if(!observation(info,meeting,now)||!validMeasurement(info,kind)){
      info=surface.prior_measurements?.[kind];
      if(kind==='going'||!priorObservation(info,meeting,now)||!validMeasurement(info,kind)){
        line(root,({going:'馬場状態',cushion:'クッション値',moisture:'含水率'})[kind]+'：未取得');
        link(root,officialFor(venue,'baba'),'公式情報を確認');return;
      }
      prior=true;
    }
    const label=kind==='going'?'公式馬場状態：'+info.value:
      kind==='cushion'?'クッション値：'+info.value.toFixed(1):
      '含水率：G前 '+info.goal.toFixed(1)+'% ／ 4角 '+info.corner.toFixed(1)+'%';
    title(root,label+(prior?'（前日測定・参考）':''));
    line(root,dateLabel(info.date)+' ｜ '+timeLabel(info.as_of)+' '+(kind==='going'?'確認時点':'測定'),'dk-ref-meta');
    link(root,sourceURL(info.source_url),'公式情報');
  }
  function weather(root,meeting,now){
    const w=meeting?.weather;
    if(w&&validStamp(w.as_of,now)&&sourceURL(w.source_url)){
      const forecast=w.forecast;
      if(forecast?.date===meeting.date&&plain(forecast.summary,100)&&number(forecast.rain_mm,1000)!==null)
        line(root,'当日の予報：'+forecast.summary+' ｜ レース終了頃まで '+forecast.rain_mm+' mm（予報値）');
      if(w.previous&&validDate(w.previous.date)&&w.previous.date<meeting.date&&w.previous.date<=jstDate(now)&&number(w.previous.rain_mm,2000)!==null)
        line(root,dateLabel(w.previous.date)+'の降水量 '+w.previous.rain_mm+' mm（観測値）');
      if(w.interval&&validDate(w.interval.start)&&validDate(w.interval.end)&&w.interval.start<=w.interval.end&&w.interval.end<meeting.date&&w.interval.end<=jstDate(now)&&number(w.interval.rain_mm,3000)!==null)
        line(root,dateLabel(w.interval.start)+'〜'+dateLabel(w.interval.end)+'の降水量 '+w.interval.rain_mm+' mm（観測値）');
      line(root,timeLabel(w.as_of)+' 確認','dk-ref-meta');link(root,sourceURL(w.source_url),'気象情報');return;
    }
    line(root,'天候・降水量：未取得');link(root,weatherSource,'気象情報を確認');
  }
  function showWeather(root,r){
    if(!r){line(root,'天候・降水量：未取得');link(root,weatherSource,'気象庁');return;}
    const f=r.forecast;
    const summary=root.querySelector('summary');
    if(summary)summary.textContent='天候・降水量'+(f?.summary?'｜'+f.summary:'')+(r.latest?.h24!=null?'・直近24h '+r.latest.h24+'mm':'');
    const body=node('div');
    if(f){
      title(body,dateLabel(r.target)+(r.verified?'の予報':'の予報（開催未確認）')+'：'+(f.summary||'天気未確認'));
      line(body,'気象庁・'+f.area+' ｜ '+timeLabel(f.issued)+' 発表','dk-ref-meta');
      if(f.periods.length)line(body,'降水確率：'+f.periods.map(p=>p.start+'〜'+p.end+'時 '+p.pop+'%').join(' ／ '));
      else line(body,'レース時間帯の降水確率：未取得');
      line(body,'予報降水量（mm）：未取得。降水確率は雨量ではありません。','dk-ref-meta');
    }else {
      line(body,dateLabel(r.target)+'の予報：未取得'+(r.verified?'':'（開催未確認）'));
    }
    if(r.priorForecast){
      const p=r.priorForecast;
      line(body,dateLabel(p.target)+'（対象前日）の予報：'+(p.summary||'天気未確認'));
      if(p.periods.length)line(body,'降水確率：'+p.periods.map(x=>x.start+'〜'+x.end+'時 '+x.pop+'%').join(' ／ '));
    }
    link(body,r.forecastURL,'気象庁 天気予報');
    const od=details(body,'実測降水量｜'+r.station+'観測点');
    if(r.latest&&(r.latest.h1!==null||r.latest.h24!==null)){
      line(od,'直近1時間 '+(r.latest.h1===null?'未取得':r.latest.h1+' mm')+' ／ 24時間 '+(r.latest.h24===null?'未取得':r.latest.h24+' mm'));
      line(od,timeLabel(r.latest.asOf)+' 観測','dk-ref-meta');
    }
    link(od,r.amedasURL,'気象庁 アメダス');
    if(r.observed.length){
      const known=r.observed.filter(x=>x.mm!==null);
      const total=known.reduce((a,x)=>a+x.mm,0);
      const range=dateLabel(r.observed[0].date)+'〜'+dateLabel(r.observed.at(-1).date);
      title(od,r.confirmed?'参考開催日からの実測（対象開催前まで）':'直近7日間の実測（前回開催日未確認）');
      line(od,range+' ｜ '+known.length+'/'+r.observed.length+'日確認','dk-ref-meta');
      if(known.length)line(od,(known.length===r.observed.length?'合計':'確認できた日の合計')+' '+total.toFixed(1)+' mm');
      else line(od,'日別降水量：未取得');
      if(r.truncated)line(od,'表示は直近31日間まで。','dk-ref-meta');
      r.observed.forEach(x=>line(od,dateLabel(x.date)+'：'+(x.mm===null?'未取得':x.mm.toFixed(1)+' mm')));
      r.sourceURLs.forEach((url,i)=>{if(i)od.append(document.createTextNode(' ／ '));link(od,url,'気象庁 日別観測'+(r.sourceURLs.length>1?' '+(i+1):''));});
    }
    line(body,'近隣観測点の雨量です。競馬場そのものの測定値ではありません。','dk-ref-meta');
    line(body,timeLabel(r.retrieved)+' 取得','dk-ref-meta');
    root.append(body);
  }
  function validSummary(x,max){
    return x&&count(x.total,max)&&count(x.compared,x.total)&&count(x.faster,x.compared)&&count(x.standard,x.compared)&&count(x.slower,x.compared)&&x.faster+x.standard+x.slower===x.compared&&['速い','標準','かかる','判定保留'].includes(x.verdict)&&(x.compared>0||x.verdict==='判定保留');
  }
  function clock(root,surface,axis,meeting,now,venue){
    const label=axis==='time'?'走破時計':'レース上がり3F';
    let found=false;
    for(const [key,caption] of [['previous','前回開催'],['current','対象開催']]){
      const group=surface[key];const a=group?.[axis];
      if(!validDate(group?.date)||(key==='current'?group.date!==meeting.date:group.date>=meeting.date)||!validStamp(group.as_of,now)||jstDate(new Date(group.as_of))<group.date||!sourceURL(group.source_url)||!validSummary(a,12))continue;
      found=true;title(root,caption+' '+label+'：'+a.verdict);
      line(root,dateLabel(group.date)+' ｜ '+a.total+'競走中 '+a.compared+'競走を比較','dk-ref-meta');
      if(axis==='time'&&count(a.records,a.total)&&count(a.record_ties,a.total-a.records)&&(a.records||a.record_ties))
        line(root,'レコード '+a.records+'競走・レコードタイ '+a.record_ties+'競走（該当競走の速さ。馬場全体は別判定）');
      const d=details(root,'内訳と出典');
      line(d,'速い '+a.faster+' ／ 標準 '+a.standard+' ／ かかる '+a.slower+'競走');
      line(d,'同条件の近年基準と照合。ペース・能力差の影響は残ります。','dk-ref-meta');
      link(d,sourceURL(group.source_url),'公式結果');
    }
    if(!found){line(root,label+'：比較データ未取得');link(root,officialFor(venue,'result'),'公式結果を確認');}
    if(axis==='time')articleList(root,surface,'時計',meeting,surface.previous?.date,now);
  }
  function position(root,surface,meeting,now,venue){
    let found=false;
    for(const [key,caption] of [['previous','前回開催'],['current','対象開催']]){
      const g=surface[key],p=g?.position;
      if(!validDate(g?.date)||(key==='current'?g.date!==meeting.date:g.date>=meeting.date)||!validStamp(g.as_of,now)||jstDate(new Date(g.as_of))<g.date||!sourceURL(g.source_url)||!p||!count(p.races)||!count(p.known,p.races*3)||!count(p.front,p.known)||!count(p.middle,p.known)||!count(p.back,p.known)||p.front+p.middle+p.back!==p.known||!plain(p.rule,180))continue;
      found=true;title(root,caption+'の4角位置取り');
      line(root,dateLabel(g.date)+' ｜ '+p.races+'競走・確認 '+p.known+'頭','dk-ref-meta');
      line(root,'前方 '+p.front+'頭 ／ 中団 '+p.middle+'頭 ／ 後方 '+p.back+'頭');
      const d=details(root,'集計条件・出典');line(d,p.rule);line(d,'位置取りだけではTBを断定しません。','dk-ref-meta');link(d,sourceURL(g.source_url),'公式結果');
    }
    if(!found){line(root,'前後の傾向：位置取りデータ未取得');link(root,officialFor(venue,'result'),'公式結果を確認');}
    if(!articleList(root,surface,'前後TB',meeting,surface.previous?.date,now)){const d=details(root,'関連する見解を探す');newsLink(d,venue);}
  }
  function tb(root,surface,meeting,now,venue){
    const found=articleList(root,surface,'内外TB',meeting,surface.previous?.date,now);
    if(!found)line(root,'内外TB：確認済みの見解なし');
    const d=details(root,'最新記事を探す');newsLink(d,venue);
    line(d,'検索結果は参考資料です。開催日・芝ダート・実際の進路を確認してください。','dk-ref-meta');
  }
  function init(){
    const isPace=!!document.getElementById('courseChoice');
    const course=anchor(isPace?'courseChoice':'course');
    if(!course)return;
    const slots={
      date:slot(isPace?anchor('courseChoice','label'):course,'date'),
      going:slot(isPace?anchor('going','label'):anchor('going'),'going'),
      cushion:slot(isPace?anchor('cushion','label'):anchor('cushion'),'cushion'),
      moisture:slot(isPace?anchor('dirtInputs'):anchor('dirt-observation'),'moisture',true),
      tb:slot(isPace?anchor('tb','label'):anchor('tb'),'tb'),
      position:slot(isPace?anchor('bias','label'):anchor('tag-position-none','.tagrow'),'position',!isPace),
      time:slot(isPace?anchor('clock','label'):anchor('tag-clock-none','.tagrow'),'time',!isPace),
      last3f:slot(isPace?anchor('finish','label'):anchor('tag-finish-none','.tagrow'),'last3f',!isPace)
    };
    let meetings=[],loadStatus='loading',chosen=null,currentVenue=null,priorKey='',request=0,lastFetch=0,weatherToken=0;
    function paint(){
      const now=new Date(),today=jstDate(now),key=course.value,venue=key.replace(/\d+$/,'');
      const valid=Object.hasOwn(venues,venue)&&typeof RaceContext!=='undefined'&&Object.hasOwn(RaceContext.courses,key);
      if(venue!==currentVenue){chosen=null;currentVenue=venue;}
      const kind=valid&&RaceContext.isDirt(key)?'dirt':'turf';
      const selection=selectMeeting(meetings,venue,today,chosen),m=selection.meeting,s={...group(m?.surfaces?.[kind]),kind};
      Object.entries(slots).forEach(([k,x])=>{
        if(!x)return;
        x.replaceChildren();
        x.hidden=(!valid&&k!=='date')||(k==='cushion'&&kind==='dirt')||(k==='moisture'&&kind!=='dirt');
      });
      if(!valid){title(slots.date,'本日 '+dateLabel(today));line(slots.date,'コースを選択すると、参考情報を表示します。','dk-ref-meta');return;}
      const d=slots.date;const row=node('div',null,'dk-ref-row');
      row.append(node('b','本日 '+dateLabel(today),'dk-ref-date'));
      const refresh=node('button','情報を更新','dk-ref-control');refresh.type='button';refresh.disabled=loadStatus==='loading';refresh.onclick=()=>refreshFeed();row.append(refresh);d.append(row);
      line(d,'対象：'+venues[venue]+'・'+(kind==='dirt'?'ダート':'芝'));
      if(m){
        const prefix=m.date===today?'対象開催日':m.date>today?'次回開催日（予定）':'直近開催日（参考）';
        line(d,prefix+'：'+dateLabel(m.date));if(m.date<today)line(d,'過去開催の参考表示です。当時の予想の復元ではありません。','dk-ref-meta');link(d,sourceURL(m.schedule_source),'開催情報');
        if(selection.nearby.length>1){
          const options=details(d,'対象開催日を変更');selection.nearby.forEach(x=>{
            const button=node('button',dateLabel(x.date),'dk-ref-control');button.type='button';button.disabled=x.date===m.date;
            button.onclick=()=>{chosen=x.date;paint();};options.append(button,document.createTextNode(' '));
          });
        }
        if(s.previous&&validDate(s.previous.date)&&s.previous.date<m.date)line(d,'参考開催日：'+dateLabel(s.previous.date),'dk-ref-meta');
        else line(d,'参考開催日：未確認','dk-ref-meta');
      }else{
        line(d,loadStatus==='loading'?'開催情報を確認中…':loadStatus==='error'?'開催情報の取得に失敗しました。':'開催情報：未取得');
        link(d,officialFor(venue,'result'),'開催・成績を確認');
      }
      line(d,'参考情報は入力に自動反映しません。馬場の公式値は確認時点の情報です。','dk-ref-meta');
      for(const k of ['going','cushion','moisture'])if(slots[k]&&!slots[k].hidden)measurement(slots[k],m,s,k,now,venue);
      if(kind==='turf'){const md=details(slots.going,'芝の含水率');measurement(md,m,s,'moisture',now,venue);}
      const wd=details(slots.going,'天候・降水量');
      if(typeof DKWeatherReference!=='undefined'){
        const token=++weatherToken;
        const previous=validDate(s.previous?.date)&&s.previous.date<m?.date?s.previous.date:null;
        const loading=node('p','気象庁の情報を取得中…','dk-ref-meta');wd.append(loading);
        DKWeatherReference.load({venue,target:m?.date,previous},now).then(result=>{
          if(token!==weatherToken||!wd.isConnected)return;
          loading.remove();showWeather(wd,result);
        }).catch(()=>{
          if(token!==weatherToken||!wd.isConnected)return;
          loading.remove();showWeather(wd,null);
        });
      }else weather(wd,m,now);
      tb(slots.tb,s,m,now,venue);position(slots.position,s,m,now,venue);
      clock(slots.time,s,'time',m,now,venue);clock(slots.last3f,s,'last3f',m,now,venue);
    }
    async function refreshFeed(){
      const token=++request;loadStatus='loading';meetings=[];lastFetch=Date.now();paint();
      try{
        const res=await fetch('track-reference-data.json',{cache:'no-store'});
        if(!res.ok)throw Error('unavailable');
        const result=validFeed(await res.json(),new Date());
        if(token!==request)return;meetings=result;loadStatus='ready';
      }catch{if(token!==request)return;meetings=[];loadStatus='error';}
      paint();
    }
    function onCourse(){
      if(course.value!==priorKey){priorKey=course.value;paint();if(Date.now()-lastFetch>60000)refreshFeed();}
    }
    document.addEventListener('change',onCourse);
    // Record load, URL transfer and reset can set select.value without firing change.
    document.addEventListener('click',()=>queueMicrotask(onCourse));
    document.addEventListener('visibilitychange',()=>{if(!document.hidden&&Date.now()-lastFetch>60000)refreshFeed();});
    // Date rollover and long-open page: refresh when visible; no background polling.
    setInterval(()=>{if(!document.hidden)refreshFeed();},10*60*1000);
    priorKey=course.value;refreshFeed();
  }
  if(typeof document!=='undefined')document.addEventListener('DOMContentLoaded',init);
  if(typeof module!=='undefined')module.exports={jstDate,validFeed,selectMeeting,validSummary,sourceURL,priorObservation,observation};
})();
