/* Input aid only: no changes to analysis, saved records or transfer parameters. */
(() => {
  'use strict';
  const venueOf=course=>typeof course==='string'?course.replace(/\d+$/,''):'';
  const mm=n=>typeof n==='number'&&Number.isFinite(n)?n.toFixed(1)+' mm':'未取得';
  const jst=s=>s?s.slice(0,10)+' '+s.slice(11,16):'未取得';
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
    function forecastRow(label,f){
      if(!f){add(label,'未取得');return;}
      const bands=f.periods.map(p=>p.start+'〜'+p.end+'時 '+p.pop+'%').join(' ／ ');
      add(label,[f.summary||'天気未取得',bands?'降水確率 '+bands:'降水確率 未取得','発表 '+jst(f.issued)].join('｜'));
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
        if(r.target>today)forecastRow('前日の予報',r.priorForecast);
        forecastRow('参考日の予報',r.forecast);
        add('直近の実測',r.latest?'1時間 '+mm(r.latest.h1)+' ／ 24時間 '+mm(r.latest.h24)+'（'+jst(r.latest.asOf)+'）':'未取得');
      }else add('参考日の予報・当日実測','過去日は対象外');
      const s=summary(r),dates=r.observed;
      add('日別降水量（当日を除く）',dates[0].date+'〜'+dates.at(-1).date+'｜'+(s.complete?'合計 ':'取得分の合計 ')+s.total+'（'+s.coverage+'）');
      links(r);
      body.append(el('p','天気は入力の参考情報です。馬場・TBは自動判定しません。再確認時も最大10分間のキャッシュを使用します。','dk-weather-note'));
    }
    const update=createController(api,{
      clear(){panel.hidden=true;body.replaceChildren();},
      loading(v){panel.hidden=false;body.replaceChildren(el('p',api.venues[v][4]+'周辺の情報を確認中…'));},
      show,error(){body.replaceChildren(el('p','気象情報を取得できませんでした。再確認してください。'));}
    });
    const sync=(force=false)=>update(course.value,input.value,force);
    course.addEventListener('change',()=>sync());
    document.getElementById('venue')?.addEventListener('change',()=>sync());
    input.addEventListener('change',()=>{if(!api.validDay(input.value))input.value=api.date(new Date());sync();});
    refresh.addEventListener('click',()=>sync(true));
    // Existing tools can restore/clear selections without emitting a change event.
    document.addEventListener('click',()=>queueMicrotask(()=>sync()));
    sync();
  }
  if(typeof module!=='undefined')module.exports={venueOf,mm,summary,createController};
  else document.addEventListener('DOMContentLoaded',init);
})();
