#!/usr/bin/env python3
"""Private research of official NAR monthly CSV archives; no network or publishing.

Use race-list for race-wide last 3F, horse-list only for the winner clock.
Retain original race conditions and class label; no guessed values.
"""
import argparse
import csv
import io
import json
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlencode

from clock_reference import COURSE_START
from jra_clock_pilot import compare

TARGETS = {('浦和','2000','ダート','左'): ('urawa2000',18),
           ('名古屋','2000','ダート','右'): ('nagoya2000',24),
           ('園田','1400','ダート','右'): ('sonoda1400',27)}
KEY = ('競馬場','競走年月日','レース番号')
LAPS = [f'ハロンタイム{i}' for i in range(1,16)]
RACE_COLS = {*KEY,'競走種類名称','レース名','芝ダート区分','回り','距離','馬場','条件','上がり3F',*LAPS}
HORSE_COLS = {*KEY,'着順','タイム','馬番'}

def norm(s):
    return unicodedata.normalize('NFKC',s).strip()

def time_ticks(s):
    """NAR compact M/S/tenths format: 2043 = 2:04.3, not 204.3s."""
    if not re.fullmatch(r'\d{3,4}',s):
        raise ValueError('invalid winner clock')
    m=int(s[:-3] or '0'); sec=int(s[-3:-1]); tenth=int(s[-1])
    if sec>=60: raise ValueError('invalid winner seconds')
    return m*600+sec*10+tenth

def decimal_ticks(s):
    try: x=Decimal(s)*10
    except InvalidOperation as e: raise ValueError('invalid decimal clock') from e
    if not x.is_finite() or x<=0 or x!=x.to_integral_value():
        raise ValueError('invalid clock precision')
    return int(x)

def age_class(r):
    cond=norm(r['条件']); name=norm(r['レース名']); typ=norm(r['競走種類名称'])
    ages=re.search(r'([234]歳(?:以上)?|一般)',cond)
    age=ages[1] if ages else '年齢確認要'
    weight=next((w for w in ('ハンデ','別定','定量','馬齢') if w in cond),'不明')
    sex='牝馬限定' if re.search(r'牝馬限定|牝馬選抜|牝馬オープン|牝馬重賞|牝馬特別',name+cond) else '性別条件確認要'
    grade=re.search(r'(?<![A-Za-z])(?:Jpn|G)(?:III|II|I)(?![A-Za-z])',name,re.I)
    if grade:
        cls=grade[0].replace('JPN','Jpn')
    elif typ=='重賞':
        # Local grades and conditions vary; retain but not pool unknown-grade races.
        cls='地方重賞・確認要'
    else:
        # Keep mixed grades together as their own group; do not split or promote.
        classes=tuple(dict.fromkeys(re.findall(r'[ABC](?:[1-9]|(?=[ABC]|級|特別|\s|$))',name)))
        if classes: cls='+'.join(sorted(classes))
        elif 'オープン' in name: cls='オープン'
        elif '未勝利' in name: cls='未勝利'
        elif '新馬' in name or '初出走' in name: cls='新馬・初出走'
        else: cls='分類確認要'
    if '確認要' in age:cls+='・年齢確認要'
    return age,cls,sex,weight

def key(r):
    return tuple(r[k] for k in KEY)

def load_csv(z, name, cols):
    raw=z.read(name)
    try: s=raw.decode('utf-8-sig')
    except UnicodeDecodeError: s=raw.decode('cp932')
    reader=csv.DictReader(io.StringIO(s))
    if reader.fieldnames is None or not cols.issubset(reader.fieldnames) or len(reader.fieldnames)!=len(set(reader.fieldnames)):
        raise ValueError('unexpected official CSV header')
    rows=list(reader)
    if any(None in r or any(v is None for v in r.values()) for r in rows): raise ValueError('malformed CSV row')
    return rows

def parse_month(p, as_of):
    month=p.stem
    if not re.fullmatch(r'20\d{2}(?:0[1-9]|1[0-2])',month):
        raise ValueError('invalid month filename')
    with zipfile.ZipFile(p) as z:
        races=load_csv(z,month+'_racelist.csv',RACE_COLS)
        horses=load_csv(z,month+'_horselist.csv',HORSE_COLS)
    wins=defaultdict(list); horses_seen=set()
    for h in horses:
        if not h['競走年月日'].startswith(month):raise ValueError('horse month mismatch')
        if h['競馬場'] not in {x[0] for x in TARGETS}:continue
        hk=key(h)+(h['馬番'],)
        if hk in horses_seen: raise ValueError('duplicate horse row')
        horses_seen.add(hk)
        if h['着順']=='1':wins[key(h)].append(h['タイム'])
    seen=set();out=[];audit=Counter(); issues=[]
    for r in races:
        if not r['競走年月日'].startswith(month):raise ValueError('race month mismatch')
        k=key(r)
        if k in seen:raise ValueError('duplicate race row')
        seen.add(k)
        t=TARGETS.get(tuple(r[c] for c in ('競馬場','距離','芝ダート区分','回り')))
        if not t:continue
        course,baba=t;d=datetime.strptime(r['競走年月日'],'%Y%m%d').date()
        if not date.fromisoformat(COURSE_START[course])<=d<as_of:
            audit['outside_period']+=1;continue
        audit['target']+=1
        if not wins[k]:
            # No winner could be canceled, unrun or missing results. Do not presume.
            issues.append((k,'no official winner')); continue
        try:
            if r['馬場'] not in ('良','稍重','重','不良'):raise ValueError('unrecognized going')
            times={time_ticks(s) for s in wins[k]}
            if len(times)!=1:raise ValueError('tied winners differ')
            wt=times.pop()
            zt=decimal_ticks(r['上がり3F'])
            dist=int(r['距離'])
            if not dist/25*10<=wt<=dist/8*10 or not 250<=zt<=650:
                raise ValueError('implausible clock')
            vals=[r[c] for c in LAPS]
            nonempty=sum(bool(x) for x in vals)
            if nonempty:
                if nonempty!=dist//200 or not all(vals[:nonempty]):
                    raise ValueError('partial/gapped lap sequence')
                laps=[decimal_ticks(x) for x in vals[:nonempty]]
                if sum(laps)!=wt or sum(laps[-3:])!=zt:
                    raise ValueError('clock/lap mismatch')
                audit['lap_verified']+=1
            else:
                # NAR may omit laps for particular venues; official 3F still exists.
                audit['laps_unavailable']+=1
            age,cls,sex,weight=age_class(r)
            if '確認要' in cls:audit['class_unresolved']+=1
            u='https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceMarkTable?'+urlencode({'k_babaCode':baba,'k_raceDate':d.strftime('%Y/%m/%d'),'k_raceNo':k[2]})
            rn=int(k[2])
            if not 1<=rn<=15:raise ValueError('race number invalid')
            out.append(dict(date=d.isoformat(),course=course,race_no=rn,age_group=age,race_class=cls,
                 going=r['馬場'],conditions=r['条件'],sex=sex,weight=weight,rail='不明',
                 winning_ticks=wt,last3f_ticks=zt,source_url=u,raw_title=r['レース名'],
                 raw_type=r['競走種類名称'],lap_verified=bool(nonempty)))
            audit['accepted']+=1
        except (ValueError,InvalidOperation) as e:
            issues.append((k,str(e)))
    return out,dict(audit),issues

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path)
    p.add_argument('--as-of',required=True);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();asof=date.fromisoformat(a.as_of)
    months=[f'{y}{m:02}' for y in range(2024,asof.year+1) for m in range(1,13) if date(y,m,1)<asof]
    rows=[];audits=[];missing=[]
    for m in months:
        path=a.folder/(m+'.zip')
        if not path.exists():missing.append(m);continue
        try:
            rr,summary,issues=parse_month(path,asof)
            rows.extend(rr);audits.append(dict(month=m,counts=summary,issues=issues))
        except Exception as e:audits.append(dict(month=m,failed=str(e)))
    ids=[(r['date'],r['course'],r['race_no']) for r in rows]
    if len(ids)!=len(set(ids)):raise ValueError('duplicate race across month')
    counts={c:dict(Counter(r['going'] for r in rows if r['course']==c)) for c,_ in TARGETS.values()}
    report=dict(research_only=True,expected_months=len(months),missing=missing,audits=audits,
        n=len(rows),counts=counts,comparisons=[compare(rows),compare(rows,matching_restrictions=True)])
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if rows:
        with (a.output/'local_rows.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print(dict(expected=len(months),missing=len(missing),n=len(rows),counts=counts,issue_months=sum(bool(x.get('issues') or x.get('failed')) for x in audits)))
if __name__=='__main__':main()
