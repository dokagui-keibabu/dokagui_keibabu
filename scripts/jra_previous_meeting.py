"""Previous weekend evidence, never an automatic track-bias decision.
Weather is reviewed observations, not forecasts or inferred drying.
"""
from datetime import date, datetime, timedelta
from math import isfinite
from urllib.parse import urlsplit


def reference_day(day):
    return day-timedelta(days={5:6,6:1}[day.weekday()]) if day.weekday() in (5,6) else None


def weather_summary(day, previous, venue, weather):
    # Daily station data is only used through the day BEFORE the target date.
    # Previous date is separately shown because its full total includes race time.
    if not previous:
        return None
    result={'source':None,'reference_day':None,'between':[], 'missing_dates':[],
            'total_rain_mm':None,'total_sun_hours':None,'complete':False}
    dates=[previous+timedelta(days=i) for i in range(1,(day-previous).days)]
    records={}
    if weather:
        if weather.get('venue')!=venue:raise ValueError('weather venue mismatch')
        url=urlsplit(weather['source_url'])
        if url.scheme!='https' or not url.hostname or url.username or url.password or not (url.hostname=='jra.go.jp' or url.hostname.endswith('.jra.go.jp') or url.hostname=='data.jma.go.jp' or url.hostname.endswith('.data.jma.go.jp')):
            raise ValueError('official weather source required')
        if weather['kind'] not in ('競馬場観測','近隣観測') or not weather.get('station'):raise ValueError('weather source label required')
        result['source']={k:weather[k] for k in ('source_url','kind','station')}
        for raw in weather['daily']:
            d=date.fromisoformat(raw['date'])
            if d in records:raise ValueError('duplicate weather date')
            # Never expose the target day's full-day figure or future observations.
            if d>=day:continue
            r={'date':d.isoformat()}
            for key,maxval in (('rain_mm',None),('sun_hours',24)):
                value=raw.get(key)
                if value is not None and (type(value) not in (int,float) or not isfinite(value) or value<0 or (maxval is not None and value>maxval)):
                    raise ValueError('invalid weather measurement')
                r[key]=value
            records[d]=r
    result['reference_day']=records.get(previous)
    result['between']=[records.get(d,{'date':d.isoformat(),'rain_mm':None,'sun_hours':None}) for d in dates]
    result['missing_dates']=[r['date'] for r in result['between'] if r['rain_mm'] is None or r['sun_hours'] is None]
    for k,out in [('rain_mm','total_rain_mm'),('sun_hours','total_sun_hours')]:
        values=[r[k] for r in result['between']]
        if values and all(v is not None for v in values):result[out]=round(sum(values),1)
    result['complete']=bool(dates) and not result['missing_dates']
    return result


def previous_evidence(day,venue,prior,history,count,pace_band,weather=None,meeting_errors=None):
    previous=reference_day(day)
    result={'date':previous.isoformat() if previous else None,'status':'対象外' if not previous else '未取得',
        'venue':venue,'groups':[],'races':[],'unknown_races':[], 'weather':weather_summary(day,previous,venue,weather),
        'tb_status':'未判定','note':'前回開催の参考情報。当日の観測と合算せず、降雨・乾燥・使用コース・芝管理などの変化を確認。'}
    if previous is None:return result
    # Exact calendar day and venue only; do not go further back on cancellation/no meeting.
    rs=[r for r in prior if r['date']==previous.isoformat() and r['venue']==venue]
    result['unknown_races']=(meeting_errors or {}).get(previous.isoformat(),[])
    if not rs:return result
    result['status']='取得済み' if not result['unknown_races'] else '一部取得・除外あり'
    for r in sorted(rs,key=lambda r:r['race_no']):
        p=r.get('positions');horses=p['runners'] if p else []
        result['races'].append({'race_no':r['race_no'],'surface':r['surface'],'distance':r.get('distance'), 'going':r['going'],
            'source_url':r.get('source_url'), 'pace':pace_band(r,history),
            'first_corner_name':p.get('first_corner_name') if p else None,
            'leaders':[{'num':h['num'],'finish':h['finish'],'popularity':h['popularity']} for h in horses if h['first_corner']==1],
            'podium':[{'finish':h['finish'],'last_corner':h['last_corner'],'popularity':h['popularity']} for h in sorted(horses,key=lambda x:x['finish']) if h['finish']<=3],
            'positions_available':bool(p)})
    for surface in ('芝','ダート'):
        group=[r for r in rs if r['surface']==surface]
        if not group:continue
        by_going=[{'going':g,**count([r for r in group if r['going']==g])} for g in sorted({r['going'] for r in group})]
        paces={r['race_no']:pace_band(r,history)['band'] for r in group}
        bands=[{'band':b,**count([r for r in group if paces[r['race_no']]==b])} for b in ('前半寄り','中央域','後半寄り','未分類') if b in paces.values()]
        result['groups'].append({'surface':surface,**count(group),'going_groups':by_going,'bands':bands})
    return result
