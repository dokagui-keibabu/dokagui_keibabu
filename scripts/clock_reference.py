#!/usr/bin/env python3
"""Research-only clock reference builder. No downloads or automatic TB changes."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit

COURSE_START = {
    'hanshin1600': '2025-03-01',
    'kyoto1600': '2024-01-01', 'kyoto3200': '2024-01-01',
    'nakayama2000': '2024-01-01', 'nakayama2500': '2024-01-01',
    'nakayama1200': '2024-01-01', 'tokyo2400': '2024-01-01',
    'chukyo1800': '2024-01-01', 'urawa2000': '2024-01-01',
    'nagoya2000': '2024-01-01', 'sonoda1400': '2024-01-01',
}
LOCAL = {'urawa2000', 'nagoya2000', 'sonoda1400'}
GOINGS = ('良', '稍重', '重', '不良')
METRICS = ('winning_seconds', 'race_last3f_seconds')
FIELDS = ('date', 'course', 'race_no', 'age_group', 'race_class', 'restriction',
          'going', *METRICS, 'source_url', 'verified')


def source_ok(course, url):
    parsed = urlsplit(url)
    allowed = {'www.keiba.go.jp', 'keiba.go.jp'} if course in LOCAL else {'www.jra.go.jp', 'jra.go.jp', 'jra.jp', 'www.jra.jp', 'app.jra.jp'}
    return parsed.scheme == 'https' and parsed.hostname in allowed and not parsed.username and not parsed.password and parsed.path not in ('', '/')


def parse_seconds(value):
    if value in ('', None):
        return None
    try:
        x = Decimal(str(value))
    except InvalidOperation as e:
        raise ValueError(f'Invalid seconds: {value}') from e
    if not x.is_finite() or x <= 0 or x * 10 != (x * 10).to_integral_value():
        raise ValueError(f'Expected positive seconds in tenths: {value}')
    return x


def minimum_dates(include_kyoto_2023=False):
    out = dict(COURSE_START)
    if include_kyoto_2023:
        for c in ('kyoto1600', 'kyoto3200'):
            out[c] = '2023-04-22'
    return out


def build(rows, *, as_of, min_races, include_kyoto_2023=False):
    """One result per race, same course/age/class/restriction; strictly before target day."""
    if type(min_races) is not int or min_races < 1:
        raise ValueError('Research sample floor must be a positive integer')
    target = date.fromisoformat(as_of)
    starts = minimum_dates(include_kyoto_2023)
    groups = defaultdict(lambda: defaultdict(list))
    seen = set()
    audit = defaultdict(int)
    for r in rows:
        if not all(k in r for k in FIELDS):
            raise ValueError('Missing normalized input fields')
        c = r['course']
        if c not in starts:
            raise ValueError(f'Unknown course: {c}')
        day = date.fromisoformat(r['date'])
        if day < date.fromisoformat(starts[c]) or day >= target:
            audit['outside_period'] += 1
            continue
        if r['verified'] != 'yes' or not source_ok(c, r['source_url']):
            audit['unverified_or_source'] += 1
            continue
        if r['going'] not in GOINGS:
            raise ValueError(f'Unknown going: {r["going"]}')
        if not all(r[k] and r[k].strip() == r[k] for k in ('age_group','race_class','restriction')):
            raise ValueError('Explicit normalized age/class/restriction required')
        num = int(r['race_no'])
        if not 1 <= num <= 12:
            raise ValueError('Invalid race number')
        rid = (day, c, num)
        if rid in seen:
            raise ValueError(f'Duplicate race: {rid}')
        seen.add(rid)
        times = {m: parse_seconds(r[m]) for m in METRICS}
        if all(times[m] is not None for m in METRICS) and times[METRICS[1]] >= times[METRICS[0]]:
            raise ValueError(f'Closing time exceeds total: {rid}')
        key = (c, r['age_group'], r['race_class'], r['restriction'])
        groups[key][r['going']].append((day.isoformat(), r['source_url'], times))
        audit['included'] += 1
    result = []
    for (c, age, cls, restriction), by_going in sorted(groups.items()):
        cells = {}
        for g in GOINGS:
            cells[g] = {}
            for m in METRICS:
                obs = [(d, u, t[m]) for d, u, t in by_going[g] if t[m] is not None]
                n = len(obs)
                value = median([x[2] for x in obs]) if n >= min_races else None
                cells[g][m] = {'n': n, 'seconds': value,
                               'status': 'available' if value is not None else 'insufficient',
                               'first_date': min((x[0] for x in obs), default=None),
                               'last_date': max((x[0] for x in obs), default=None),
                               'source_urls': sorted({x[1] for x in obs})}
        for g in GOINGS:
            for m in METRICS:
                base, current = cells['良'][m]['seconds'], cells[g][m]['seconds']
                cells[g][m]['delta_vs_good'] = current - base if base is not None and current is not None else None
        result.append({'course': c, 'age_group': age, 'race_class': cls,
                       'restriction': restriction, 'going': cells})
    return {'research_only': True, 'method': 'median_by_going', 'as_of_exclusive': as_of,
            'min_races_research_setting': min_races, 'course_start': starts,
            'audit': dict(audit), 'groups': result}


def compare(group, going, *, winning_seconds=None, race_last3f_seconds=None):
    """Return measured differences, never infer a bias or a fast/slow label."""
    if going not in GOINGS:
        raise ValueError('Unknown going')
    result = {}
    for m, raw in zip(METRICS, (winning_seconds, race_last3f_seconds)):
        obs = parse_seconds(raw)
        cell = group['going'][going][m]
        good = group['going']['良'][m]
        def delta(ref):
            return obs - Decimal(str(ref)) if obs is not None and ref is not None else None
        result[m] = {'observed_seconds': obs, 'vs_good': delta(good['seconds']),
                     'vs_same_going': delta(cell['seconds'])}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input_csv', type=Path)
    p.add_argument('--as-of', required=True, help='Target date, excluded from reference')
    p.add_argument('--min-races', required=True, type=int, help='Explicit research setting, not a validated threshold')
    p.add_argument('--include-kyoto-2023', action='store_true')
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    with a.input_csv.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not set(FIELDS).issubset(reader.fieldnames):
            raise ValueError('Missing normalized CSV header')
        result = build(reader, as_of=a.as_of, min_races=a.min_races,
                       include_kyoto_2023=a.include_kyoto_2023)
    a.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
