/* Weather reference only. The JMA public web interfaces can change; unavailable data stays unknown. */
(() => {
  'use strict';
  const venues={
    nakayama:['120000','120010','千葉北西部','45106','船橋','45','1236','a1'],
    tokyo:['130000','130010','東京地方','44116','府中','44','1133','a1'],
    hanshin:['280000','280010','兵庫南部','62051','豊中','62','0602','a1'],
    sonoda:['280000','280010','兵庫南部','62051','豊中','62','0602','a1'],
    kyoto:['260000','260010','京都南部','61286','京都','61','47759','s1'],
    chukyo:['230000','230010','愛知西部','51216','大府','51','1638','a1'],
    nagoya:['230000','230010','愛知西部','51031','愛西','51','1346','a1'],
    urawa:['110000','110010','埼玉南部','43241','さいたま','43','0363','a1'],
    // 大井の近隣観測点。気象庁の観測所一覧と過去データ検索で照合。
    ooi:['130000','130010','東京地方','44166','羽田','44','0371','a1']
  };
  const jma='https://www.jma.go.jp/';
  const stats='https://www.data.jma.go.jp/';
  const dateFmt=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Tokyo',year:'numeric',month:'2-digit',day:'2-digit'});
  function date(now){const p=Object.fromEntries(dateFmt.formatToParts(now).map(x=>[x.type,x.value]));return p.year+'-'+p.month+'-'+p.day;}
  function dayShift(d,n){return new Date(Date.parse(d+'T00:00:00Z')+n*86400000).toISOString().slice(0,10);}
  function validDay(d){return typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;}
  function stamp(s,now){return typeof s==='string'&&/\+09:00$/.test(s)&&Number.isFinite(Date.parse(s))&&Date.parse(s)<=now.getTime();}
  const cache=new Map();
  async function request(url,kind,ttl=600000) {
    const now=Date.now(),old=cache.get(url);
    if(old&&now-old.at<ttl)return old.promise;
    const promise=(async()=>{
      const ctl=new AbortController(), timer=setTimeout(()=>ctl.abort(),8000);
      try {
        const r=await fetch(url,{signal:ctl.signal,credentials:'omit'});
        if(!r.ok)throw Error('weather HTTP');
        return kind==='json'?await r.json():await r.text();
      }finally{clearTimeout(timer);}
    })();
    const entry={at:now,promise};cache.set(url,entry);
    promise.catch(()=>{if(cache.get(url)===entry)entry.at=Date.now()-ttl+60000;});
    if(cache.size>80){for(const [k,v] of cache)if(now-v.at>1800000)cache.delete(k);
      while(cache.size>80)cache.delete(cache.keys().next().value);}
    return promise;
  }
  function forecastURL(v){return jma+'bosai/forecast/data/forecast/'+v[0]+'.json';}
  function forecastLink(v){return jma+'bosai/forecast/#area_type=offices&area_code='+v[0];}
  function dailyURL(v,d){const [y,m]=d.split('-').map(Number);return stats+'stats/etrn/view/daily_'+v[7]+'.php?prec_no='+v[5]+'&block_no='+v[6]+'&year='+y+'&month='+m+'&day=1&view=';}
  function forecast(raw,v,target,now){
    const report=raw?.[0];
    if(!stamp(report?.reportDatetime,now)||now-Date.parse(report.reportDatetime)>36*3600000)return null;
    const series=report?.timeSeries;if(!Array.isArray(series))return null;
    const find=(name)=>series.find(t=>Array.isArray(t.timeDefines)&&t.areas?.some(a=>a.area?.code===v[1]&&Array.isArray(a[name])));
    const wx=find('weathers'),pp=find('pops');
    const area=t=>t?.areas?.find(a=>a.area?.code===v[1]);
    const i=wx?.timeDefines?.findIndex(t=>t.slice(0,10)===target);
    const summary=i>=0?area(wx)?.weathers?.[i]:null;
    const periods=(pp?.timeDefines||[]).flatMap((t,k)=>{
      if(typeof t!=='string'||!t.startsWith(target+'T')||!t.endsWith('+09:00'))return [];
      const h=Number(t.slice(11,13)),pop=area(pp)?.pops?.[k];
      if(![0,6,12,18].includes(h)||typeof pop!=='string'||!/^\d{1,3}$/.test(pop)||Number(pop)>100)return [];
      return [{start:h,end:h+6,pop:Number(pop)}];
    });
    if(!summary&&!periods.length)return null;
    return {target,summary:typeof summary==='string'?summary.replace(/\s+/g,' ').trim():null,periods,issued:report.reportDatetime,area:v[2],url:forecastLink(v)};
  }
  function daily(html,v,month,Parser=globalThis.DOMParser){
    const doc=new Parser().parseFromString(html,'text/html');
    const [year,m]=month.split('-').map(Number);
    const heading=[...doc.querySelectorAll('h3')].some(h=>h.textContent.trim().startsWith(v[4]+'（')&&h.textContent.includes(year+'年'+m+'月（日ごとの値）'));
    const table=doc.querySelector('#tablefix1');
    if(!heading||!table)return {};
    const rows=[...table.querySelectorAll('tr')];let idx=0,found=false;
    for(const cell of (rows[0]?.cells||[])){
      if(/^降水量(?:\(mm\))?$/.test(cell.textContent.trim())){found=true;break;}
      idx+=cell.colSpan||1;
    }
    if(!found||idx<1)return {};
    const out={};
    for(const row of rows){
      const cells=row.cells;if(!cells||cells[0]?.tagName!=='TD'||!/^\d{1,2}$/.test(cells[0].textContent.trim()))continue;
      const d=month+'-'+cells[0].textContent.trim().padStart(2,'0');
      if(!validDay(d))continue;
      const val=cells[idx]?.textContent.trim();
      // At weather observatories, "--" for rainfall means no precipitation (JMA FAQ).
      // Provisional / missing / flagged observations are not silently converted to zero.
      out[d]=v[7]==='s1'&&val==='--'?0:typeof val==='string'&&/^\d+(?:\.\d+)?$/.test(val)?Number(val):null;
    }
    return out;
  }
  function observationRange(target,previous,today){
    const end=dayShift(target<today?target:today,-1);
    const confirmed=validDay(previous)&&previous<target&&previous<=end;
    const start=confirmed?previous:dayShift(end,-6);
    const capped=start<dayShift(end,-30)?dayShift(end,-30):start;
    const dates=[];for(let d=capped;d<=end;d=dayShift(d,1))dates.push(d);
    return {dates,confirmed,truncated:capped!==start};
  }
  function latest(raw,latestStamp,now){
    if(!stamp(latestStamp,now)||now-Date.parse(latestStamp)>3*3600000)return null;
    const k=latestStamp.replace(/[-:T]/g,'').slice(0,14);
    const key=Object.keys(raw||{}).filter(x=>/^\d{14}$/.test(x)&&x<=k).sort().pop();
    if(!key)return null;
    const asOf=key.slice(0,4)+'-'+key.slice(4,6)+'-'+key.slice(6,8)+'T'+key.slice(8,10)+':'+key.slice(10,12)+':'+key.slice(12,14)+'+09:00';
    if(!stamp(asOf,now)||now-Date.parse(asOf)>3*3600000)return null;
    const val=name=>{const x=raw[key]?.[name];return Array.isArray(x)&&typeof x[0]==='number'&&Number.isFinite(x[0])&&x[0]>=0&&x[1]===0?x[0]:null;};
    return {asOf,h1:val('precipitation1h'),h24:val('precipitation24h')};
  }
  async function load({venue,target,previous},now=new Date()){
    if(!Object.hasOwn(venues,venue))return null;
    const v=venues[venue],today=date(now),verified=validDay(target);
    target=verified?target:today;
    const range=observationRange(target,previous,today);
    const months=[...new Set(range.dates.map(d=>d.slice(0,7)))];
    const [forecasts,d,l]=await Promise.all([
      target>=today?request(forecastURL(v),'json').then(raw=>({target:forecast(raw,v,target,now),prior:target>today?forecast(raw,v,dayShift(target,-1),now):null})).catch(()=>null):null,
      Promise.all(months.map(async m=>{const url=dailyURL(v,m+'-01');return {url,rows:await request(url,'text').then(raw=>daily(raw,v,m)).catch(()=>({}))};})),
      target>=today?request(jma+'bosai/amedas/data/latest_time.txt','text').then(s=>{
        s=s.trim();if(!stamp(s,now))return null;
        const h=String(Math.floor(Number(s.slice(11,13))/3)*3).padStart(2,'0');
        const path=s.slice(0,10).replace(/-/g,'')+'_'+h+'.json';
        return request(jma+'bosai/amedas/data/point/'+v[3]+'/'+path,'json').then(raw=>latest(raw,s,now));
      }).catch(()=>null):null
    ]);
    const values=Object.assign({},...d.map(x=>x.rows));
    const rows=range.dates.map(date=>({date,mm:values[date]??null}));
    return {target,verified,station:v[4],area:v[2],forecast:forecasts?.target??null,priorForecast:forecasts?.prior??null,forecastURL:forecastLink(v),latest:l,observed:rows,confirmed:range.confirmed,truncated:range.truncated,
      sourceURLs:d.map(x=>x.url),amedasURL:jma+'bosai/amedas/#amdno='+v[3],displayed:now.toISOString()};
  }
  const api={load,forecast,daily,latest,observationRange,venues,date,validDay,dayShift};
  if(typeof module!=='undefined')module.exports=api;
  else globalThis.DKWeatherReference=api;
})();
