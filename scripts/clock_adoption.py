#!/usr/bin/env python3
"""Research-only rolling clock references. No publishing, network or TB scoring."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median, quantiles
from clock_reference import COURSE_START, GOINGS, LOCAL, source_ok

METRICS = ('winning_ticks', 'last3f_ticks')
WINDOWS = (365, 730)
STANDARD = (8, 4)  # provisional operational floor: races, distinct days
LIMITED = (5, 3)   # small sample shown only in secondary information


def group_key(r, strict=False):
    # Local ordinary/special/graded conditions are not interchangeable.
    key = (r['course'], r['age_group'], r['race_class'],
           r.get('raw_type') or ('不明' if r['course'] in LOCAL else '中央'))
    if strict:
        key += (r.get('sex') or '不明', r.get('weight') or '不明')
    return key


def normalized(rows, *, course_starts=COURSE_START):
    seen, result = set(), []
    audit = defaultdict(int)
    for raw in rows:
        r = dict(raw)
        c = r['course']
        if c not in course_starts:
            raise ValueError('Unrecognized course')
        d = date.fromisoformat(r['date'])
        if d < date.fromisoformat(course_starts[c]):
            audit['before_course_start'] += 1
            continue
        if not source_ok(c, r['source_url']):
            raise ValueError('Non-official source')
        rn = int(r['race_no'])
        if not 1 <= rn <= 12:
            raise ValueError('Invalid race number')
        rid = (c, d, rn)
        if rid in seen:
            raise ValueError('Duplicate race')
        seen.add(rid)
        if r['going'] not in GOINGS:
            raise ValueError('Unknown going')
        if any(not r.get(k) or '確認要' in r[k] or r[k]=='不明' for k in ('race_class','age_group')):
            audit['unresolved_group'] += 1
            continue
        if c in LOCAL and r.get('raw_type') not in ('普通','特別','準重賞','重賞'):
            audit['unresolved_type'] += 1
            continue
        for m in METRICS:
            value = int(r[m])
            if value <= 0:
                raise ValueError('Invalid time')
            r[m] = value
        if r['last3f_ticks'] >= r['winning_ticks']:
            raise ValueError('Invalid race closing time')
        r.update(day=d, race_no=rn)
        result.append(r)
        audit['included'] += 1
    return result, dict(audit)


def eligible(rows, day, going, window):
    lo=day-timedelta(days=window)
    return [r for r in rows if r['going']==going and lo<=r['day']<day]


def summarize(rows, metric, window, status):
    vals=[r[metric]/10 for r in rows]
    q1,_,q3=quantiles(vals,n=4,method='inclusive')
    dates=sorted({r['day'] for r in rows})
    return dict(status=status, window_days=window, n=len(vals), days=len(dates),
                first_date=dates[0].isoformat(), last_date=dates[-1].isoformat(),
                seconds=round(median(vals),2), q1=round(q1,2), q3=round(q3,2))


def reference(rows, day, going, metric, *, standard=STANDARD, limited=LIMITED, windows=WINDOWS):
    """Best supported recent window. Small samples never become standard."""
    if metric not in METRICS or going not in GOINGS:
        raise ValueError('Invalid metric or going')
    candidate = [(w, eligible(rows,day,going,w)) for w in windows]
    for status,floor in [('candidate',standard),('limited',limited)]:
        for w, rr in candidate:
            if len(rr)>=floor[0] and len({r['day'] for r in rr})>=floor[1]:
                return summarize(rr,metric,w,status)
    w, rr = candidate[-1]
    return dict(status='insufficient', window_days=w, n=len(rr),
                days=len({r['day'] for r in rr}),seconds=None,q1=None,q3=None,
                first_date=min((r['date'] for r in rr),default=None),
                last_date=max((r['date'] for r in rr),default=None))


def comparison(group,day,going,metric,observed=None):
    good=reference(group,day,'良',metric)
    same=good if going=='良' else reference(group,day,going,metric)
    delta=lambda a,b: round(a-b,2) if a is not None and b is not None else None
    # A same-going offset is descriptive, not a causal or general correction.
    # Different windows must not be silently combined into a single adjustment.
    offset=delta(same['seconds'],good['seconds']) if (same['status']=='candidate' and good['status']=='candidate'
               and same['window_days']==good['window_days']) else None
    return dict(good=good,same=same,offset_reference=offset,
                observed_seconds=observed,vs_good=delta(observed,good['seconds']),
                vs_same=delta(observed,same['seconds']))


def group_rows(rows, strict=False):
    groups=defaultdict(list)
    for r in rows:
        groups[group_key(r,strict)].append(r)
    return groups


def evaluate(rows, *, year=2026, strict=False):
    """Compare holdouts per policy; paired errors only on same test race."""
    policies=[(f'{n}/{days}',(n,days)) for n,days in [(5,3),(8,4),(10,5),(15,8)]]
    records=[]
    for key,rr in group_rows(rows,strict).items():
        for r in rr:
            if r['day'].year!=year:
                continue
            for metric in METRICS:
                result={}
                for label,floor in policies:
                    b=reference(rr,r['day'],r['going'],metric,standard=floor,limited=(999999,999999))
                    if b['status']=='candidate':
                        result[label]={'error':abs(r[metric]/10-b['seconds']),
                                       'window':b['window_days']}
                records.append(dict(course=key[0],going=r['going'],metric=metric,
                                    date=r['date'],race_no=r['race_no'],results=result))
    grouped=defaultdict(list)
    for r in records:
        for scope in (r['course'],'NAR' if r['course'] in LOCAL else 'JRA'):
            grouped[(scope, '良' if r['going']=='良' else '道悪',r['metric'])].append(r)
    report=[]
    for (scope,going,metric), rr in sorted(grouped.items()):
        stats={}
        for label,_ in policies:
            obs=[x['results'][label] for x in rr if label in x['results']]
            stats[label]=dict(n=len(obs),total=len(rr),mae=round(mean(x['error'] for x in obs),3) if obs else None,
                              recent=sum(x['window']==365 for x in obs))
        pairs={}
        for a,b in [('5/3','8/4'),('8/4','10/5'),('8/4','15/8')]:
            both=[x['results'] for x in rr if a in x['results'] and b in x['results']]
            pairs[f'{a}:{b}']=dict(n=len(both),mae_first=round(mean(x[a]['error'] for x in both),3) if both else None,
                                   mae_second=round(mean(x[b]['error'] for x in both),3) if both else None)
        report.append(dict(scope=scope,going=going,metric=metric,policies=stats,paired=pairs))
    return report


def snapshot(rows, as_of, strict=False):
    """Local reference dataset only. Public redistribution NOT authorized."""
    return dict(research_only=True, as_of=as_of.isoformat(), group_mode='strict' if strict else 'course_age_class_type',
      groups=[dict(key=key, going={g:{m:comparison(rr,as_of,g,m) for m in METRICS} for g in GOINGS})
              for key,rr in sorted(group_rows([r for r in rows if r['day']<as_of],strict).items())])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csvs',nargs='+',type=Path)
    p.add_argument('--as-of',required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    data=[]
    for f in args.csvs:
        with f.open(encoding='utf-8-sig',newline='') as inp:data.extend(csv.DictReader(inp))
    rows,audit=normalized(data)
    as_of=date.fromisoformat(args.as_of)
    rows=[r for r in rows if r['day']<as_of]
    args.output.write_text(json.dumps(dict(research_only=True,audit=audit,
      coarse=evaluate(rows), strict=evaluate(rows,strict=True),
      snapshot=snapshot(rows,as_of)),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
