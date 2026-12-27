#!/usr/bin/env python3
"""Convert saved official NAR meeting menus and final result pages offline.
No network, benchmark, TB decision, or automatic publishing.
"""
import argparse
import copy
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from lxml import html
from jra_result_reference import JST, norm, content, one, css, ticks, stamp, official_source

BASE='https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/'
VENUES={'urawa':('浦和',18,'左'),'sonoda':('園田',27,'右'),'nagoya':('名古屋',24,'右')}
GOING=('良','稍重','重','不良')
MAX_RACES=15

def official_url(day, venue, rn=None):
    code=VENUES[venue][1]
    params={'k_babaCode':code,'k_raceDate':day.strftime('%Y/%m/%d')}
    if rn is not None:params['k_raceNo']=rn
    return BASE+('RaceList' if rn is None else 'RaceMarkTable')+'?'+urlencode(params)

def check_url(raw,day,venue,rn=None):
    u=urlsplit(raw)
    expected=urlsplit(official_url(day,venue,rn))
    if (u.scheme,u.netloc,u.path)!=(expected.scheme,expected.netloc,expected.path) or u.fragment or parse_qs(u.query)!=parse_qs(expected.query):
        raise ValueError('official NAR date/venue/race URL mismatch')
    return raw

def parse_menu(raw,day,venue,url):
    check_url(url,day,venue)
    doc=html.fromstring(raw)
    tab=one(doc,'raceTable')
    tables=tab.xpath('./table[not(@class)][.//tr[@class="subHeader"]]')
    if len(tables)!=1:raise ValueError('unknown NAR race menu')
    table=tables[0]
    hd=table.xpath('.//tr[1]/th')
    if len(hd)!=1 or not re.fullmatch(rf'{day.year}年{day.month}月{day.day}日\([^)]*\) {VENUES[venue][0]}競馬 当日メニュー',content(hd[0])):
        raise ValueError('NAR menu date/venue mismatch')
    hdr=[content(x) for x in one(table,'subHeader').xpath('./th')]
    if hdr!=['競走','発走時刻','変更','競走種類','競走名・出馬表','コース','天候','馬場','頭数','オッズ・映像・成績']:
        raise ValueError('unknown NAR schedule columns')
    rows={}
    for tr in table.xpath('.//tr[td]'):
        cells=tr.xpath('./td')
        if len(cells)!=10:raise ValueError('unexpected schedule row')
        v=[content(td) for td in cells]
        m=re.fullmatch(r'(\d+)R',v[0])
        if not m or not 1<=int(m[1])<=MAX_RACES or int(m[1]) in rows:raise ValueError('invalid race number')
        rn=int(m[1])
        link=cells[-1].xpath('.//a[contains(@href,"RaceMarkTable")]/@href')
        if len(link)>1:raise ValueError('ambiguous official result link')
        result_url=check_url(urljoin(BASE,link[0]),day,venue,rn) if link else None
        tm=re.fullmatch(r'(\d{1,2}):(\d{2})',v[1])
        start=datetime.combine(day,datetime.min.time(),JST).replace(hour=int(tm[1]),minute=int(tm[2])) if tm else None
        course=re.fullmatch(r'(右|左)([\d,]+)m',v[5])
        rows[rn]={'url':result_url,'start':start,'name':v[4],'type':v[3],
                  'distance':int(course[2].replace(',','')) if course else None,'direction':course[1] if course else None,
                  'going':v[7],'field_size':int(v[8]) if v[8].isdigit() else None}
    if not rows or set(rows)!=set(range(1,len(rows)+1)):raise ValueError('incomplete NAR menu race numbering')
    return rows

def timing(doc,distance,winning):
    # Some official NAR pages do not publish either all laps or some timing fields.
    # Do not replace the race's 3F by the winning horse's 3F.
    tables=[t for el in css(doc,'timeTable') for t in el.xpath('./table')]
    closing=None;early_m=None;early_ticks=None;laps=None
    for t in tables:
        for tr in t.xpath('.//tr[td]'):
            v=[content(td) for td in tr.xpath('./td')]
            if not v:continue
            if v[0]=='上がりタイム':
                h=[content(th) for th in t.xpath('.//thead/tr/th')]
                if len(h)==len(v) and h.count('3F')==1:
                    val=v[h.index('3F')]
                    if val:
                        n=ticks(val)
                        if not 250<=n<=650 or n>=winning:raise ValueError('invalid race 3F')
                        if closing is not None:raise ValueError('duplicate race 3F')
                        closing=n
            elif v[0]=='ハロンタイム':
                if not any(v[1:]):continue
                if laps is not None:raise ValueError('duplicate laps')
                hd=[content(th) for th in t.xpath('.//thead/tr/th')][1:]
                if len(hd)!=len(v)-1 or not all(re.fullmatch(r'\d+m',x) for x in hd):raise ValueError('lap distance unknown')
                ends=[int(x[:-1]) for x in hd];laps=[ticks(x) for x in v[1:]]
                if not ends or ends[-1]!=distance or ends[0]!=(distance%200 or 200) or any(b-a!=200 for a,b in zip(ends,ends[1:])) or sum(laps)!=winning:raise ValueError('lap/winner mismatch')
                # Verify only where the final 600m really consists of three 200m intervals.
                last=sum(laps[-3:])
                if len(laps)>=4 and closing is not None and last!=closing:raise ValueError('lap/3F mismatch')
                i=max((i for i,d in enumerate(ends) if d<=distance/2),default=None)
                if i is not None:early_m,early_ticks=ends[i],sum(laps[:i+1])
    # Closing may appear after the lap section, so confirm after parsing as well.
    if closing is not None and early_m is not None and len(laps)>=4 and sum(laps[-3:])!=closing:raise ValueError('lap/3F mismatch')
    return closing,early_m,early_ticks

def parse_positions(doc, rows, scheduled_size):
    cols=css(doc,'cornerPassTable')
    if len(cols)!=1:raise ValueError('4th corner not confirmed')
    h=[content(x) for x in cols[0].xpath('.//tr/td[1]')]
    if not h or not re.fullmatch(r'4(?:角|コーナー)(?:\(\d+周目\))?',h[-1]):raise ValueError('4th corner not confirmed')
    if len(rows)!=scheduled_size:raise ValueError('scheduled field differs from official result')
    runners=[]
    for r in rows:
        place=r['a']
        if place in ('取消','除外','競走除外','出走取消') or (not place and r['l'] in ('取消','除外','競走除外','出走取消')):continue
        if not re.fullmatch(r'[1-9]\d*',place) or not r['c'].isdigit() or not r['o'].isdigit():raise ValueError('position field incomplete')
        ranks=r.get('n','').split('-')
        if len(ranks)!=len(h) or not all(x.isdigit() for x in ranks):raise ValueError('corner ranks missing')
        runners.append({'num':int(r['c']),'finish':int(place),'corner':int(ranks[-1]),'popularity':int(r['o'])})
    n=len(runners)
    if n<3 or len({x['num'] for x in runners})!=n or not all(1<=r[k]<=n for r in runners for k in ('finish','corner','popularity')):raise ValueError('position field invalid')
    podium=[{k:r[k] for k in ('finish','corner','popularity')} for r in sorted(runners,key=lambda r:r['finish']) if r['finish']<=3]
    leaders=[{k:r[k] for k in ('finish','popularity')} for r in runners if r['corner']==1]
    if len(podium)<3 or not any(r['finish']==1 for r in podium) or not leaders:raise ValueError('missing podium or leaders')
    return n,podium,leaders

def parse_race(raw,day,venue,rn,scheduled,cap):
    if not scheduled['url'] or not scheduled['start'] or scheduled['start']>cap:raise ValueError('race not confirmed or start time unavailable')
    doc=html.fromstring(raw)
    hs=[h for h in doc.xpath('//h4') if '競走成績' in content(h)]
    if len(hs)!=1:raise ValueError('NAR result header missing')
    datehead=content(hs[0]).replace(' ','')
    v=VENUES[venue][0]
    if not re.fullmatch(rf'{day.year}年{day.month}月{day.day}日\([^)]*\){v}第{rn}競走競走成績',datehead):raise ValueError('result date/venue/race mismatch')
    rt=one(doc,'raceTitle')
    h3=rt.xpath('./h3')
    if len(h3)!=1 or not content(h3[0]):raise ValueError('race title missing')
    # Official menu may abbreviate names or omit readings and sex/age restrictions.
    name=content(h3[0])
    if len(name)>120:raise ValueError('race name too long')
    info=one(rt,'dataArea').xpath('./li')
    if not info:raise ValueError('race conditions missing')
    m=re.fullmatch(r'ダート\s+([\d,]+)m\((右|左)\)\s+天候\s*:\s*\S+\s+馬場\s*:\s*(稍重|不良|重|良)\s+(.+)',content(info[0]))
    if not m:raise ValueError('not a supported dirt race')
    distance=int(m[1].replace(',',''));direction=m[2];going=m[3]
    if (distance,direction,going)!=(scheduled['distance'],scheduled['direction'],scheduled['going']) or direction!=VENUES[venue][2]:raise ValueError('menu/result race conditions mismatch')
    if not 800<=distance<=5000:raise ValueError('unsupported distance')
    age=re.search(r'([234]歳(?:以上)?|一般)',m[4])
    age_group=age[1] if age else '年齢条件未確認'
    grade=one(doc,'gradeTable')
    colheads=grade.xpath('.//tr[th]/th')
    hmap={c.get('class','').split()[0]:''.join(content(c).split()) for c in colheads if c.get('class')}
    if any(hmap.get(k)!=w for k,w in {'a':'着順','c':'馬番','k':'タイム','l':'着差','o':'人気'}.items()):raise ValueError('result columns changed')
    if 'n' in hmap and hmap['n']!='コーナー通過順':raise ValueError('corner column changed')
    rows=[];markers=[]
    for tr in grade.xpath('.//tr[td]'):
        rr={}; els={}
        for c in tr.xpath('./td'):
            k=c.get('class','').split()
            if not k:continue
            if k[0] in rr:raise ValueError('duplicate result field')
            rr[k[0]]=content(c);els[k[0]]=c
        if not {'a','c','k','l','o'}<=rr.keys():raise ValueError('result row incomplete')
        if rr['a']=='1':
            mark=' '.join(rr[k]+' '+' '.join(els[k].xpath('.//img/@alt')) for k in ('k','l'))
            if 'タイレコード' in mark or 'レコードタイ' in mark:markers.append('tie')
            elif 'レコード' in mark:markers.append('record')
        rows.append(rr)
    winners=[r for r in rows if r['a']=='1']
    # A confirmed result requires the official final payback section and winner match.
    # The payback amounts themselves are not retained.
    refunds=css(doc,'newRefundTable')
    if len(refunds)!=1 or not winners:raise ValueError('unconfirmed result')
    paid=[];in_win=False
    for tr in refunds[0].xpath('.//tr[td]'):
        cells=tr.xpath('./td');v=[content(c) for c in cells]
        if not v:continue
        if cells[0].get('class')=='title':
            in_win=v[0]=='単勝';v=v[1:]
        if in_win and len(v)>=2 and v[0].isdigit() and re.fullmatch(r'[\d,]+円',v[1]):paid.append(int(v[0]))
    if not paid or set(paid)!={int(r['c']) for r in winners}:raise ValueError('winner not confirmed by official payback')
    times=set()
    for winner in winners:
        cleaned=re.sub(r'\s*(?:タイレコード|レコードタイ|レコード)\s*','',winner['k'])
        times.add(ticks(cleaned,clock=True))
    if len(times)!=1 or len(set(markers))>1:raise ValueError('inconsistent winner clock or record')
    winning=times.pop()
    if not distance/25*10<=winning<=distance/8*10:raise ValueError('invalid winning clock')
    closing,early_m,early_ticks=timing(doc,distance,winning)
    try:field,podium,leaders=parse_positions(doc,rows,scheduled['field_size'])
    except ValueError:field=podium=leaders=None
    return {'race_no':rn,'distance':distance,'track':'ダート・'+direction,'going':going,
            'age_group':age_group,'race_class':name,'start_at':scheduled['start'].isoformat(),
            'winning_ticks':winning,'last3f_ticks':closing,'early_m':early_m,'early_ticks':early_ticks,
            'record_status':markers[0] if markers else 'not_marked','field_size':field,'podium':podium,'leaders':leaders,
            'source_url':scheduled['url']}

def load_meeting(entry,folder,now):
    venue=entry['venue'];day=date.fromisoformat(entry['date']);cap=stamp(entry['captured_at'])
    if venue not in VENUES or cap>now or cap.date()<day:raise ValueError('invalid NAR capture')
    menu=parse_menu((folder/entry['menu']).read_bytes(),day,venue,entry['menu_url'])
    files=entry['races']
    if not isinstance(files,dict) or set(files)-{str(n) for n in menu}:raise ValueError('unknown race file')
    rows=[];issues=[]
    for n,scheduled in menu.items():
        try:
            if str(n) not in files:raise ValueError('result not captured')
            rows.append(parse_race((folder/files[str(n)]).read_bytes(),day,venue,n,scheduled,cap))
        except (ValueError,OSError) as e:issues.append({'race_no':n,'reason':str(e)})
    total=len(rows);axis={'total':total,'compared':0,'faster':0,'standard':0,'slower':0,'verdict':'判定保留'}
    g={'date':day.isoformat(),'as_of':cap.isoformat(),'source_url':entry['menu_url'],
       'time':dict(axis,records=sum(r['record_status']=='record' for r in rows),record_ties=sum(r['record_status']=='tie' for r in rows)),
       'last3f':dict(axis),'race_rows':rows,'coverage':{'expected':len(menu),'confirmed':total,'excluded':0,'unknown':len(issues)}}
    return venue,day,cap,g,issues

def add_results(base,entries,folder,now):
    if now.tzinfo is None or base.get('schema')!=1 or base.get('status') not in ('ready','unconfigured') or not isinstance(base.get('meetings'),list):raise ValueError('invalid base or time')
    result=copy.deepcopy(base);meetings={}
    for m in result['meetings']:
        k=(m['venue'],date.fromisoformat(m['date']))
        if k in meetings or not official_source(m['schedule_source']):raise ValueError('invalid meeting identity')
        meetings[k]=m
    latest=stamp(result['updated_at']) if result.get('updated_at') else None
    if latest and latest>now:raise ValueError('future base')
    seen=set();audit=[]
    for e in entries:
        v,d,cap,g,issues=load_meeting(e,folder,now);k=(v,d)
        if k in seen:raise ValueError('duplicate capture')
        seen.add(k)
        m=meetings.setdefault(k,{'venue':v,'date':d.isoformat(),'schedule_source':g['source_url'],'surfaces':{}})
        s=m.setdefault('surfaces',{}).setdefault('dirt',{})
        if s.get('current') and stamp(s['current']['as_of'])>cap:raise ValueError('older capture cannot replace newer')
        s['current']=g
        latest=max(latest,cap) if latest else cap
        audit.append({'venue':v,'date':d.isoformat(),'coverage':g['coverage'],'issues':issues})
    # Local tracks run on weekdays as well as weekends: attach only the nearest confirmed schedule.
    for (v,d),m in meetings.items():
        if v not in VENUES:continue
        prior=max((p for k,p in meetings if k==v and d-timedelta(days=7)<=p<d),default=None)
        if prior is None:continue
        g=meetings[v,prior].get('surfaces',{}).get('dirt',{}).get('current')
        if g:m.setdefault('surfaces',{}).setdefault('dirt',{})['previous']=copy.deepcopy(g)
    if latest is None:raise ValueError('no verified result or schedule')
    result.update(status='ready',updated_at=latest.isoformat(),meetings=sorted(meetings.values(),key=lambda x:(x['venue'],x['date'])))
    return result,audit

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--base',type=Path);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if Path(__file__).resolve().parents[1] in out.parents or not out.name.endswith('.candidate.json') or out.exists():p.error('new .candidate.json outside website checkout required')
    base=json.loads(a.base.read_text()) if a.base else {'schema':1,'status':'unconfigured','updated_at':None,'meetings':[]}
    result,audit=add_results(base,json.loads(a.manifest.read_text()),a.manifest.resolve().parent,datetime.now(JST))
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(audit,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
