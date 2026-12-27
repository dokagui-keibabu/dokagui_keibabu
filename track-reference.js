/* Read-only input assistance. The public feed contains evidence and counts, never benchmark tables.
   It does not call the existing calculation, copy, records or analytics functions. */
(() => {
  'use strict';
  const venues = {nakayama:'中山',hanshin:'阪神',kyoto:'京都',tokyo:'東京',chukyo:'中京',urawa:'浦和',sonoda:'園田',nagoya:'名古屋'};
  const local = new Set(['urawa','sonoda','nagoya']);
  const narCodes = {urawa:'18',sonoda:'27',nagoya:'24'};
  const officialResult = 'https://www.jra.go.jp/datafile/seiseki/';
  const officialBaba = 'https://www.jra.go.jp/keiba/baba/';
  const localResult = 'https://www.keiba.go.jp/';
  const weatherSource = 'https://www.jma.go.jp/';
  const searchSource = 'https://www.google.com/search';
  const officialHosts = new Set(['www.jra.go.jp','jra.jp','app.jra.jp','www.keiba.go.jp','www.urawa-keiba.jp','www.sonoda-himeji.jp','www.nagoyakeiba.com','www.jma.go.jp','www.data.jma.go.jp','data.jma.go.jp']);
  const articleHosts = new Set(['sports.yahoo.co.jp','news.yahoo.co.jp','www.nikkansports.com','www.sponichi.co.jp','keiba.sponichi.co.jp','umanity.jp','news.netkeiba.com','news.sp.netkeiba.com','hochi.news','umatoku.hochi.co.jp','www.sanspo.com','www.tokyo-sports.co.jp','the-ans.jp','tospo-keiba.jp']);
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
  const articleTopics={'内外TB':'内伸び OR 外伸び OR 内荒れ OR 外差し','前後TB':'前残り OR 差し OR 先行 OR 追い込み','時計':'時計 OR タイム OR レコード','上がり':'上がり OR 上がり3F'};
  function shiftDate(d,days){return new Date(Date.parse(d)+days*86400000).toISOString().slice(0,10);}
  function recentPrevious(d,target){return validDate(d)&&validDate(target)&&d<target&&d>=shiftDate(target,-7);}
  function referenceDate(meetings,meeting,surface,now){
    if(!meeting)return null;
    const prev=surface.previous;
    const dates=meetings.filter(x=>x.venue===meeting.venue&&recentPrevious(x.date,meeting.date)&&x.date<=jstDate(now)&&sourceURL(x.schedule_source)).map(x=>x.date);
    if(recentPrevious(prev?.date,meeting.date)&&validStamp(prev.as_of,now)&&jstDate(new Date(prev.as_of))>=prev.date&&sourceURL(prev.source_url))dates.push(prev.date);
    const weekday=new Date(meeting.date+'T12:00:00Z').getUTCDay();
    const expected=local.has(meeting.venue)?null:weekday===6?shiftDate(meeting.date,-6):weekday===0?shiftDate(meeting.date,-1):null;
    return expected?(dates.includes(expected)?expected:null):dates.sort().at(-1)||null;
  }
  function articleWindow(meeting,previous,now){
    const today=jstDate(now),target=validDate(meeting?.date)?meeting.date:today;
    const end=target<today?target:today;
    const weekday=new Date(target+'T12:00:00Z').getUTCDay();
    const fallback=shiftDate(target,weekday===0?-1:weekday===6?-6:-6);
    const verified=recentPrevious(previous,target)&&previous<=end;
    let start=verified?previous:fallback;
    if(start>end)start=shiftDate(end,-6);
    return {start,end,target,verified:verified&&!!meeting};
  }
  function articleSearchURL(venue,kind,topic,window){
    if(!Object.hasOwn(venues,venue)||!['turf','dirt'].includes(kind)||!Object.hasOwn(articleTopics,topic))return null;
    const u=new URL(searchSource);
    u.searchParams.set('q',venues[venue]+'競馬場 '+(kind==='dirt'?'ダート':'芝')+' 馬場 ('+articleTopics[topic]+') after:'+shiftDate(window.start,-1)+' before:'+shiftDate(window.end,1));
    u.searchParams.set('tbm','nws');
    return u.href;
  }
  function newsLink(root,venue,kind,topic,meeting,previous,now){
    const w=articleWindow(meeting,previous,now);
    link(root,articleSearchURL(venue,kind,topic,w),venues[venue]+'・'+(kind==='dirt'?'ダート':'芝')+'の'+topic+'記事を探す');
    line(root,dateLabel(w.start)+'〜'+dateLabel(w.end)+' 配信の目安'+(w.verified?'':'（参考開催日未確認）'),'dk-ref-meta');
    line(root,'検索先で開催場・馬場種別・記事の対象日を確認してください。','dk-ref-meta');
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
  // Only editorially reviewed, contextualised references. A search result
  // is not an observation. A forecast never becomes a measured fact.
  function selectArticles(surface,topic,meeting,previous,now){
    if(!meeting||!Object.hasOwn(articleTopics,topic))return [];
    const w=articleWindow(meeting,previous,now);
    const list=Array.isArray(surface.articles)?surface.articles:[];
    const seen=new Set();
    return list.filter(a=>{
      if(!a||a.topic!==topic||a.venue!==meeting.venue||a.surface!==surface.kind||
        !plain(a.publisher,50)||!plain(a.viewpoint,60)||!plain(a.title,100)||!plain(a.summary,120)||
        !validStamp(a.published_at,now)||!validStamp(a.reviewed_at,now)||Date.parse(a.reviewed_at)<Date.parse(a.published_at)||
        !sourceURL(a.url,articleHosts))return false;
      const published=jstDate(new Date(a.published_at));
      if(published<w.start||published>w.end)return false;
      if(a.view_type==='観測'){
        if(!validDate(a.observed_date)||![meeting.date,w.verified?previous:null].includes(a.observed_date)||published<a.observed_date||a.forecast_date!=null)return false;
      }else if(a.view_type==='見通し'){
        if(a.forecast_date!==meeting.date||a.observed_date!=null||published>a.forecast_date)return false;
      }else return false;
      return true;
    }).sort((a,b)=>{
      // Prefer actual observations, then the most recent subject date and release.
      return Number(b.view_type==='観測')-Number(a.view_type==='観測')||
        (b.observed_date||b.forecast_date).localeCompare(a.observed_date||a.forecast_date)||
        Date.parse(b.published_at)-Date.parse(a.published_at);
    }).filter(a=>{
      const key=sourceURL(a.url,articleHosts)+'|'+a.viewpoint+'|'+a.view_type+'|'+(a.observed_date||a.forecast_date);
      if(seen.has(key))return false;seen.add(key);return true;
    });
  }
  function articleList(root,surface,topic,meeting,previous,now){
    const rows=selectArticles(surface,topic,meeting,previous,now);
    if(!rows.length){line(root,'確認済みの参考記事：なし','dk-ref-meta');return false;}
    title(root,'記事による参考見解（'+(rows.length>5?'最新5/'+rows.length:rows.length)+'件）');
    const show=(dest,a)=>{
      const p=node('div',null,'dk-ref-article');
      line(p,a.viewpoint+'（'+a.publisher+'）｜'+dateLabel(a.observed_date||a.forecast_date)+'の'+(a.view_type==='観測'?'所感・見解':'見通し'),'dk-ref-meta');
      line(p,a.summary);
      link(p,sourceURL(a.url,articleHosts),'元記事：'+a.title);
      line(p,timeLabel(a.published_at)+' 配信','dk-ref-meta');
      dest.append(p);
    };
    rows.slice(0,2).forEach(a=>show(root,a));
    if(rows.length>2){
      const d=details(root,'他の見解 '+Math.min(3,rows.length-2)+'件');d.classList.add('dk-ref-articles');
      rows.slice(2,5).forEach(a=>show(d,a));
    }
    line(root,'記事の見解であり、TB・時計の確定判定ではありません。','dk-ref-meta');
    return true;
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
  function groupValid(g,key,meeting,previous,now){
    return !!meeting&&validDate(g?.date)&&(key==='current'?g.date===meeting.date:g.date===previous)&&
      validStamp(g.as_of,now)&&jstDate(new Date(g.as_of))>=g.date&&sourceURL(g.source_url);
  }
  function narResultURL(url,venue,day,raceNo=null){
    if(!url||!Object.hasOwn(narCodes,venue)||!validDate(day)||url.hostname!=='www.keiba.go.jp'||url.hash||
       url.pathname!=='/KeibaWeb/TodayRaceInfo/'+(raceNo===null?'RaceList':'RaceMarkTable'))return false;
    const q=url.searchParams,keys=[...q.keys()].sort().join(',');
    return keys===(raceNo===null?'k_babaCode,k_raceDate':'k_babaCode,k_raceDate,k_raceNo')&&
      q.get('k_babaCode')===narCodes[venue]&&q.get('k_raceDate')===day.replaceAll('-','/')&&
      (raceNo===null||q.get('k_raceNo')===String(raceNo));
  }
  function validRaceRows(g,surface,now,venue){
    const isLocal=local.has(venue),max=isLocal?15:12;
    if(!Array.isArray(g?.race_rows)||g.race_rows.length>max)return null;
    const c=g.coverage,seen=new Set();
    if(!c||!count(c.expected,max)||c.expected<1||(!isLocal&&c.expected!==12)||
       !count(c.confirmed,max)||!count(c.excluded,max)||!count(c.unknown,max)||
       c.confirmed+c.excluded+c.unknown!==c.expected||g.race_rows.length>c.confirmed)return null;
    if(isLocal){
      const u=sourceURL(g.source_url);
      if(surface!=='dirt'||c.excluded!==0||g.race_rows.length!==c.confirmed||!u||!narResultURL(new URL(u),venue,g.date))return null;
    }
    for(const r of g.race_rows){
      const officialURL=sourceURL(r?.source_url);
      const url=officialURL?new URL(officialURL):null;
      const raceCode=url?.searchParams.get('CNAME');
      if(!r||!count(r.race_no,c.expected)||r.race_no<1||seen.has(r.race_no)||!url)return null;
      if(isLocal){
        if(!narResultURL(url,venue,g.date,r.race_no)||r.track!=='ダート・'+(venue==='urawa'?'左':'右'))return null;
      }else if(url.hostname!=='www.jra.go.jp'||url.pathname!=='/JRADB/accessS.html'||[...url.searchParams.keys()].length!==1||url.hash||!raceCode||!/^pw01sde\d+\/[a-fA-F0-9]{2}$/.test(raceCode)||
         !raceCode.split('/')[0].endsWith(String(r.race_no).padStart(2,'0')+g.date.replaceAll('-','')))return null;
      const hasClosing=Number.isInteger(r.last3f_ticks)&&r.last3f_ticks>=250&&r.last3f_ticks<=650&&r.last3f_ticks<r.winning_ticks;
      const hasEarly=Number.isInteger(r.early_m)&&r.early_m>0&&r.early_m<=r.distance/2&&Number.isInteger(r.early_ticks)&&r.early_ticks>0&&r.early_ticks<r.winning_ticks;
      if(!Number.isInteger(r.distance)||r.distance<800||r.distance>5000||!plain(r.track,30)||!r.track.startsWith(surface==='turf'?'芝・':'ダート・')||
         !['良','稍重','重','不良'].includes(r.going)||!plain(r.age_group,30)||!plain(r.race_class,isLocal?120:30)||
         !validStamp(r.start_at,now)||Date.parse(r.start_at)>Date.parse(g.as_of)||jstDate(new Date(r.start_at))!==g.date||
         !Number.isInteger(r.winning_ticks)||r.winning_ticks<r.distance/25*10||r.winning_ticks>r.distance/8*10||
         !(hasClosing||(isLocal&&r.last3f_ticks===null))||!(hasEarly||(isLocal&&r.early_m===null&&r.early_ticks===null))||
         !['record','tie','not_marked'].includes(r.record_status))return null;
      if(r.field_size===null){
        if(r.podium!==null||r.leaders!==null)return null;
      }else{
        const n=r.field_size;
        if(!Number.isInteger(n)||n<3||n>32||!Array.isArray(r.podium)||r.podium.length<3||r.podium.length>n||
           !r.podium.some(x=>x?.finish===1)||!Array.isArray(r.leaders)||!r.leaders.length||r.leaders.length>n||
           !r.podium.every(x=>x&&Number.isInteger(x.finish)&&x.finish>=1&&x.finish<=3&&Number.isInteger(x.corner)&&x.corner>=1&&x.corner<=n&&Number.isInteger(x.popularity)&&x.popularity>=1&&x.popularity<=n)||
           !r.leaders.every(x=>x&&Number.isInteger(x.finish)&&x.finish>=1&&x.finish<=n&&Number.isInteger(x.popularity)&&x.popularity>=1&&x.popularity<=n))return null;
      }
      seen.add(r.race_no);
    }
    return [...g.race_rows].sort((a,b)=>a.race_no-b.race_no);
  }
  function positionFacts(rows){
    const valid=rows.filter(r=>r.field_size!==null);
    const all=valid.flatMap(r=>r.podium.map(x=>({...x,size:r.field_size})));
    const leaders=valid.filter(r=>r.leaders.length===1).map(r=>r.leaders[0]);
    const nonfav=leaders.filter(x=>x.popularity>=4);
    return {races:valid.length,known:all.length,front:all.filter(x=>x.corner<=3).length,back:all.filter(x=>x.corner>x.size/2).length,
      leaderRaces:leaders.length,leadersTop3:leaders.filter(x=>x.finish<=3).length,nonfavRaces:nonfav.length,nonfavTop3:nonfav.filter(x=>x.finish<=3).length};
  }
  function timeText(ticks){const m=Math.floor(ticks/600),s=((ticks%600)/10).toFixed(1);return m?m+':'+s.padStart(4,'0'):s+'秒';}
  function groupMeta(root,g,rows){
    line(root,dateLabel(g.date)+' ｜ '+rows.length+'競走確認・全体 '+g.coverage.confirmed+'/'+g.coverage.expected+'競走'+(g.coverage.excluded?'（対象外 '+g.coverage.excluded+'）':'')+(g.coverage.unknown?'・未取得 '+g.coverage.unknown:'')+' ｜ '+timeLabel(g.as_of)+' 確認','dk-ref-meta');
  }
  function resultLine(root,r,body){
    const p=node('div',null,'dk-ref-article');
    link(p,r.source_url,r.race_no+'R '+r.distance+'m・'+r.going+'｜'+r.age_group+' '+r.race_class);
    line(p,body);
    root.append(p);
  }
  function clock(root,surface,axis,meeting,now,venue,previous){
    const label=axis==='time'?'走破時計':'レース上がり3F';
    let found=false;
    for(const [key,caption] of [['previous','参考開催'],['current','対象開催']]){
      const g=surface[key],a=g?.[axis];
      if(!groupValid(g,key,meeting,previous,now)||!validSummary(a,local.has(venue)?15:12))continue;
      const rows=validRaceRows(g,surface.kind,now,venue);
      if(g.race_rows!==undefined&&(!rows||rows.length!==a.total))continue;
      found=true;title(root,caption+' '+label+'：'+a.verdict);
      if(rows){
        groupMeta(root,g,rows);
        if(!a.compared)line(root,'基準時計未整備。実測値を表示し、速い・遅いは判定保留。','dk-ref-meta');
        else line(root,a.total+'競走中 '+a.compared+'競走を比較','dk-ref-meta');
        if(axis==='time'){
          const records=rows.filter(r=>r.record_status==='record'||r.record_status==='tie');
          for(const r of records)line(root,r.race_no+'R '+(r.record_status==='record'?'レコード':'レコードタイ')+'：'+timeText(r.winning_ticks)+'（該当競走の速い時計・馬場全体は別判定）');
        }
        if(rows.length){
          const d=details(root,label+'の実測値・公式結果 '+rows.length+'競走');
          if(axis==='last3f')line(d,'レース全体のラップ上がり。勝ち馬個別の上がりとは異なります。','dk-ref-meta');
          if(local.has(venue)&&axis==='time')line(d,'地方競馬は区間ラップが掲載されない場合があります。レコードは公式結果の明示がある場合のみ表示します。','dk-ref-meta');
          rows.forEach(r=>resultLine(d,r,axis==='time'?'勝ち時計 '+timeText(r.winning_ticks)+(r.early_m===null?' ／ 前半時計：未掲載・未取得':' ／ 前半'+r.early_m+'m '+timeText(r.early_ticks)):'レース上がり3F '+(r.last3f_ticks===null?'未掲載・未取得':timeText(r.last3f_ticks))));
        }
      }else{
        line(root,dateLabel(g.date)+' ｜ '+a.total+'競走中 '+a.compared+'競走を比較','dk-ref-meta');
        if(axis==='time'&&count(a.records,a.total)&&count(a.record_ties,a.total-a.records)&&(a.records||a.record_ties))
          line(root,'レコード '+a.records+'競走・レコードタイ '+a.record_ties+'競走（該当競走の速さ。馬場全体は別判定）');
      }
      if(a.compared){
        const d=details(root,'比較結果と出典');
        line(d,'速い '+a.faster+' ／ 標準 '+a.standard+' ／ かかる '+a.slower+'競走');
        line(d,'同条件の近年基準と照合。ペース・能力差の影響は残ります。','dk-ref-meta');
        link(d,sourceURL(g.source_url),'公式結果');
      }
    }
    if(!found){line(root,label+'：比較データ未取得');link(root,officialFor(venue,'result'),'公式結果を確認');}
    const topic=axis==='time'?'時計':'上がり';
    articleList(root,surface,topic,meeting,previous,now);newsLink(root,venue,surface.kind,topic,meeting,previous,now);
  }
  function position(root,surface,meeting,now,venue,previous){
    let found=false;
    for(const [key,caption] of [['previous','参考開催'],['current','対象開催']]){
      const g=surface[key],p=g?.position;
      if(!groupValid(g,key,meeting,previous,now))continue;
      const rows=validRaceRows(g,surface.kind,now,venue);
      if(g.race_rows!==undefined){
        if(!rows)continue;
        const f=positionFacts(rows);found=true;title(root,caption+'の4角位置取り');
        groupMeta(root,g,rows);
        line(root,'4角順位確認：'+f.races+'/'+rows.length+'競走','dk-ref-meta');
        if(f.races){
          line(root,'3着以内 '+f.known+'頭のうち、4角3番手以内 '+f.front+'頭 ／ 4角で後ろ半分 '+f.back+'頭');
          line(root,'4角単独先頭馬の3着以内 '+f.leadersTop3+'/'+f.leaderRaces+'競走'+(f.nonfavRaces?'（4番人気以下 '+f.nonfavTop3+'/'+f.nonfavRaces+'競走）':''));
          const d=details(root,'着順・4角通過順位・人気と公式結果');
          rows.forEach(r=>resultLine(d,r,r.podium?r.podium.map(x=>x.finish+'着：4角'+x.corner+'番手（'+x.popularity+'人気）').join(' ／ '):'4角順位：未取得'));
          line(d,'頭数の少ないレースでは3番手以内と後ろ半分が重なる場合があります。4角先頭は逃げ馬と同義ではありません。','dk-ref-meta');
        }else line(root,'4角順位：未取得');
        line(root,'位置取り・人気だけではTBを断定しません。','dk-ref-meta');
      }else if(p&&count(p.races)&&count(p.known,p.races*3)&&count(p.front,p.known)&&count(p.middle,p.known)&&count(p.back,p.known)&&p.front+p.middle+p.back===p.known&&plain(p.rule,180)){
        found=true;title(root,caption+'の4角位置取り');
        line(root,dateLabel(g.date)+' ｜ '+p.races+'競走・確認 '+p.known+'頭','dk-ref-meta');
        line(root,'前方 '+p.front+'頭 ／ 中団 '+p.middle+'頭 ／ 後方 '+p.back+'頭');
        const d=details(root,'集計条件・出典');line(d,p.rule);line(d,'位置取りだけではTBを断定しません。','dk-ref-meta');link(d,sourceURL(g.source_url),'公式結果');
      }
    }
    if(!found){line(root,'前後の傾向：位置取りデータ未取得');link(root,officialFor(venue,'result'),'公式結果を確認');}
    articleList(root,surface,'前後TB',meeting,previous,now);newsLink(root,venue,surface.kind,'前後TB',meeting,previous,now);
  }
  function tb(root,surface,meeting,now,venue,previous){
    articleList(root,surface,'内外TB',meeting,previous,now);
    newsLink(root,venue,surface.kind,'内外TB',meeting,previous,now);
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
    let meetings=[],loadStatus='loading',feedAsOf=null,chosen=null,currentVenue=null,priorKey='',request=0,lastFetch=0,weatherToken=0;
    function paint(){
      const now=new Date(),today=jstDate(now),key=course.value,venue=key.replace(/\d+$/,'');
      const valid=Object.hasOwn(venues,venue)&&typeof RaceContext!=='undefined'&&Object.hasOwn(RaceContext.courses,key);
      if(venue!==currentVenue){chosen=null;currentVenue=venue;}
      const kind=valid&&RaceContext.isDirt(key)?'dirt':'turf';
      const selection=selectMeeting(meetings,venue,today,chosen),m=selection.meeting,s={...group(m?.surfaces?.[kind]),kind};
      const refDate=referenceDate(meetings,m,s,now);
      Object.entries(slots).forEach(([k,x])=>{
        if(!x)return;
        x.replaceChildren();
        x.hidden=(!valid&&k!=='date')||(k==='cushion'&&kind==='dirt')||(k==='moisture'&&kind!=='dirt');
      });
      if(!valid){title(slots.date,'本日 '+dateLabel(today));line(slots.date,'コースを選択すると、参考情報を表示します。','dk-ref-meta');return;}
      const d=slots.date;const row=node('div',null,'dk-ref-row');
      row.append(node('b','本日 '+dateLabel(today),'dk-ref-date'));
      const refresh=node('button','情報を更新','dk-ref-control');refresh.type='button';refresh.disabled=loadStatus==='loading';refresh.onclick=()=>refreshFeed();row.append(refresh);d.append(row);
      if(feedAsOf)line(d,'配信データ更新：'+timeLabel(feedAsOf)+'（日本時間）','dk-ref-meta');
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
        if(refDate)line(d,'参考開催日：'+dateLabel(refDate)+(local.has(venue)?'（同場の直近開催・7日以内）':''),'dk-ref-meta');
        else line(d,'参考開催日：未確認','dk-ref-meta');
      }else{
        line(d,loadStatus==='loading'?'開催情報を確認中…':loadStatus==='error'?'開催情報の取得に失敗しました。':'開催情報：未取得');
        link(d,officialFor(venue,'result'),'開催・成績を確認');
      }
      line(d,'情報を更新：配信済みデータの再読込です。公式サイトを直接更新する操作ではありません。','dk-ref-meta');
      line(d,'参考情報は入力に自動反映しません。馬場の公式値は確認時点の情報です。','dk-ref-meta');
      for(const k of ['going','cushion','moisture'])if(slots[k]&&!slots[k].hidden)measurement(slots[k],m,s,k,now,venue);
      if(kind==='turf'){const md=details(slots.going,'芝の含水率');measurement(md,m,s,'moisture',now,venue);}
      const wd=details(slots.going,'天候・降水量');
      if(typeof DKWeatherReference!=='undefined'){
        const token=++weatherToken;
        const previous=refDate;
        const loading=node('p','気象庁の情報を取得中…','dk-ref-meta');wd.append(loading);
        DKWeatherReference.load({venue,target:m?.date,previous},now).then(result=>{
          if(token!==weatherToken||!wd.isConnected)return;
          loading.remove();showWeather(wd,result);
        }).catch(()=>{
          if(token!==weatherToken||!wd.isConnected)return;
          loading.remove();showWeather(wd,null);
        });
      }else weather(wd,m,now);
      tb(slots.tb,s,m,now,venue,refDate);position(slots.position,s,m,now,venue,refDate);
      clock(slots.time,s,'time',m,now,venue,refDate);clock(slots.last3f,s,'last3f',m,now,venue,refDate);
    }
    async function refreshFeed(){
      const token=++request;loadStatus='loading';meetings=[];feedAsOf=null;lastFetch=Date.now();paint();
      try{
        const res=await fetch('track-reference-data.json',{cache:'no-store'});
        if(!res.ok)throw Error('unavailable');
        const raw=await res.json(),result=validFeed(raw,new Date());
        if(token!==request)return;meetings=result;feedAsOf=raw.status==='ready'?raw.updated_at:null;loadStatus='ready';
      }catch{if(token!==request)return;meetings=[];feedAsOf=null;loadStatus='error';}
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
  if(typeof module!=='undefined')module.exports={jstDate,validFeed,selectMeeting,validSummary,sourceURL,priorObservation,observation,referenceDate,articleWindow,articleSearchURL,selectArticles,validRaceRows,positionFacts,groupValid,timeText};
})();

