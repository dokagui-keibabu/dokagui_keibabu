#!/usr/bin/env python3
"""Research-only TB evidence: official result facts, prior lap allocation, reviewed articles.
No automatic TB or horse recommendation. Output stays local.
"""
import argparse
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import quantiles
from urllib.parse import urlsplit
from lxml import html
from jra_daily_results import (JST, TARGETS, STARTS, VENUES, css, one, content,
    norm, ticks, parse_meeting)
from jra_clock_pilot import HEADER_ALL, parse_text, LAP, lap_ticks
from clock_adoption import STANDARD
from jra_previous_meeting import previous_evidence

CLASS_FLOOR=STANDARD
BANDS=('前半寄り','中央域','後半寄り','未分類')
NEWS_KINDS=('騎手の見解','記者の見解','記事掲載の測定値')
SIDE_TAGS=('外を評価','内を評価','内外差小さい','方向の言及なし')
# The early portion is the last official lap boundary at or before halfway.
# Ratio is early time per metre / full-race time per metre, not absolute pace.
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
        if not m:raise ValueError('missing start time')
        row['start_at']=datetime.combine(day,datetime.min.time(),JST).replace(hour=int(m[1]),minute=int(m[2])).isoformat()
        laps=official_laps(u)
        if sum(laps)!=row['winning_ticks'] or sum(laps[-3:])!=row['last3f_ticks']:raise ValueError('unexpected lap mismatch')
        row['allocation']=allocation(row['distance'],laps)
        try:row['positions']=positions(u)
        except ValueError as e:row.update(positions=None,position_reason=str(e))
    return rows,errors

def history_allocations(folder,manifest,as_of):
    import fitz
    targets={k:v for k,v in TARGETS.items() if k[0]=='nakayama'}
    distances={v:k[1] for k,v in targets.items()}
    rows=[];omitted=0
    for name,url in manifest.items():
        if not re.fullmatch(r'20\d{2}-\d+nakayama\d+\.pdf',name) or url!=f'https://www.jra.go.jp/datafile/seiseki/report/{name[:4]}/{name}':raise ValueError('unexpected PDF source')
        if not (folder/name).exists():omitted+=1;continue
        with fitz.open(folder/name) as doc:t='\n'.join(p.get_text() for p in doc)
        t=norm_pdf(t)
        rr,au=parse_text(t,name,url,as_of=as_of,selected=set(targets.values()),targets=targets,course_starts=STARTS)
        if au['issues']:omitted+=1;continue
        hs=list(HEADER_ALL.finditer(t));blocks={int(h['race_no']):t[h.start():hs[i+1].start() if i+1<len(hs) else len(t)] for i,h in enumerate(hs)}
        for r in rr:
            b=blocks[r['race_no']].split('ハロンタイム',1)[1].split('通過タイム',1)[0]
            laps=[lap_ticks(x) for x in LAP.finditer(b)]
            if sum(laps)!=r['winning_ticks'] or sum(laps[-3:])!=r['last3f_ticks']:raise ValueError('history laps mismatch')
            r['allocation']=allocation(distances[r['course']],laps)
            rows.append(r)
    return rows,omitted

def norm_pdf(t):
    import unicodedata
    return unicodedata.normalize('NFKC',t)

def pace_band(row,history):
    # Exact current surface/course and going; age/class matches preferred.
    # Wider same-course/going is only a labelled reference, not S/M/H.
    day=date.fromisoformat(row['date'])
    rr=[r for r in history if r.get('course') and r['course']==row['course'] and r['going']==row['going']
        and day-timedelta(days=730)<=date.fromisoformat(r['date'])<day
        and r.get('age_group') in ('2歳','3歳','3歳以上','4歳以上')
        and r.get('race_class') in ('新馬','未勝利','1勝クラス','2勝クラス','3勝クラス','オープン','GI','GII','GIII','L')]
    for strict in (True,False):
        rrr=[r for r in rr if not strict or (r['age_group'],r['race_class'])==(row['age_group'],row['race_class'])]
        for window in (365,730):
            pool=[r for r in rrr if date.fromisoformat(r['date'])>=day-timedelta(days=window)]
            n=len(pool);days=len({r['date'] for r in pool})
            if n<CLASS_FLOOR[0] or days<CLASS_FLOOR[1]:continue
            q1,med,q3=quantiles([r['allocation']['ratio'] for r in pool],n=4,method='inclusive')
            if q1==q3:continue
            x=row['allocation']['ratio']
            label='前半寄り' if x<q1 else '後半寄り' if x>q3 else '中央域'
            return {'band':label,'scope':'同条件' if strict else '同コース・同馬場（参考）',
                    'n':n,'days':days,'window':window,'q1':q1,'median':med,'q3':q3}
    return {'band':'未分類','scope':'基準不足','n':len(rr),'days':len({r['date'] for r in rr})}

def count(rows):
    out={'races':len(rows),'complete':0,'first_leader_races':0,'first_leader_top3':0,
         'first_leader_nonfav_races':0,'first_leader_nonfav_top3':0,
         'last_leader_races':0,'last_leader_top3':0,'changed_leader_races':0,
         'front_horses':0,'front_top3':0,'other_horses':0,'other_top3':0,
         'front_nonfav_horses':0,'front_nonfav_top3':0,'top3_horses':0,
         'top3_rear_half':0,'top3_rear_half_nonfav':0}
    for r in rows:
        p=r.get('positions')
        if not p:continue
        out['complete']+=1
        horses=p['runners'];n=len(horses)
        first=[h for h in horses if h['first_corner']==1];last=[h for h in horses if h['last_corner']==1]
        if len(first)==1:
            out['first_leader_races']+=1
            out['first_leader_top3']+=first[0]['finish']<=3
            if first[0]['popularity']>=4:
                out['first_leader_nonfav_races']+=1
                out['first_leader_nonfav_top3']+=first[0]['finish']<=3
        if len(last)==1:
            out['last_leader_races']+=1
            out['last_leader_top3']+=last[0]['finish']<=3
        if len(first)==len(last)==1 and first[0]['num']!=last[0]['num']:out['changed_leader_races']+=1
        for h in horses:
            front=h['last_corner']<=3;top=h['finish']<=3;nonfav=h['popularity']>=4
            out['front_horses' if front else 'other_horses']+=1
            out['front_top3' if front else 'other_top3']+=top
            out['top3_horses']+=top
            if front and nonfav:
                out['front_nonfav_horses']+=1;out['front_nonfav_top3']+=top
            if top and h['last_corner']>n/2:
                out['top3_rear_half']+=1;out['top3_rear_half_nonfav']+=nonfav
    return out

def groups(rows):
    result=[]
    for sf,g in sorted({(r['surface'],r['going']) for r in rows}):
        rs=[r for r in rows if (r['surface'],r['going'])==(sf,g)]
        bands=[]
        for b in BANDS:
            br=[r for r in rs if r['pace']['band']==b]
            if br:bands.append({'band':b,**count(br)})
        result.append({'surface':sf,'going':g,**count(rs),'bands':bands,
                       'tb_status':'未判定','reason':'当日の観測値。過去の同条件比較はレース別の参考欄を確認'})
    return result

def validated_articles(data,day,venue):
    out=[];seen=set()
    for item in data:
        a=dict(item)
        p=urlsplit(a['url']);stamp=datetime.fromisoformat(a['published_at'])
        if p.scheme!='https' or not p.hostname or p.username or p.password or not stamp.tzinfo:
            raise ValueError('invalid article link/time')
        stamp=stamp.astimezone(JST)
        if stamp.date()!=day or a['venue']!=venue:
            raise ValueError('article date/venue mismatch')
        observed=date.fromisoformat(a['observed_date'])
        if observed>stamp.date() or a['surface'] not in ('芝','ダート','両方','未特定') or a['kind'] not in NEWS_KINDS or a['side'] not in SIDE_TAGS:
            raise ValueError('invalid article classification')
        if a['kind']=='記事掲載の測定値' and a['side']!='方向の言及なし':raise ValueError('measurement cannot establish TB')
        if not all(isinstance(a[k],str) and 0<len(a[k])<=250 for k in ('summary','publisher','speaker')):raise ValueError('article metadata missing')
        # Dedup identical source+speaker+surface entry; not a vote count.
        k=(a['url'],a['speaker'],a['surface'],a['kind'])
        if k in seen:raise ValueError('duplicate evidence')
        seen.add(k);a['published_at']=stamp.isoformat();out.append(a)
    return sorted(out,key=lambda a:a['published_at'])

def historical_position_reference(row,prior,history):
    # A descriptive course/going context only; do not call it a normal TB.
    day=date.fromisoformat(row['date'])
    pool=[r for r in prior if row.get('course') and r['course']==row['course']
          and r['going']==row['going'] and r.get('positions') and
          max(day-timedelta(days=730),date.fromisoformat(STARTS[row['course']]))<=date.fromisoformat(r['date'])<day]
    strict=[]
    if row['pace']['band']!='未分類':
        for r in pool:
            # Class, age and allocation band must match; no labels invented for historical rows.
            p=pace_band(r,history)
            if (r['race_class'],r['age_group'],p['band'],p['scope'])==(row['race_class'],row['age_group'],row['pace']['band'],row['pace']['scope']):
                strict.append(r)
    def ref(rs):
        n=len(rs); days=len({r['date'] for r in rs})
        return {'n':n,'days':days,'status':'参考' if n>=8 and days>=4 else '基準不足',
                'counts':count(rs) if n>=8 and days>=4 else None}
    return {'course_going':ref(pool),'matched':ref(strict)}

def view_at(rows,articles,cutoff):
    target=next((r for r in rows if r['race_no']==cutoff),None)
    selected=[r for r in rows if r['race_no']<cutoff]
    if cutoff==13:news=articles
    elif target:news=[a for a in articles if datetime.fromisoformat(a['published_at'])<datetime.fromisoformat(target['start_at'])]
    else:news=[]
    return {'groups':groups(selected),'race_nos':[r['race_no'] for r in selected],
            'article_indexes':[i for i,a in enumerate(articles) if a in news],
            'article_cutoff':target['start_at'] if target else None,
            'article_time_unknown':cutoff!=13 and target is None}

def snapshot(rows,errors,history,articles,day,venue,checked,omitted,prior=(),weather=None,meeting_errors=None):
    ids=set()
    for r in prior:
        key=(r['date'],r['venue'],r['race_no'])
        if key in ids:raise ValueError('duplicate historical meeting')
        ids.add(key)
        if date.fromisoformat(r['date'])>=day:raise ValueError('historical meeting must precede target')
    for row in rows:
        row['pace']=pace_band(row,history)
        row['historical_positions']=historical_position_reference(row,prior,history)
    articles=validated_articles(articles,day,venue)
    return {'schema':'tb-observations-1','research_only':True,'kind':'official_local',
            'date':day.isoformat(),'venue':venue,'checked_at':checked.isoformat(),
            'races':rows,'unknown_races':errors,'articles':articles,
            'views':{str(c):view_at(rows,articles,c) for c in range(1,14)},
            'historical_lap_rows':len(history),'history_omitted_days':omitted,
            'previous_meeting':previous_evidence(day,venue,prior,history,count,pace_band,weather,meeting_errors),
            'groups':groups(rows),'historical_position_days':len({r['date'] for r in prior}),
            'historical_position_races':sum(bool(r.get('positions')) for r in prior),
            'tb_status':'未判定','note':'観測と判断を分離。フラットの自動認定もしない。'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--date',required=True,type=date.fromisoformat);p.add_argument('--venue',required=True,choices=VENUES)
    p.add_argument('--html',type=Path);p.add_argument('--menu',type=Path)
    p.add_argument('--reference-only',action='store_true',help='当日の成績が未確定でも前回開催・天候を表示する')
    p.add_argument('--pdfs',type=Path);p.add_argument('--manifest',type=Path)
    p.add_argument('--articles',type=Path);p.add_argument('--weather',type=Path);p.add_argument('--history-meeting',nargs=3,action='append',default=[],metavar=('DATE','HTML','MENU'));p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    if a.reference_only:
        if a.html or a.menu:p.error('--reference-only cannot include current results')
        rows,errors=[],[]
    else:
        if not (a.html and a.menu):p.error('--html and --menu are required unless --reference-only')
        rows,errors=load_meeting(a.html.read_bytes(),a.menu.read_bytes(),a.date,a.venue)
    history=[];omitted=0
    if a.pdfs and a.manifest:history,omitted=history_allocations(a.pdfs,json.loads(a.manifest.read_text()),a.date)
    articles=json.loads(a.articles.read_text()) if a.articles else []
    prior=[];meeting_errors={}
    for d,h,m in a.history_meeting:
        previous,issues=load_meeting(Path(h).read_bytes(),Path(m).read_bytes(),date.fromisoformat(d),a.venue);prior.extend(previous);meeting_errors[d]=issues
    weather=json.loads(a.weather.read_text()) if a.weather else None
    result=snapshot(rows,errors,history,articles,a.date,a.venue,datetime.now(JST),omitted,prior,weather,meeting_errors)
    # Timestamp is analysis time, not claim of live article/result retrieval.
    result['result_file_updated_at']=datetime.fromtimestamp(a.html.stat().st_mtime,JST).isoformat() if a.html else None
    result['reference_only']=a.reference_only
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('Races:',len(rows),'complete positions:',sum(bool(r['positions']) for r in rows),
          'pace history:',len(history),'omitted days:',omitted,'articles:',len(articles))
if __name__=='__main__':main()
