#!/usr/bin/env python3
"""Research-only JRA PDF parser for selected courses and grouped clock comparisons.

No downloads. Never publish input PDFs, transcribed rows or derived values before
source-use review. Audit each race, preserve unknowns, exclude unreadable days.
"""
import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import median,mean
from urllib.parse import urlsplit

import fitz
from nakayama_pdf_pilot import HEADER, TIME, LAP, LAST3, AGE, CLASS, GRADE, time_tick, lap_ticks
from clock_reference import COURSE_START

HEADER_ALL = re.compile(HEADER.pattern.replace('中山', r'(?P<venue>中山|阪神|京都|東京|中京)'), re.M)
VENUE = {'中山':'nakayama','阪神':'hanshin','京都':'kyoto','東京':'tokyo','中京':'chukyo'}
# Explicit full surface and track match: never merge inner/outer or turf/dirt.
TARGETS = {
 ('hanshin',1600,'芝・右・外'):'hanshin1600',
 ('kyoto',1600,'芝・右・外'):'kyoto1600',
 ('kyoto',3200,'芝・右・外'):'kyoto3200',
 ('nakayama',2000,'芝・右'):'nakayama2000',
 ('nakayama',2500,'芝・右'):'nakayama2500',
 ('nakayama',1200,'ダート・右'):'nakayama1200',
 ('tokyo',2400,'芝・左'):'tokyo2400',
 ('chukyo',1800,'ダート・左'):'chukyo1800',
}
SURFACE = re.compile(r'\((芝・(?:右|左)(?:・外)?(?:・2周)?|ダート・(?:右|左)|芝・ダート|芝・外|障害[^)]*)\)')
RAIL = re.compile(r'馬場\s*\(\s*芝\s*([ABCD])\s*コース\s*\)')
DISTANCE = re.compile(r'(?<![\d,])([1-4],\s*\d{3})(?!\d)')

def restrictions(raw, title, cls):
    # The legacy PDFs can encode race-category icons as control characters.
    # Normalize only explicit sex/weight restrictions; mixed and designation
    # labels may be unreadable, so the result is exploratory, never "verified".
    parts = re.split(r'負担重量は[、,:：]?',raw,1)
    pre=parts[0] if len(parts)==2 else raw
    weight=parts[1] if len(parts)==2 else ''
    sex='牝馬限定' if re.search(r'(?:^|[、,;；])牝(?:馬)?(?:$|[、,;；])',pre) else (
        '牡牝限定' if re.search(r'牡[・･]牝',pre) else '性別制限記載なし')
    if 'ハンデ' in weight: weight_type='ハンデ'
    elif '馬齢' in weight: weight_type='馬齢'
    elif '別定' in weight: weight_type='別定'
    elif '定量' in weight: weight_type='定量'
    else: weight_type='数値規定・確認要' if re.search(r'\d{2}',weight) else '不明'
    return sex,weight_type

def identify(block,h,selected,*,targets=TARGETS):
    prefix=block[h.end()-h.start():]
    distance=DISTANCE.search(prefix[:100])
    # No 3200m/1600m length guessed from race name or grade.
    if not distance: return 'distance_unknown',None
    m=int(re.sub(r'[,\s]','',distance[1]))
    venue=VENUE[h['venue']]
    if not any(v==venue and d==m and c in selected for (v,d,s),c in targets.items()):
        return 'other',None
    sf=SURFACE.search(prefix[:500])
    if not sf: return 'surface_unknown',None
    surface=sf[1].removesuffix('・2周')
    course=targets.get((venue,m,surface))
    if course not in selected: return 'other',None
    title=prefix[:sf.start()]
    raw=re.split(r'本\s*賞|付加賞|賞\s*品',prefix[sf.end():],maxsplit=1)[0]
    raw=''.join(c for c in re.sub(r'\s+','',raw) if ord(c)>=32)
    age=AGE.search(title) or AGE.search(raw.split('負担重量',1)[0])
    grade=GRADE.search(title)
    cls=CLASS.search(title) or CLASS.search(raw.split('負担重量',1)[0])
    if not age: return 'age_unknown',None
    cls=grade[1] if grade else cls[1] if cls else 'OP等・確認要'
    sex,weight=restrictions(raw,title,cls)
    return 'target',(course,m,age[1],cls,raw,sex,weight)

def parse_text(text, filename, url, *, as_of, selected, targets=TARGETS, course_starts=COURSE_START):
    text=unicodedata.normalize('NFKC',text)
    hs=list(HEADER_ALL.finditer(text))
    audit=dict(source_url=url,recognized_headers=len(hs),race_numbers=[],target_count=0,accepted=0,issues=[],targets={})
    rail_values=set(RAIL.findall(text))
    rail=next(iter(rail_values)) if len(rail_values)==1 else '不明'
    rows=[]
    for i,h in enumerate(hs):
        rn=int(h['race_no']); audit['race_numbers'].append(rn)
        day=date(int(h['year']),int(h['month']),int(h['day']))
        venue=VENUE[h['venue']]
        if filename!=f"{h['year']}-{h['meeting']}{venue}{h['meetday']}.pdf":
            audit['issues'].append(f'{rn}: file/header mismatch');continue
        block=text[h.start():hs[i+1].start() if i+1<len(hs) else len(text)]
        state,info=identify(block,h,selected,targets=targets)
        if state=='other':continue
        if state!='target':
            audit['issues'].append(f'{rn}: {state}');continue
        course,m,age,cls,raw,sex,weight=info
        if not date.fromisoformat(course_starts[course])<=day<as_of:
            audit['issues'].append(f'{rn}: outside period');continue
        audit['target_count']+=1; audit['targets'][str(rn)]=course
        rec=block.split('中央レコード',1)
        split=block.split('ハロンタイム',1)
        if len(rec)!=2 or len(split)!=2 or '通過タイム' not in split[1]:
            audit['issues'].append(f'{rn}: timing fields missing');continue
        times=list(TIME.finditer(rec[1].split('ハロンタイム',1)[0]))
        record_labels=2+int('レースレコード' in rec[1][:100])
        if len(times)<=record_labels:
            audit['issues'].append(f'{rn}: winner time missing');continue
        win=time_tick(times[record_labels])
        laps=[lap_ticks(t) for t in LAP.finditer(split[1].split('通過タイム',1)[0])]
        close=LAST3.search(block)
        if len(laps)!=m//200+(m%200!=0) or not close:
            audit['issues'].append(f'{rn}: incomplete lap/3F ({len(laps)})');continue
        z=lap_ticks(close)
        if win!=sum(laps) or z!=sum(laps[-3:]):
            audit['issues'].append(f'{rn}: clock/lap mismatch {win},{sum(laps)},{z},{sum(laps[-3:])}');continue
        # Exclude impossible values; do not filter real slow races.
        if not m/25*10<=win<=m/8*10 or not 250<=z<=650:
            audit['issues'].append(f'{rn}: implausible clock');continue
        rows.append(dict(date=day.isoformat(),course=course,race_no=rn,age_group=age,race_class=cls,
             going=h['going'],conditions=raw,sex=sex,weight=weight,rail=rail,winning_ticks=win,last3f_ticks=z,source_url=url))
        audit['accepted']+=1
    canceled = [int(n) for n in re.findall(r'競走の中止\s*第\s*(\d{1,2})\s*競走',text)
                if int(n) not in audit['race_numbers'] and re.search(r'第\s*'+n+r'\s*競走を中止した',text)]
    # Official summaries may explicitly cancel an entire suffix of a day's races.
    # Require an unbroken set of completed headers before that suffix; a
    # missing header earlier in the day remains an audit issue.
    for first_text in re.findall(r'第\s*(\d{1,2})\s*競走以降の競走を中止した',text):
        first=int(first_text)
        if 1<=first<=12 and sorted(audit['race_numbers'])==list(range(1,first)):
            canceled.extend(range(first,13))
    audit['canceled_races']=sorted(set(canceled))
    if sorted(audit['race_numbers']+audit['canceled_races'])!=list(range(1,13)):
        audit['issues'].append('day coverage: '+str(audit['race_numbers']))
    return rows,audit

def reviewed_rows(review,audit,filename,url,*,as_of,selected):
    """Local fallback after visually inspecting every race header in a PDF."""
    if audit['recognized_headers'] or audit['accepted'] or not audit['issues']:
        raise ValueError('Manual fallback only allowed when no headers decoded')
    if review['checked_race_numbers']!=list(range(1,13)):
        raise ValueError('incomplete manual day')
    day=date.fromisoformat(review['date'])
    venue=re.search(r'(hanshin|kyoto|nakayama|tokyo|chukyo)',filename)[1]
    if str(day.year)!=filename[:4]:raise ValueError('manual year mismatch')
    out=[]
    for item in review['target_races']:
        rn=item['race_no'];course=item['course'];win=item['winning_ticks'];z=item['last3f_ticks'];laps=item['lap_ticks']
        target=[m for (v,m,s),c in TARGETS.items() if v==venue and c==course]
        if course not in selected or len(target)!=1 or type(rn) is not int or rn not in range(1,13):
            raise ValueError('invalid review race/course')
        if not date.fromisoformat(COURSE_START[course])<=day<as_of:
            raise ValueError('manual date outside study period')
        if any(type(v) is not int or v<=0 for v in [win,z,*laps]) or len(laps)!=target[0]//200+(target[0]%200!=0) or sum(laps)!=win or sum(laps[-3:])!=z:
            raise ValueError('manual clock/lap mismatch')
        if not AGE.fullmatch(item['age_group']) or not item['race_class'] or item['going'] not in ('良','稍重','重','不良'):
            raise ValueError('invalid review classification')
        sex,weight=restrictions(item['conditions'],'',item['race_class'])
        out.append(dict(date=day.isoformat(),course=course,race_no=rn,age_group=item['age_group'],
             race_class=item['race_class'],going=item['going'],conditions=item['conditions'],
             sex=sex,weight=weight,rail=review.get('rail','不明'),winning_ticks=win,last3f_ticks=z,source_url=url))
    if len({r['race_no'] for r in out})!=len(out):raise ValueError('duplicate review race')
    audit.update(manual_review=True,manual_race_numbers=list(range(1,13)),manual_accepted=len(out))
    return out


def compare(rows, train_min=5, matching_restrictions=False, matching_rail=False):
    """Year holdout; residuals to same course/class/age good-going baseline.
    Floors are research settings only. Never infer front/back or inside/outside TB."""
    groups=defaultdict(list)
    for r in rows:
        if '確認要' in r['race_class']:continue
        key=(r['course'],r['age_group'],r['race_class'])
        if matching_restrictions: key+=(r['sex'],r['weight'])
        if matching_rail:
            if r.get('rail','不明')=='不明':continue
            key+=(r['rail'],)
        groups[key].append(r)
    results={}
    baseline=[]
    residuals=[]
    for key,rs in groups.items():
        good=[r for r in rs if r['going']=='良']; train=[r for r in good if r['date'][:4]<'2026']
        test=[r for r in good if r['date'][:4]=='2026']
        for metric in ('winning_ticks','last3f_ticks'):
            vals=[r[metric]/10 for r in good]
            if len(good)>=train_min:
                baseline.append(dict(group=key,metric=metric,n=len(vals),median_sec=median(vals),mean_sec=mean(vals)))
            if len(train)<train_min:continue
            tr=[r[metric]/10 for r in train]
            for r in (x for x in rs if x['date'][:4]=='2026'):
                residuals.append(dict(course=key[0],group=key,metric=metric,going=r['going'],
                   residual=r[metric]/10-median(tr),mean_error=abs(r[metric]/10-mean(tr)),
                   median_error=abs(r[metric]/10-median(tr)),date=r['date']))
    for (c,met,g) in sorted({(x['course'],x['metric'],x['going']) for x in residuals}):
        rr=[x for x in residuals if (x['course'],x['metric'],x['going'])==(c,met,g)]
        vals=[x['residual'] for x in rr]
        results.setdefault(c,{}).setdefault(met,{})[g]=dict(n=len(vals),days=len({x['date'] for x in rr}),
                     groups=len({x['group'] for x in rr}),median_residual=round(median(vals),3),
                     min=round(min(vals),3),max=round(max(vals),3),
                     mean_mae=round(mean(x['mean_error'] for x in rr),3),
                     median_mae=round(mean(x['median_error'] for x in rr),3))
    return dict(research_train_min=train_min,matching_restrictions=matching_restrictions,matching_rail=matching_rail,good_baselines=baseline,holdout=results)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--as-of',required=True);p.add_argument('--manual-review',type=Path);p.add_argument('--courses',nargs='+',required=True,choices=list(TARGETS.values()))
    a=p.parse_args(); selected=set(a.courses)
    urls=json.loads(a.manifest.read_text());rows=[];audits=[];missing=[]
    manual=json.loads(a.manual_review.read_text()) if a.manual_review else {}
    if not set(manual).issubset(urls):raise ValueError('Unknown manual-review file')
    for name,url in urls.items():
        u=urlsplit(url)
        if not re.fullmatch(r'20\d{2}-\d+(?:hanshin|kyoto|nakayama|tokyo|chukyo)\d+\.pdf',name) or u.scheme!='https' or u.netloc!='www.jra.go.jp' or u.path!=f'/datafile/seiseki/report/{name[:4]}/{name}' or u.query or u.fragment:
            raise ValueError(f'Non-official or mismatched manifest: {name}')
        f=a.folder/name
        if not f.exists():missing.append(name);continue
        try:
            with fitz.open(f) as doc: text='\n'.join(page.get_text() for page in doc)
            rr,au=parse_text(text,name,url,as_of=date.fromisoformat(a.as_of),selected=selected)
            if name in manual:rr=reviewed_rows(manual[name],au,name,url,as_of=date.fromisoformat(a.as_of),selected=selected)
            rows.extend(rr);audits.append(au)
        except Exception as e: audits.append(dict(source_url=url,recognized_headers=0,accepted=0,issues=[str(e)]))
    ids=[(r['date'],r['course'],r['race_no']) for r in rows]
    if len(ids)!=len(set(ids)):raise ValueError('duplicate race')
    counts={c:dict(Counter(r['going'] for r in rows if r['course']==c)) for c in sorted(selected)}
    report=dict(research_only=True,as_of_exclusive=a.as_of,expected_days=len(urls),missing=missing,
         audits=audits,counts=counts,n=len(rows),comparisons=[compare(rows),compare(rows,matching_restrictions=True),compare(rows,matching_restrictions=True,matching_rail=True)])
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if rows:
        with (a.output/'local_rows.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print(dict(expected=len(urls),missing=len(missing),accepted=len(rows),counts=counts,problem_days=sum(bool(x['issues']) and not x.get('manual_review') for x in audits),manual_days=sum(bool(x.get('manual_review')) for x in audits)))
if __name__=='__main__':main()
