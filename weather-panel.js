/* Weather and official track notices; analysis changes only via explicit month selection. */
(() => {
  'use strict';
  const venueOf=course=>typeof course==='string'?course.replace(/\d+$/,''):'';
  const mm=n=>typeof n==='number'&&Number.isFinite(n)?n.toFixed(1)+' mm':'未取得';
  const jst=s=>s?s.slice(0,10)+' '+s.slice(11,16):'未取得';
  // Icons describe the official daily summary, not unreported hourly weather.
  function weatherIcon(value){
    if(!value)return '—';
    const types=[];
    for(const [word,icon] of [['晴','☀️'],['曇','☁️'],['くも','☁️'],['雨','☔️'],['雪','❄️']]){
      const index=value.indexOf(word);if(index>=0&&!types.some(t=>t.icon===icon))types.push({index,icon});
    }
    return types.sort((a,b)=>a.index-b.index).map(t=>t.icon).join(' ')||'—';
  }
  function monthOf(target){return /^\d{4}-(0[1-9]|1[0-2])-\d{2}$/.test(target)?String(Number(target.slice(5,7))):null;}
  function summary(result){
    const known=result.observed.filter(x=>typeof x.mm==='number'&&Number.isFinite(x.mm));
    const total=known.length?mm(known.reduce((a,x)=>a+x.mm,0)):'未取得';
    const n=result.observed.length;
    return {total,coverage:known.length+'/'+n+'日',complete:known.length===n&&n>0};
  }
  function createController(api,view){
    let seq=0,key='';
    return async function update(course,target,force=false){
      const venue=venueOf(course);
      if(!Object.hasOwn(api.venues,venue)||!api.validDay(target)){
        ++seq;key='';view.clear();return;
      }
      const next=venue+'|'+target;
      if(!force&&key===next)return;
      key=next;
      const token=++seq;
      view.loading(venue);
      try{
        const data=await api.load({venue,target});
        if(token===seq){if(data)view.show(data);else view.error();}
      }catch{if(token===seq)view.error();}
    };
  }
  function init(){
    const api=globalThis.DKWeatherReference;
    const course=document.getElementById('course')||document.getElementById('courseChoice');
    const going=document.getElementById('going');
    if(!api||!course||!going)return;
    const el=(tag,txt,cls)=>{const node=document.createElement(tag);if(txt!==undefined)node.textContent=txt;if(cls)node.className=cls;return node;};
    const panel=el('section',undefined,'dk-weather');panel.hidden=true;
    const title=el('h3','天気・降水量（気象庁）');
    const controls=el('div',undefined,'dk-weather-controls');
    const label=el('label','参考日（開催日は要確認）');
    const input=el('input');input.type='date';input.value=api.date(new Date());label.append(input);
    const refresh=el('button','再確認');refresh.type='button';
    controls.append(label,refresh);
    const body=el('div');body.setAttribute('aria-live','polite');
    panel.append(title,controls,body);
    (going.closest('label')||going).after(panel);
    const add=(label,value)=>{const row=el('p',undefined,'dk-weather-row');row.append(el('strong',label+'：'),document.createTextNode(value));body.append(row);};
    function forecastCard(label,f,target){
      const card=el('div',undefined,'dk-weather-forecast');
      const head=el('div',undefined,'dk-weather-forecast-head');
      const icon=el('span',weatherIcon(f?.summary),'dk-weather-icon');icon.setAttribute('aria-hidden','true');
      const content=el('div');content.append(el('strong',label+' '+target.slice(5).replace('-','/')),el('p',f?.summary||'予報未取得'));
      head.append(icon,content);card.append(head);
      const bands=el('div',undefined,'dk-weather-bands');
      for(const start of [0,6,12,18]){
        const b=f?.periods.find(p=>p.start===start);
        const cell=el('div',undefined,'dk-weather-cell');
        cell.append(el('span',start+'〜'+(start+6)+'時'),el('strong',b?b.pop+'%':'—'));
        bands.append(cell);
      }
      card.append(el('p','降水確率（6時間ごと）','dk-weather-caption'),bands);
      if(f)card.append(el('p','発表 '+jst(f.issued),'dk-weather-caption'));
      body.append(card);
    }
    function rainfallCard(r){
      const s=summary(r),dates=r.observed;
      const row=el('div',undefined,'dk-weather-rainfall');
      const head=el('div',undefined,'dk-weather-rainhead');
      head.append(el('strong','過去7日間の降水量'),el('span',(s.complete?'合計 ':'取得分 ')+s.total+'（'+s.coverage+'）'));
      row.append(head);
      const days=el('div',undefined,'dk-weather-days');
      for(const d of dates){
        const cell=el('div',undefined,'dk-weather-cell');
        const visual=el('span',d.mm===null?'—':d.mm>0?'💧':'◯','dk-weather-dayicon');visual.setAttribute('aria-hidden','true');
        cell.append(el('span',d.date.slice(5).replace('-','/')),visual,el('strong',d.mm===null?'—':String(d.mm)));
        days.append(cell);
      }
      row.append(days,el('p','単位 mm｜当日を除く・— は未取得','dk-weather-caption'));
      body.append(row);
    }
    function links(r){
      const details=el('details',undefined,'dk-weather-details');
      details.append(el('summary','日別降水量・出典'));
      for(const day of r.observed)details.append(el('p',day.date+'：'+mm(day.mm)));
      const sources=el('div',undefined,'dk-weather-sources');
      for(const [url,name] of [[r.forecastURL,'天気予報'],[r.amedasURL,'アメダス'],...r.sourceURLs.map((url,i)=>[url,'日別データ'+(i+1)])]){
        const a=el('a',name);a.href=url;a.target='_blank';a.rel='noopener noreferrer';sources.append(a);
      }
      details.append(sources,el('p','出典：気象庁（取得データを抜粋・集計）。予報降水量（mm）は未取得。'));
      body.append(details);
    }
    function show(r){
      panel.hidden=false;body.replaceChildren();
      add('予報地域／近隣観測点',r.area+' ／ '+r.station+'（競馬場の実測ではありません）');
      const today=api.date(new Date());
      if(r.target>=today){
        if(r.target>today)forecastCard('前日',r.priorForecast,api.dayShift(r.target,-1));
        forecastCard('参考日',r.forecast,r.target);
        add('直近の実測',r.latest?'1時間 '+mm(r.latest.h1)+' ／ 24時間 '+mm(r.latest.h24)+'（'+jst(r.latest.asOf)+'）':'未取得');
      }else add('参考日の予報・当日実測','過去日は対象外');
      rainfallCard(r);
      links(r);
      body.append(el('p','天気は入力の参考情報です。馬場・TBは自動判定しません。再確認時も最大10分間のキャッシュを使用します。','dk-weather-note'));
    }
    const update=createController(api,{
      clear(){panel.hidden=true;body.replaceChildren();},
      loading(v){panel.hidden=false;body.replaceChildren(el('p',api.venues[v][4]+'周辺の情報を確認中…'));},
      show,error(){body.replaceChildren(el('p','気象情報を取得できませんでした。再確認してください。'));}
    });
    const season=document.getElementById('season');
    const treatment=document.getElementById('dirt-treatment');
    const notice=el('div',undefined,'dk-frost-note');notice.hidden=true;
    let noticeKey='';
    if(treatment)(treatment.closest('label')||treatment).after(notice);
    function frost(){
      if(!treatment||!globalThis.DKTrackNotices)return;
      const isDirt=typeof RaceContext!=='undefined'&&RaceContext.isDirt(course.value);
      const data=isDirt?DKTrackNotices.get(venueOf(course.value),input.value):null;
      const key=(data?course.value:'')+'|'+input.value;
      if(key===noticeKey)return;noticeKey=key;
      notice.hidden=!data;notice.replaceChildren();
      if(!data)return;
      const heading=el('strong','凍結防止剤｜公式情報');
      notice.append(heading);
      if(data.records.length){
        for(const r of data.records){
          const line=el('p',r.title+'（発表 '+r.published+'）','dk-frost-status');
          const a=el('a','公式発表');a.href=r.url;a.target='_blank';a.rel='noopener noreferrer';
          line.append(' ',a);notice.append(line);
        }
      }else notice.append(el('p','対象日の散布情報：未確認（散布なしとは限りません）'));
      const a=el('a',data.source[0]+'で最新情報を確認 ↗');a.href=data.source[1];a.target='_blank';a.rel='noopener noreferrer';
      notice.append(a,el('p',DKTrackNotices.advice),el('p','掲載済み公式発表を表示。最新発表の自動取得は未対応。','dk-weather-caption'));
    }
    function applyMonth(){
      const month=monthOf(input.value);
      if(season&&month&&season.value!==month){
        season.value=month;
        season.dispatchEvent(new Event('change',{bubbles:true}));
      }
    }
    const sync=(force=false)=>{frost();return update(course.value,input.value,force);};
    course.addEventListener('change',()=>{if(input.dataset.selected==='true')applyMonth();sync();});
    document.getElementById('venue')?.addEventListener('change',()=>{if(input.dataset.selected==='true')applyMonth();sync();});
    input.addEventListener('change',()=>{if(!api.validDay(input.value)){input.value=api.date(new Date());return sync();}input.dataset.selected='true';applyMonth();sync();});
    refresh.addEventListener('click',()=>sync(true));
    // Existing tools can restore/clear selections without emitting a change event.
    document.addEventListener('click',()=>queueMicrotask(()=>sync()));
    // Keep the initial (possibly transferred) month; only a user date change updates it.
    sync();
  }
  if(typeof module!=='undefined')module.exports={venueOf,mm,summary,createController,weatherIcon,monthOf};
  else document.addEventListener('DOMContentLoaded',init);
})();
