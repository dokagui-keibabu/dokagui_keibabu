#!/usr/bin/env python3
"""Research only. Fetch a JRA meeting once on demand from an official result link.
No continuous polling, publication, TB prediction or live integration.
"""
import argparse
import csv
import json
import re
import subprocess
import unicodedata
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlsplit, parse_qs
from decimal import Decimal
from lxml import html
from clock_adoption import normalized, group_rows, group_key, comparison
from clock_speed_study import BANDS, AXES, signed_difference, label, summarize
from jra_clock_pilot import TARGETS as EXISTING, COURSE_START, parse_text
from nakayama_turf_speed_pilot import TARGETS as TURF

BASE='https://www.jra.go.jp/JRADB/accessS.html'
JST=timezone(timedelta(hours=9))
TARGETS={**EXISTING, **TURF, ('nakayama',1800,'ダート・右'):'nakayama_dirt_1800'}
STARTS={**COURSE_START, **{c:'2024-01-01' for c in TURF.values()},'nakayama_dirt_1800':'2024-01-01'}
ALIASES={'nakayama2000':'nakayama_turf_2000','nakayama2500':'nakayama_turf_2500'}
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

def post_action(doc, prefix, title):
    matches=[]
    for a in doc.xpath('//a[@onclick]'):
        m=re.search(r"doAction\('/JRADB/accessS\.html',\s*'("+prefix+r"\d+/[A-Fa-f0-9]{2})'\)",a.get('onclick'))
        if m and title in content(a): matches.append(m[1])
    if len(set(matches))!=1: raise ValueError('official navigation not found: '+title)
    return matches[0]

def fetch(url=BASE, *, cname=None):
    if cname is None: cname_url(url)
    elif url!=BASE or not re.fullmatch(r'pw01s(?:rl|es)\d+/[A-Fa-f0-9]{2}',cname):raise ValueError('unexpected official navigation')
    cmd=['curl','--fail','--silent','--show-error','--max-time','35','--max-filesize','8000000','-A','Mozilla/5.0']
    if cname is not None:cmd+=['--data-urlencode','cname='+cname]
    return subprocess.run(cmd+[url],check=True,capture_output=True,timeout=40).stdout

def fetch_meeting(seed):
    seed_doc=html.fromstring(fetch(seed))
    menu=fetch(cname=post_action(seed_doc,'pw01srl','レース選択'))
    all_results=fetch(cname=post_action(html.fromstring(menu),'pw01ses','全てのレースを表示'))
    return menu,all_results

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
    if set(out)!=set(range(1,13)):raise ValueError('meeting menu incomplete')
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
    if age not in ('2歳','3歳','3歳以上','4歳以上') or cls not in FINAL_CLASSES:raise ValueError('unresolved category')
    course_text=content(one(header,'course'))
    cm=re.fullmatch(r'コース:([\d,]+)メートル\((芝|ダート)・(右|左)(?:[ ・]+(外))?\)',course_text)
    if not cm:raise ValueError('unsupported surface/course')
    dist=int(cm[1].replace(',',''));sf=cm[2];track=sf+'・'+cm[3]+('・外' if cm[4] else '')
    course=TARGETS.get((VENUES.get(venue),dist,track))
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
                track=track,course=course,age_group=age,race_class=cls,going=gm[1],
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
        if rn in seen:raise ValueError('duplicate result unit')
        if rn is not None:seen.add(rn)
        try:
            row=parse_race(u,day,venue);row['source_url']=urls[row['race_no']]
            # Verify code's published date and race number against the result header.
            code=parse_qs(urlsplit(row['source_url']).query)['CNAME'][0]
            if not code.endswith(f"{rn:02}{day:%Y%m%d}/"+code.rsplit('/',1)[1]):raise ValueError('link/result mismatch')
            rows.append(row)
        except ValueError as e:errors.append(dict(race_no=rn,reason=str(e)))
    missing=set(urls)-seen
    errors.extend(dict(race_no=n,reason='unconfirmed or result absent') for n in sorted(missing))
    if not rows and not errors:raise ValueError('no meeting result units')
    return sorted(rows,key=lambda r:r['race_no']),errors

def history_pdfs(folder,manifest,day):
    import fitz
    targets={k:v for k,v in TARGETS.items() if k[0]=='nakayama'}
    rows=[];omitted=0
    for name,url in manifest.items():
        if not re.fullmatch(r'20\d{2}-\d+nakayama\d+\.pdf',name) or url!=f'https://www.jra.go.jp/datafile/seiseki/report/{name[:4]}/{name}':raise ValueError('unexpected history source')
        if not (folder/name).exists():omitted+=1;continue
        with fitz.open(folder/name) as doc:text='\n'.join(p.get_text() for p in doc)
        rr,au=parse_text(text,name,url,as_of=day,selected=set(targets.values()),targets=targets,course_starts=STARTS)
        if au['issues']:omitted+=1
        else:rows.extend(rr)
    return rows,omitted

def history_merge(rows):
    out={}
    for r in rows:
        r=dict(r,course=ALIASES.get(r['course'],r['course']))
        k=(r['course'],r['date'],int(r['race_no']))
        fields=('age_group','race_class','going','winning_ticks','last3f_ticks')
        if k in out:
            if any(str(r[f])!=str(out[k][f]) for f in fields):raise ValueError('history conflict '+str(k))
        else:out[k]=r
    return list(out.values())

def compare(rows,history,day):
    rr,audit=normalized(history,course_starts=STARTS)
    groups=group_rows(rr)
    for r in rows:
        data={}
        if r['course']:
            group=groups.get(group_key(r),[])
            for metric,axis in AXES.items():
                b=comparison(group,day,r['going'],metric,r[metric]/10)
                for key in ('good','same'):
                    ref=b[key]
                    d=signed_difference(r[metric]/10,ref['seconds'],axis,r['distance']) if ref['status']=='candidate' else None
                    ref.update(delta_scaled=float(d) if d is not None else None, provisional_label=label(d,BANDS[axis]))
                data[axis]=b
        r['comparisons']=data
    return audit

def make_snapshot(rows,errors,day,venue,checked,history,omitted=0):
    audit=compare(rows,history,day)
    return dict(schema=1,research_only=True,kind='official_local',date=day.isoformat(),venue=venue,
      checked_at=checked.isoformat(),expected_races=12,races=rows,unavailable=errors,
      history_audit=audit,history_omitted_days=omitted,
      note='取得時点で確定した結果。レコード表示は当該レースの客観的な速さのみ。TBは判定しない。')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--date',required=True,type=date.fromisoformat);p.add_argument('--venue',required=True,choices=VENUES)
    p.add_argument('--seed-url');p.add_argument('--html',type=Path);p.add_argument('--menu',type=Path);p.add_argument('--cache',type=Path)
    p.add_argument('--csv',type=Path,action='append',default=[]);p.add_argument('--pdfs',type=Path);p.add_argument('--manifest',type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    if a.seed_url:
        menu,raw=fetch_meeting(a.seed_url)
        if a.cache:a.cache.mkdir(parents=True,exist_ok=True);(a.cache/'menu.html').write_bytes(menu);(a.cache/'all.html').write_bytes(raw)
        checked=datetime.now(JST); timestamp_kind='取得完了時刻'
    elif a.html and a.menu:
        raw=a.html.read_bytes();menu=a.menu.read_bytes()
        checked=datetime.fromtimestamp(a.html.stat().st_mtime,JST); timestamp_kind='保存ファイル更新時刻'
    else:p.error('provide seed URL or both saved menu and results')
    rows,errors=parse_meeting(raw,menu,a.date,a.venue)
    history=[];omitted=0
    for f in a.csv:
        with f.open(encoding='utf-8-sig',newline='') as inp:history.extend(csv.DictReader(inp))
    if a.pdfs and a.manifest:
        more,omitted=history_pdfs(a.pdfs,json.loads(a.manifest.read_text()),a.date);history.extend(more)
    snap=make_snapshot(rows,errors,a.date,a.venue,checked,history_merge(history),omitted)
    snap['timestamp_kind']=timestamp_kind
    a.output.write_text(json.dumps(snap,ensure_ascii=False,indent=2))
    print(f"{len(rows)}/12 confirmed; {len(errors)} unavailable; {omitted} historical days omitted")
if __name__=='__main__':main()
