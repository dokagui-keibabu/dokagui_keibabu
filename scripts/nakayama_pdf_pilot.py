#!/usr/bin/env python3
"""Offline research parser for the official Nakayama daily result PDFs.

No networking; do not publish input PDFs or raw result records. All clocks must
agree with both official finish times and official lap sums. This is an
exploratory age/class grouping; exact entry-restriction normalization remains
required before publishing a baseline.
"""
from __future__ import annotations
import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean, median

import fitz

HEADER = re.compile(r'^\s*(?P<serial>\d{5})[ \t]*(?P<month>\d{1,2})月\s*(?P<day>\d{1,2})日[^\n]*\s+(?:\(\s*芝\s*\)\s*(?:稍重|不良|重|良)\s*\(\s*ダート\s*\)\s*)?(?P<going>稍重|不良|重|良)\s*\((?P<year>\d{4})年\s*(?P<meeting>\d+)中山\)\s*第\s*(?P<meetday>\d+)日\s*第\s*(?P<race_no>\d+)競走', re.M)
TARGET = re.compile(r'(?<![\d,])2,000(?!\d)')
TIME = re.compile(r'([1-3]):\s*([0-5]\d)\.\s*(\d)')
LAP = re.compile(r'(?<![\d.])(\d{1,2})\.\s*(\d)(?!\d)')
AGE = re.compile(r'(?<!\d)([234]歳(?:以上)?)')
CLASS = re.compile(r'([123]勝クラス|未勝利|新馬|オープン)')
GRADE = re.compile(r'\((GIII|GII|GI|L)\)')
LAST3 = re.compile(r'上り\s*4F\s*\d{2}\.\s*\d\s*[―−–-]\s*3F\s*(\d{2})\.\s*(\d)')


def time_tick(match):
    m, s, t = map(int, match.groups())
    return m * 600 + s * 10 + t


def lap_ticks(match):
    s, t = map(int, match.groups())
    return s * 10 + t


def parse_header(block, match):
    # Limit conditions to the part before prize information; footer, comments,
    # age of entrants and other races must not determine the class.
    prefix = block[match.end()-match.start():]
    distance = re.search(r'[1-9],\d{3}', prefix[:90])
    if distance and distance.group() != '2,000':
        return 'other_course', None
    surface = re.search(r'\(芝・右(?:・外)?\)|\(ダート・右\)|\(芝・ダート\)|\(芝・外\)|\(障害[^)]*\)', prefix[:400])
    if not surface:
        return 'surface_unknown', None
    if surface.group() != '(芝・右)' or not TARGET.search(prefix[:surface.start()]):
        return 'other_course', None
    title = prefix[:surface.start()]
    conditions = re.split(r'本\s*賞|付加賞|賞\s*品', prefix[surface.end():], maxsplit=1)[0]
    ages = AGE.findall(title)
    if not ages:
        # Only use the initial condition label, not ages found in weight rules.
        ages = AGE.findall(conditions.split('負担重量',1)[0])
    grade = GRADE.search(title)
    cls = CLASS.search(title) or re.search(r'([123]勝クラス|オープン)', conditions.split('負担重量',1)[0])
    if not ages:
        return 'age_unknown', None
    # Age range must be a single discernible label.
    age = ages[0]
    if grade:
        race_class = grade.group(1)
    elif cls:
        race_class = cls.group(1)
    else:
        # Do NOT guess an ordinary open class from absence of a class label.
        race_class = 'OP等・確認要'
    raw_conditions = re.sub(r'\s+','',conditions)
    raw_conditions = ''.join(c for c in raw_conditions if ord(c) >= 32)
    return 'target', (age, race_class, raw_conditions)


def parse_pdf(path, source_url, *, as_of):
    with fitz.open(path) as pdf:
        extracted = '\n'.join(p.get_text() for p in pdf)
    return parse_text(extracted, path, source_url, as_of=as_of)


def parse_text(extracted, path, source_url, *, as_of):
    text = unicodedata.normalize('NFKC', extracted)
    headers = list(HEADER.finditer(text))
    audit = {'source_url':source_url,'recognized_headers':len(headers),'race_numbers':[], 'target_count':0,'accepted':0, 'issues':[]}
    out=[]
    for i,h in enumerate(headers):
        rn=int(h['race_no']); audit['race_numbers'].append(rn)
        race_date=date(int(h['year']),int(h['month']),int(h['day']))
        if not date(2024,1,1) <= race_date < as_of:
            audit['issues'].append(f'{rn}: outside period {race_date}'); continue
        if f"{h['year']}-{h['meeting']}nakayama{h['meetday']}.pdf" != path.name:
            audit['issues'].append(f'{rn}: file/header mismatch');continue
        block=text[h.start():headers[i+1].start() if i+1<len(headers) else len(text)]
        state, metadata=parse_header(block,h)
        if state=='other_course': continue
        if state!='target': audit['issues'].append(f'{rn}: {state}'); continue
        audit['target_count']+=1
        age,cls,conditions=metadata
        # Source contains two course/central record clocks before the result table.
        # Require exactly identifiable record section and first result timestamp.
        rec=block.split('中央レコード',1)
        split=re.split(r'ハロンタイム',block,maxsplit=1)
        if len(rec)!=2 or len(split)!=2 or '通過タイム' not in split[1]:
            audit['issues'].append(f'{rn}: missing timing sections');continue
        times=list(TIME.finditer(rec[1].split('ハロンタイム',1)[0]))
        record_labels = 2 + int('レースレコード' in rec[1][:100])
        if len(times)<=record_labels:
            audit['issues'].append(f'{rn}: missing winner time');continue
        winner=time_tick(times[record_labels])
        lap_text=split[1].split('通過タイム',1)[0]
        laps=[lap_ticks(m) for m in LAP.finditer(lap_text)]
        last=LAST3.search(block)
        if len(laps)!=10 or not last:
            audit['issues'].append(f'{rn}: incomplete lap/3F ({len(laps)})');continue
        close=lap_ticks(last)
        if winner!=sum(laps) or close!=sum(laps[-3:]):
            audit['issues'].append(f'{rn}: clock/lap mismatch {winner},{sum(laps)},{close},{sum(laps[-3:])}');continue
        if not 1050<=winner<=1500 or not 280<=close<=500:
            audit['issues'].append(f'{rn}: implausible clock; manual review');continue
        out.append(dict(date=race_date.isoformat(),course='nakayama2000',race_no=rn,age_group=age,race_class=cls,going=h['going'],conditions=conditions,winning_ticks=winner,last3f_ticks=close,source_url=source_url))
        audit['accepted']+=1
    # A standard day has R1–R12, but missing or duplicate numbers need review,
    # not an assumption that skipped races were not 2000m.
    if sorted(audit['race_numbers'])!=list(range(1,13)):
        audit['issues'].append('day coverage: '+str(audit['race_numbers']))
    return out,audit


def stats(rows):
    def summarize(rs):
        result={'n':len(rs)}
        for key in ('winning_ticks','last3f_ticks'):
            vals=[r[key] for r in rs]
            result[key]={'mean_sec':round(mean(vals)/10,3),'median_sec':median(vals)/10,
                         'min_sec':min(vals)/10,'max_sec':max(vals)/10} if vals else None
        return result
    groups=defaultdict(list)
    for r in rows: groups[(r['age_group'],r['race_class'],r['going'])].append(r)
    output=[]
    for (age,cls,going), rs in sorted(groups.items()):
        v=summarize(rs);v.update(age_group=age,race_class=cls,going=going)
        v['years']={year:summarize([r for r in rs if r['date'].startswith(year)]) for year in ('2024','2025','2026')}
        base=groups.get((age,cls,'良'),[])
        if base:
            v['delta_median_vs_good']={k:(median([r[k] for r in rs])-median([r[k] for r in base]))/10 for k in ('winning_ticks','last3f_ticks')}
        else: v['delta_median_vs_good']=None
        output.append(v)
    return output



def reviewed_rows(review, audit, source_url, *, as_of):
    """Accept local manual readings only for a wholly unreadable PDF.

    The reviewer must inspect all 12 headers, identify the target races and
    transcribe both the printed time and laps. Do not publish this input.
    """
    if audit['recognized_headers'] or audit['accepted'] or not audit['issues']:
        raise ValueError('manual fallback only for unreadable PDFs')
    if review.get('checked_race_numbers') != list(range(1, 13)):
        raise ValueError('manual day coverage incomplete')
    day = date.fromisoformat(review['date'])
    if not date(2024, 1, 1) <= day < as_of:
        raise ValueError('manual date outside study period')
    if f'/{day.year}-' not in source_url:
        raise ValueError('manual date/source mismatch')
    out = []
    for r in review['target_races']:
        rn, w, z, laps = (r[k] for k in ('race_no','winning_ticks','last3f_ticks','lap_ticks'))
        if type(rn) is not int or rn not in range(1, 13):
            raise ValueError('invalid manual race number')
        if any(type(t) is not int or t <= 0 for t in [w,z,*laps]):
            raise ValueError('invalid manual clock')
        if len(laps)!=10 or sum(laps)!=w or sum(laps[-3:])!=z:
            raise ValueError('manual clock/lap mismatch')
        if not 1050<=w<=1500 or not 280<=z<=500:
            raise ValueError('manual clock outside review bounds')
        if r['going'] not in ('良','稍重','重','不良') or not AGE.fullmatch(r['age_group']):
            raise ValueError('invalid manual classification')
        if not r['race_class'] or not r['conditions']:
            raise ValueError('manual conditions missing')
        out.append(dict(date=day.isoformat(),course='nakayama2000',race_no=rn,
            age_group=r['age_group'],race_class=r['race_class'],going=r['going'],
            conditions=r['conditions'],winning_ticks=w,last3f_ticks=z,source_url=source_url))
    if len({r['race_no'] for r in out})!=len(out):
        raise ValueError('duplicate manual race')
    audit.update(manual_review=True,manual_race_numbers=list(range(1,13)),
                 manual_target_count=len(out),manual_accepted=len(out))
    return out


def holdout(rows, min_train=5):
    """Exploratory comparison, not a public threshold or predictor."""
    groups=defaultdict(list)
    for r in rows:
        if r['going']=='良':
            groups[(r['age_group'],r['race_class'])].append(r)
    out={}
    for key in ('winning_ticks','last3f_ticks'):
        errors=[];ng=0
        for rs in groups.values():
            train=[r[key]/10 for r in rs if r['date'][:4] in ('2024','2025')]
            test=[r[key]/10 for r in rs if r['date'][:4]=='2026']
            if len(train)>=min_train and test:
                ng+=1
                errors.extend((abs(t-mean(train)),abs(t-median(train))) for t in test)
        out[key]={'groups':ng,'test_n':len(errors),
                  'mean_mae_sec':round(mean(e[0] for e in errors),3) if errors else None,
                  'median_mae_sec':round(mean(e[1] for e in errors),3) if errors else None}
    return {'train_years':[2024,2025],'test_year':2026,'going':'良','research_min_train':min_train,'metrics':out}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--as-of',required=True);p.add_argument('--manual-review',type=Path);a=p.parse_args()
    urls=json.loads(a.manifest.read_text());all_rows=[];audits=[];missing=[]
    manual=json.loads(a.manual_review.read_text()) if a.manual_review else {}
    if not set(manual).issubset(urls): raise ValueError('unrecognized manual-review source')
    for basename,url in urls.items():
        f=a.folder/basename
        if not f.exists():missing.append(basename);continue
        try: rows,audit=parse_pdf(f,url,as_of=date.fromisoformat(a.as_of))
        except Exception as e:
            audits.append(dict(source_url=url,recognized_headers=0,race_numbers=[],target_count=0,accepted=0,issues=[str(e)]));continue
        if basename in manual:
            rows=reviewed_rows(manual[basename],audit,url,as_of=date.fromisoformat(a.as_of))
        all_rows.extend(rows);audits.append(audit)
    ids=[(r['date'],r['race_no']) for r in all_rows]
    if len(ids)!=len(set(ids)): raise ValueError('duplicate race across PDFs')
    a.output.mkdir(parents=True,exist_ok=True)
    report={'research_only':True,'as_of_exclusive':a.as_of,'expected_day_pdfs':len(urls),'missing':missing,'audits':audits,'valid_races':len(all_rows),'counts_by_year':dict(Counter(r['date'][:4] for r in all_rows)),'counts_by_going':dict(Counter(r['going'] for r in all_rows)),'groups':stats(all_rows),'holdout':holdout(all_rows)}
    (a.output/'audit_and_stats.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    with (a.output/'local_rows.csv').open('w',newline='',encoding='utf8') as f:
        if all_rows:
            w=csv.DictWriter(f,fieldnames=all_rows[0]);w.writeheader();w.writerows(all_rows)
    print({k:v for k,v in report.items() if k not in ('audits','groups','missing')},'missing',len(missing),'issues',sum(len(aud['issues']) for aud in audits))

if __name__=='__main__':main()
