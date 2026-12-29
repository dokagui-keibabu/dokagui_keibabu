#!/usr/bin/env python3
"""Offline expanded Nakayama turf pilot, separate from tool-supported courses.
All incomplete days omitted, including legacy PDFs needing full manual review.
No acquisition or republication of data.
"""
import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path
from collections import Counter
import fitz
from jra_clock_pilot import parse_text
from clock_adoption import normalized
from clock_speed_study import collect,evaluate

TARGETS = {('nakayama',d,s):f'nakayama_turf_{d}' for d,s in
 [(1200,'芝・右・外'),(1600,'芝・右・外'),(1800,'芝・右'),
  (2000,'芝・右'),(2200,'芝・右・外'),(2500,'芝・右')]}
STARTS={v:'2024-01-01' for v in TARGETS.values()}
COURSES={v:('中山','芝',d) for (_,d,_),v in TARGETS.items()}

def read_days(folder,manifest,as_of):
    rows=[];audits=[]
    for name,url in manifest.items():
        if not re.fullmatch(r'20\d{2}-\d+nakayama\d+\.pdf',name) or url!=f'https://www.jra.go.jp/datafile/seiseki/report/{name[:4]}/{name}':
            raise ValueError('Unexpected source in manifest')
        f=folder/name
        if not f.exists():
            audits.append(dict(source_url=url,issues=['missing PDF'],accepted=0));continue
        with fitz.open(f) as doc:text='\n'.join(page.get_text() for page in doc)
        rr,au=parse_text(text,name,url,as_of=as_of,selected=set(TARGETS.values()),targets=TARGETS,course_starts=STARTS)
        audits.append(au)
        if not au['issues']:rows.extend(rr)
    return rows,audits

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--as-of',required=True)
    a=p.parse_args()
    rows,audits=read_days(a.folder,json.loads(a.manifest.read_text()),date.fromisoformat(a.as_of))
    rr,audit=normalized(rows,course_starts=STARTS)
    data=collect(rr,courses=COURSES)
    a.output.write_text(json.dumps(dict(research_only=True,n_raw=len(rows),audit=audit,
               days_checked=len(audits),days_omitted=sum(bool(a['issues']) for a in audits),
               courses=dict(Counter(r['course'] for r in rows)),
               evaluation=evaluate(data),sensitivity_5_races_3_days=evaluate(collect(rr,courses=COURSES,standard=(5,3))),audits=audits),ensure_ascii=False,indent=2,default=str))
if __name__=='__main__':main()
