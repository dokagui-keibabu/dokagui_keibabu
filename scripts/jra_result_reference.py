#!/usr/bin/env python3
"""Offline JRA result reference adapter, based on the verified research parser.
No network requests, automatic publication, benchmark thresholds or TB judgment.
"""
import argparse
import json
import re
import unicodedata
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlsplit, parse_qs
from lxml import html

BASE='https://www.jra.go.jp/JRADB/accessS.html'
RESULT_INDEX='https://www.jra.go.jp/datafile/seiseki/'
JST=timezone(timedelta(hours=9))
VENUES={'中山':'nakayama','阪神':'hanshin','京都':'kyoto','東京':'tokyo','中京':'chukyo'}
GRADES={'GI','GII','GIII','L'}
FINAL_CLASSES={'新馬','未勝利','1勝クラス','2勝クラス','3勝クラス','オープン',*GRADES}
def norm(s):
    return ' '.join(unicodedata.normalize('NFKC',s).split())

def css(parent, cls):
    return parent.xpath('.//*[contains(concat(" ",normalize-space(@class)," ")," '+cls+' ")]')

def one(parent, cls):
    xs=css(parent,cls)
    if len(xs)!=1: raise ValueError('missing/ambiguous '+cls)
    return xs[0]

def content(e):
    return norm(e.text_content())

def cname_url(url, prefix='pw01sde'):
    parsed=urlsplit(url)
    q=parse_qs(parsed.query)
    if (parsed.scheme,parsed.netloc,parsed.path)!=('https','www.jra.go.jp','/JRADB/accessS.html') or parsed.fragment or set(q)!={'CNAME'} or len(q['CNAME'])!=1 or not re.fullmatch(prefix+r'\d+/[A-Fa-f0-9]{2}',q['CNAME'][0]):
        raise ValueError('official result link required')
    return url


def links(menu):
    out={}
    for a in menu.xpath('//a[@href]'):
        h=a.get('href')
        if not h.startswith('/JRADB/accessS.html?CNAME=pw01sde'):continue
        url=cname_url(urljoin(BASE,h))
        # race number from the official race button image, never its order.
        alt=' '.join(a.xpath('.//img/@alt'))
        m=re.search(r'(\d{1,2})\s*(?:レース|R)',norm(alt))
        if not m:
            img=' '.join(a.xpath('.//img/@src'))
            m=re.search(r'race_num_(\d{1,2})(?:\.|_)',img)
        if not m:
            # official result CNAME contains the two-digit race number
            # before the meeting date. Compare against the parsed result header.
            val=parse_qs(urlsplit(url).query)['CNAME'][0]
            m=re.search(r'(\d{2})\d{8}/[0-9A-Fa-f]{2}$',val)
        rn=int(m[1]) if m else 0
        if rn not in range(1,13) or (rn in out and out[rn]!=url):raise ValueError('ambiguous race link')
        out[rn]=url
    return out

def ticks(s, clock=False):
    m=re.fullmatch(r'(\d+):(\d{2})\.(\d)' if clock else r'(\d+)\.(\d)',s)
    if not m:raise ValueError('unrecognized time')
    if clock:
        if int(m[2])>=60:raise ValueError('invalid time')
        return int(m[1])*600+int(m[2])*10+int(m[3])
    return int(m[1])*10+int(m[2])

def record_marker(winners):
    markers=[]
    for w in winners:
        for el in css(w,'time')+css(w,'margin'):
            v=norm(el.text_content()+' '+' '.join(el.xpath('.//img/@alt')))
            if 'タイレコード' in v or 'レコードタイ' in v:markers.append('tie')
            elif 'レコード' in v:markers.append('record')
    if len(set(markers))>1:raise ValueError('conflicting record flags')
    return markers[0] if markers else 'not_marked'

def parse_race(u, day, venue):
    header=one(u,'race_header')
    date_text=content(one(header,'date'))
    md=re.fullmatch(r'(\d{4})年(\d{1,2})月(\d{1,2})日\([^)]*\) \d+回([^0-9]+)\d+日',date_text)
    if not md or date(*map(int,md.groups()[:3]))!=day or md[4]!=venue:raise ValueError('date/venue mismatch')
    image=one(header,'race_number').xpath('.//img/@alt')
    m=re.fullmatch(r'(\d{1,2})レース',norm(image[0]) if len(image)==1 else '')
    if not m or not 1<=int(m[1])<=12:raise ValueError('unknown race number')
    rn=int(m[1])
    h2=one(header,'race_title').xpath('.//h2')
    if len(h2)!=1:raise ValueError('unknown race title')
    age=content(one(header,'category'))
    cls=content(one(header,'class'))
    grade=[norm(x) for x in h2[0].xpath('.//img/@alt') if norm(x) in GRADES]
    if len(grade)==1:cls=grade[0]
    elif len(grade)>1:raise ValueError('ambiguous grade')
    if '障害' in age:raise ValueError('障害競走（対象外）')
    if age not in ('2歳','3歳','3歳以上','4歳以上') or cls not in FINAL_CLASSES:raise ValueError('unresolved category')
    course_text=content(one(header,'course'))
    cm=re.fullmatch(r'コース:([\d,]+)メートル\((芝|ダート)・(右|左)(?:[ ・]+(外))?\)',course_text)
    if not cm:raise ValueError('unsupported surface/course')
    dist=int(cm[1].replace(',',''));sf=cm[2];track=sf+'・'+cm[3]+('・外' if cm[4] else '')
    going_text=content(one(header,'baba'))
    gm=re.search(sf+r'(稍重|不良|良|重)$',going_text)
    if not gm:raise ValueError('unknown going')
    winners=u.xpath('.//tr[td[@class="place"]="1"]')
    if not winners or not css(u,'refund_area'):raise ValueError('result not confirmed')
    times={ticks(content(one(w,'time')),clock=True) for w in winners}
    if len(times)!=1:raise ValueError('ambiguous winner time')
    win=times.pop()
    timing=one(u,'result_time_data')
    lap_rows=timing.xpath('.//tr[th[contains(normalize-space(.),"ハロンタイム")]]/td')
    closing=timing.xpath('.//tr[th[contains(normalize-space(.),"上り")]]/td')
    if len(lap_rows)!=1 or len(closing)!=1:raise ValueError('missing timing fields')
    lap_text=content(lap_rows[0])
    laps=[ticks(x.strip()) for x in lap_text.split('-')]
    z=re.search(r'3F\s*(\d+\.\d)',content(closing[0]))
    if not z:raise ValueError('missing race closing 3F')
    last=ticks(z[1])
    if len(laps)!=(dist+199)//200 or sum(laps)!=win or sum(laps[-3:])!=last or not 250<=last<=650 or not dist/25*10<=win<=dist/8*10:
        raise ValueError('clock/lap mismatch')
    return dict(date=day.isoformat(),race_no=rn,venue=venue,surface=sf,distance=dist,
                track=track,age_group=age,race_class=cls,going=gm[1],
                name=content(h2[0]),winning_ticks=win,last3f_ticks=last,record_status=record_marker(winners))

def parse_meeting(raw, menu, day, venue):
    menu_doc=html.fromstring(menu)
    menu_header=content(one(menu_doc,'race_list_header'))
    if not re.search(rf'{day.year}年{day.month}月{day.day}日\([^)]*\) \d+回{re.escape(venue)}\d+日',menu_header):
        raise ValueError('menu date/venue mismatch')
    urls=links(menu_doc);doc=html.fromstring(raw)
    rows=[];errors=[];seen=set()
    for u in css(doc,'race_result_unit'):
        alt=u.xpath('.//div[@class="race_number"]//img/@alt')
        m=re.fullmatch(r'(\d{1,2})レース',norm(alt[0]) if len(alt)==1 else '')
        rn=int(m[1]) if m else None
        if rn not in range(1,13):raise ValueError('unrecognized race result unit')
        if rn in seen:raise ValueError('duplicate result unit')
        seen.add(rn)
        try:
            row=parse_race(u,day,venue)
            if row['race_no'] not in urls:raise ValueError('official race link not confirmed')
            row['source_url']=urls[row['race_no']]
            # Verify code's published date and race number against the result header.
            code=parse_qs(urlsplit(row['source_url']).query)['CNAME'][0]
            if not code.endswith(f"{rn:02}{day:%Y%m%d}/"+code.rsplit('/',1)[1]):raise ValueError('link/result mismatch')
            rows.append(row)
        except ValueError as e:errors.append(dict(race_no=rn,reason=str(e)))
    missing=set(range(1,13))-seen
    errors.extend(dict(race_no=n,reason='unconfirmed or result absent') for n in sorted(missing))
    if not rows and not errors:raise ValueError('no meeting result units')
    return sorted(rows,key=lambda r:r['race_no']),errors


def allocation(distance,laps):
    first=distance%200 or 200
    ends=[first+200*i for i in range(len(laps))]
    if not laps or ends[-1]!=distance or any(type(t)!=int or t<=0 for t in laps):
        raise ValueError('invalid lap length')
    k=max(i for i in range(1,len(laps)) if 2*ends[i-1]<=distance)
    m=ends[k-1];t=sum(laps[:k])
    return {'early_m':m,'early_ticks':t,'ratio':t*distance/(m*sum(laps))}

def official_laps(u):
    cells=one(u,'result_time_data').xpath('.//tr[th[contains(normalize-space(.),"ハロンタイム")]]/td')
    if len(cells)!=1:raise ValueError('missing laps')
    return [ticks(t.strip()) for t in content(cells[0]).split('-')]

def positions(u):
    tab=one(u,'result_corner_place')
    headings=[content(t) for t in tab.xpath('.//tr/th')]
    if not headings or not re.fullmatch(r'4コーナー(?:\(\d+周目\))?',headings[-1]):
        raise ValueError('final corner not confirmed')
    if not all(re.fullmatch(r'[1-4]コーナー(?:\(\d+周目\))?',h) for h in headings):
        raise ValueError('unrecognized corner headers')
    runners=[]
    for tr in u.xpath('.//tr[td[@class="place"]]'):
        place=content(one(tr,'place'))
        if place in ('取消','除外'):continue
        if not re.fullmatch(r'[1-9]\d*',place):raise ValueError('nonfinish or ambiguous rank')
        num=content(one(tr,'num'));pop=content(one(tr,'pop'))
        ranks=[content(li) for li in one(tr,'corner').xpath('.//li')]
        if not num.isdigit() or not pop.isdigit() or len(ranks)!=len(headings) or not all(r.isdigit() for r in ranks):
            raise ValueError('missing popularity or corner rank')
        runners.append({'num':int(num),'finish':int(place),'popularity':int(pop),
                        'first_corner':int(ranks[0]),'last_corner':int(ranks[-1])})
    n=len(runners)
    if n<3 or len({r['num'] for r in runners})!=n or not any(r['finish']==1 for r in runners):
        raise ValueError('incomplete runners')
    if any(not all(1<=r[k]<=n for k in ('finish','popularity','first_corner','last_corner')) for r in runners):
        raise ValueError('rank outside field')
    first=[r for r in runners if r['first_corner']==1]
    last=[r for r in runners if r['last_corner']==1]
    if not first or not last:raise ValueError('leader missing')
    # All denominators are horses with complete official positions; ties allowed.
    return {'first_corner_name':headings[0],'last_corner_name':headings[-1],
            'runners':runners,'first_leaders':[r['num'] for r in first],
            'last_leaders':[r['num'] for r in last]}

def load_meeting(raw,menu,day,venue):
    rows,errors=parse_meeting(raw,menu,day,venue)
    units={}
    for u in css(html.fromstring(raw),'race_result_unit'):
        a=u.xpath('.//div[@class="race_number"]//img/@alt')
        m=re.fullmatch(r'(\d{1,2})レース',norm(a[0])) if len(a)==1 else None
        if m:units[int(m[1])]=u
    for row in rows:
        u=units[row['race_no']]
        tm=content(one(one(u,'race_header'),'time'))
        m=re.fullmatch(r'発走時刻:(\d{1,2})時(\d{2})分',tm)
        if not m:
            row['start_at']=None;continue
        row['start_at']=datetime.combine(day,datetime.min.time(),JST).replace(hour=int(m[1]),minute=int(m[2])).isoformat()
        laps=official_laps(u)
        if sum(laps)!=row['winning_ticks'] or sum(laps[-3:])!=row['last3f_ticks']:raise ValueError('unexpected lap mismatch')
        row['allocation']=allocation(row['distance'],laps)
        try:row['positions']=positions(u)
        except ValueError as e:row.update(positions=None,position_reason=str(e))
    return rows,errors


def stamp(value):
    t=datetime.fromisoformat(value)
    if t.tzinfo is None:raise ValueError('explicit zoned capture time required')
    return t.astimezone(JST)

def expected_previous(target):
    return target-timedelta(days={5:6,6:1}[target.weekday()]) if target.weekday() in (5,6) else None

def official_source(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.netloc in ('www.jra.go.jp','jra.jp','app.jra.jp','www.keiba.go.jp') and not p.fragment
    except (ValueError,TypeError):return False

def race_row(r):
    p=r.get('positions')
    if p:
        n=len(p['runners'])
        podium=[{'finish':x['finish'],'corner':x['last_corner'],'popularity':x['popularity']} for x in sorted(p['runners'],key=lambda x:x['finish']) if x['finish']<=3]
        leaders=[{'finish':x['finish'],'popularity':x['popularity']} for x in p['runners'] if x['last_corner']==1]
        if not all(1<=x['finish']<=n for x in leaders):raise ValueError('invalid leader')
    else:n=None;podium=None;leaders=None
    a=r['allocation']
    return {'race_no':r['race_no'],'distance':r['distance'],'track':r['track'],'going':r['going'],
            'age_group':r['age_group'],'race_class':r['race_class'],
            'start_at':r['start_at'],'winning_ticks':r['winning_ticks'],'last3f_ticks':r['last3f_ticks'],
            'early_m':a['early_m'],'early_ticks':a['early_ticks'],'record_status':r['record_status'],
            'field_size':n,'podium':podium,'leaders':leaders,'source_url':r['source_url']}

def result_group(rows,day,captured,coverage):
    rr=[race_row(r) for r in rows]
    n=len(rr)
    axis={'total':n,'compared':0,'faster':0,'standard':0,'slower':0,'verdict':'判定保留'}
    return {'date':day.isoformat(),'as_of':captured.isoformat(),
            'source_url':rr[0]['source_url'] if rr else RESULT_INDEX,
            'time':dict(axis,records=sum(r['record_status']=='record' for r in rr),record_ties=sum(r['record_status']=='tie' for r in rr)),
            'last3f':dict(axis),'race_rows':rr,'coverage':coverage}

def add_results(base,entries,folder,now):
    if now.tzinfo is None:raise ValueError('explicit zoned time required')
    if base.get('schema')!=1 or base.get('status') not in ('ready','unconfigured') or not isinstance(base.get('meetings'),list):raise ValueError('invalid base feed')
    import copy
    result=copy.deepcopy(base);meetings={}
    for m in result['meetings']:
        k=(m['venue'],date.fromisoformat(m['date']))
        if k in meetings or not official_source(m['schedule_source']):raise ValueError('invalid meeting identity')
        meetings[k]=m
    latest=stamp(result['updated_at']) if result.get('updated_at') else None
    if latest and latest>now:raise ValueError('future base')
    seen=set()
    for entry in entries:
        key=entry['venue'];venue=next((j for j,k in VENUES.items() if k==key),None)
        day=date.fromisoformat(entry['date']);cap=stamp(entry['captured_at'])
        if not venue or (key,day) in seen or cap>now or cap.date()<day:raise ValueError('invalid or duplicate capture')
        seen.add((key,day))
        raw=(folder/entry['html']).read_bytes();menu=(folder/entry['menu']).read_bytes()
        rows,errors=load_meeting(raw,menu,day,venue)
        usable=[]
        for r in rows:
            # A results page saved before the scheduled start is not accepted.
            if not r.get('start_at') or stamp(r['start_at'])>cap:errors.append({'race_no':r['race_no'],'reason':'start time unverified or future'})
            else:usable.append(r)
        excluded=sum(e['reason']=='障害競走（対象外）' for e in errors)
        unknown=len(errors)-excluded
        if len(usable)+excluded+unknown!=12:raise ValueError('invalid meeting coverage')
        coverage={'expected':12,'confirmed':len(usable),'excluded':excluded,'unknown':unknown}
        if (key,day) not in meetings:
            meetings[key,day]={'venue':key,'date':day.isoformat(),'schedule_source':usable[0]['source_url'] if usable else RESULT_INDEX,'surfaces':{}}
        m=meetings[key,day]
        m.setdefault('surfaces',{})
        for sf,surface in [('芝','turf'),('ダート','dirt')]:
            group=result_group([r for r in usable if r['surface']==sf],day,cap,coverage)
            s=m['surfaces'].setdefault(surface,{})
            if s.get('current') and stamp(s['current']['as_of'])>cap:raise ValueError('older capture cannot replace newer result')
            s['current']=group
        latest=max(latest,cap) if latest else cap
    # Attach only the verified target reference meeting, never an earlier
    # unrelated date on weekends. Existing article and weather objects survive.
    for (key,day),m in meetings.items():
        if key not in VENUES.values():continue
        prior=expected_previous(day)
        if prior is None:
            prior=max((d for k,d in meetings if k==key and day-timedelta(days=7)<=d<day),default=None)
        prev=meetings.get((key,prior))
        if not prev:continue
        for sf in ('turf','dirt'):
            g=prev.get('surfaces',{}).get(sf,{}).get('current')
            if g:
                m.setdefault('surfaces',{}).setdefault(sf,{})['previous']=copy.deepcopy(g)
    if latest is None:raise ValueError('no verified result or schedule')
    result.update(status='ready',updated_at=latest.isoformat(),meetings=sorted(meetings.values(),key=lambda x:(x['venue'],x['date'])))
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--base',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=a.output.resolve()
    if root in out.parents or not out.name.endswith('.candidate.json') or out.exists():p.error('new .candidate.json outside website checkout required')
    base=json.loads(a.base.read_text(encoding='utf-8')) if a.base else {'schema':1,'status':'unconfigured','updated_at':None,'meetings':[]}
    data=json.loads(a.manifest.read_text(encoding='utf-8'))
    result=add_results(base,data,a.manifest.resolve().parent,datetime.now(JST))
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
if __name__=='__main__':main()
