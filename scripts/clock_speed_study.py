#!/usr/bin/env python3
"""Research-only numeric clock difference and same-meeting consistency study.

Labels describe observed differences, not causal track speed / TB. No site integration.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import median, quantiles
from clock_adoption import group_rows, normalized, reference, STANDARD, LIMITED

COURSES = {
    'nakayama2000': ('中山','芝',2000), 'nakayama2500': ('中山','芝',2500),
    'nakayama1200': ('中山','ダート',1200), 'hanshin1600': ('阪神','芝',1600),
    'kyoto1600': ('京都','芝',1600), 'kyoto3200': ('京都','芝',3200),
    'tokyo2400': ('東京','芝',2400), 'chukyo1800': ('中京','ダート',1800),
    'urawa2000': ('浦和','ダート',2000), 'nagoya2000': ('名古屋','ダート',2000),
    'sonoda1400': ('園田','ダート',1400),
}
JRA = {'中山','阪神','京都','東京','中京'}
AXES = {'winning_ticks':'time', 'last3f_ticks':'last3f'}
# Candidate display bands, not calibrated track-state boundaries.
BANDS = {'time':Decimal('0.5'), 'last3f':Decimal('0.7')}
GRID = [Decimal(x) for x in ('0.3','0.4','0.5','0.6','0.7','0.8','1.0')]
D = lambda value: Decimal(str(value))


def signed_difference(observed, benchmark, axis, distance):
    delta = D(observed) - D(benchmark)
    if axis == 'time':
        return delta * 1000 / distance
    if axis == 'last3f':
        return delta
    raise ValueError('Unknown axis')


def label(delta, threshold):
    if delta is None:
        return '保留'
    if threshold <= 0:
        raise ValueError('Threshold must be positive')
    if delta <= -threshold:
        return '速い'
    if delta >= threshold:
        return 'かかる'
    return '標準域'


def collect(rows, years=(2025,2026), *, courses=COURSES, standard=STANDARD):
    records=[]
    for key, rr in group_rows(rows).items():
        course=key[0]
        venue,surface,distance=courses[course]
        for r in rr:
            if r['day'].year not in years: continue
            result={}
            for metric,axis in AXES.items():
                obs=D(r[metric])/10
                by={}
                for baseline,g in [('good','良'),('same',r['going'])]:
                    ref=reference(rr,r['day'],g,metric,standard=standard,limited=LIMITED)
                    raw=obs-D(ref['seconds']) if ref['seconds'] is not None else None
                    delta=signed_difference(obs,ref['seconds'],axis,distance) if ref['status']=='candidate' else None
                    by[baseline]=dict(status=ref['status'],ref_n=ref['n'],ref_days=ref['days'],
                        benchmark=ref['seconds'],raw_delta=raw,delta=delta)
                result[axis]=by
            records.append(dict(course=course,venue=venue,surface=surface,distance=distance,
                day=r['date'],year=r['day'].year,going=r['going'],race_no=r['race_no'],
                scope='地方ダ' if venue not in JRA else '中央芝' if surface=='芝' else '中央ダ',
                metrics=result))
    return records


def summarize(values, threshold, min_races=3):
    """Consensus, not a majority-forced track label. Opposite extremes are mixed."""
    eligible=[v for v in values if v is not None]
    counts=Counter(label(v,threshold) for v in eligible)
    n=len(eligible)
    result=dict(n=n,total=len(values),counts=dict(counts),
                median=median(eligible) if eligible else None, label='保留')
    if n<min_races:return result
    if counts['速い'] and counts['かかる']:
        result['label']='混在';return result
    for name in ('速い','かかる','標準域'):
        if 3*counts[name]>=2*n and label(result['median'],threshold)==name:
            result['label']=name;return result
    result['label']='混在'
    return result


def day_groups(records):
    # Different venue, surface, date, or going NEVER mixed.
    out=defaultdict(list)
    for r in records:out[(r['day'],r['venue'],r['surface'],r['going'])].append(r)
    return out


def evaluate(records):
    report=[]
    for year in sorted({r['year'] for r in records}):
        for scope in ('中央芝','中央ダ','地方ダ'):
            rr=[r for r in records if r['year']==year and r['scope']==scope]
            for axis in BANDS:
                def value(r):return r['metrics'][axis]['good']['delta']
                good=[value(r) for r in rr if r['going']=='良' and value(r) is not None]
                abs_q=quantiles([abs(v) for v in good],n=4,method='inclusive') if len(good)>1 else []
                groups=day_groups(rr)
                row=dict(year=year,scope=scope,axis=axis,total=len(rr),good_eligible=len(good),
                     abs_q=abs_q,day_groups=len(groups),grid=[])
                for th in GRID:
                    day_stats=Counter()
                    peer=Counter()
                    single=Counter(label(value(r),th) for r in rr if r['going']=='良')
                    for gs in groups.values():
                        values=[value(r) for r in gs]
                        result=summarize(values,th)
                        day_stats[result['label']]+=1
                        eligible=[v for v in values if v is not None]
                        if len(eligible)<3:continue
                        for i,v in enumerate(eligible):
                            a,b=label(v,th),label(median(eligible[:i]+eligible[i+1:]),th)
                            peer['n']+=1
                            peer['same']+=a==b
                            peer['opposite']+=set((a,b))=={'速い','かかる'}
                    row['grid'].append(dict(threshold=th,good_race_labels=dict(single),
                        day_labels=dict(day_stats),peer_comparison=dict(peer)))
                report.append(row)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csvs',nargs='+',type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    rows,audit=normalized([r for f in a.csvs for r in csv.DictReader(f.open(encoding='utf-8-sig'))])
    result=collect(rows)
    a.output.write_text(json.dumps(dict(research_only=True,audit=audit,evaluation=evaluate(result)),
        ensure_ascii=False,indent=2,default=str))
if __name__=='__main__':main()
