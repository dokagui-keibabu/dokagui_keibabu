#!/usr/bin/env python3
"""Compare research clock windows using only data prior to each evaluation day.

Training and test share course, age and class. The 2026 evaluation compares
each pair of windows on the same eligible good-going races, not separate
samples. Wet residuals are descriptive, not a fixed causal correction.
"""
import argparse
import csv
import json
from collections import Counter,defaultdict
from datetime import date,timedelta
from pathlib import Path
from statistics import mean,median

METRICS=('winning_ticks','last3f_ticks')

def group(r, strict=False):
    k=(r['course'],r['age_group'],r['race_class'])
    if strict:
        # Missing metadata remains explicit, never silently equated with known.
        k+=(r.get('sex','不明'),r.get('weight','不明'),r.get('raw_type','不明'))
    return k

def analyze(rows, *, start='2026-01-01', min_good=5, strict=False):
    if min_good<1:raise ValueError('min_good must be positive')
    begin=date.fromisoformat(start)
    good=defaultdict(list); evals=[]
    seen=set()
    for r in rows:
        d=date.fromisoformat(r['date']);k=group(r,strict)
        uid=(k[0],d,int(r['race_no']))
        if uid in seen:raise ValueError('duplicate race in merged input')
        seen.add(uid)
        if '確認要' in r['race_class'] or '確認要' in r['age_group']:continue
        if r['going']=='良':good[k].append((d,r))
        if d>=begin:evals.append((d,k,r))
    residual=[]
    for d,k,r in evals:
        past=[(dd,rr) for dd,rr in good[k] if dd<d]
        windows={'fixed':[(dd,rr) for dd,rr in past if dd<begin],
                 '365d':[(dd,rr) for dd,rr in past if dd>=d-timedelta(days=365)],
                 '730d':[(dd,rr) for dd,rr in past if dd>=d-timedelta(days=730)]}
        for window,rr in windows.items():
            if len(rr)<min_good:continue
            for metric in METRICS:
                vals=[int(x[metric])/10 for _,x in rr]
                actual=int(r[metric])/10
                residual.append(dict(course=k[0],date=d.isoformat(),race_no=int(r['race_no']),
                     group=k,going=r['going'],metric=metric,window=window,n=len(rr),
                     residual=actual-median(vals),mean_error=abs(actual-mean(vals))))
    def summary(rr):
        z=[x['residual'] for x in rr]
        return dict(n=len(z),days=len({x['date'] for x in rr}),groups=len({x['group'] for x in rr}),
                     median_residual=round(median(z),3),median_mae=round(mean(map(abs,z)),3),
                     mean_mae=round(mean(x['mean_error'] for x in rr),3),
                     min=round(min(z),3),max=round(max(z),3))
    by=defaultdict(list); paired=defaultdict(dict)
    for x in residual:
        by[(x['course'],x['metric'],x['window'],x['going'])].append(x)
        if x['going']=='良':
            paired[(x['course'],x['metric'],x['date'],x['race_no'])][x['window']]=x
    comp=defaultdict(list)
    for (course,metric,_,_),w in paired.items():
        for a,b in [('fixed','365d'),('fixed','730d'),('365d','730d')]:
            if a in w and b in w:
                comp[(course,metric,a,b)].append((w[a],w[b]))
    pairs=[]
    for (c,m,a,b),rr in sorted(comp.items()):
        pairs.append(dict(course=c,metric=m,windows=[a,b],n=len(rr),
                          first=summary([x[0] for x in rr]),second=summary([x[1] for x in rr])))
    return dict(min_good=min_good,strict=strict,comparisons=pairs,descriptive=[
        dict(course=c,metric=m,window=w,going=g,**summary(rr))
        for (c,m,w,g),rr in sorted(by.items())])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csvs',nargs='+',type=Path);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();rows=[]
    for path in a.csvs:
        with path.open() as f:rows.extend(csv.DictReader(f))
    result=dict(research_only=True,coarse=analyze(rows),strict=analyze(rows,strict=True))
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
