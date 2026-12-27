#!/usr/bin/env python3
"""Convert locally saved, verified JRA snapshots to a private review candidate.

No network requests, scheduling or publication. Keep actual source files and
the candidate outside the website checkout. A feed is NOT a live JRA API.
"""
import argparse
import json
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from jra_baba_snapshot import JST, day_verified, measure, live_condition

VENUES = {'nakayama':'中山','hanshin':'阪神','kyoto':'京都','tokyo':'東京','chukyo':'中京'}
PAGE = re.compile(r'https://www\.jra\.go\.jp/keiba/baba/(?:index[1-3]?\.html)?$')

def stamp(s):
    t = datetime.fromisoformat(s)
    if t.tzinfo is None:
        raise ValueError('Zoned capture time required')
    return t.astimezone(JST)

def load_file(base, name, encoding='cp932'):
    # Inputs are offline downloads. A missing optional file means no observation.
    return (base / name).read_text(encoding=encoding) if name else None

def candidate(entries, base, now):
    if now.tzinfo is None:
        raise ValueError('Zoned current time required')
    meetings, seen, stamps = [], set(), []
    for e in entries:
        v = e['venue']
        venue = VENUES[v]
        day = date.fromisoformat(e['date'])
        captured = stamp(e['captured_at'])
        source = e['source_url']
        if not PAGE.fullmatch(source) or captured > now:
            raise ValueError('Invalid official source or capture time')
        html = load_file(base, e['page'])
        if not day_verified(html, venue, day):
            raise ValueError('Meeting date/venue not verified by source page')
        if (v, day) in seen:
            raise ValueError('Duplicate meeting')
        seen.add((v, day))
        stamps.append(captured)
        surfaces = {'turf':{}, 'dirt':{}}
        cushion = load_file(base, e.get('cushion'))
        moist = load_file(base, e.get('moist'))
        for previous in (False, True):
            target = day - timedelta(days=int(previous))
            if target > captured.date():
                continue
            cutoff = min(captured, datetime.combine(target, time.max, JST))
            cu = measure(cushion, 'cushion', venue, cutoff)
            mo = measure(moist, 'moist', venue, cutoff)
            def put(sf, key, observed, values):
                row = {'date':target.isoformat(), 'as_of':observed['measured_at'],
                       'source_url':source, **values}
                dest = surfaces[sf].setdefault('prior_measurements', {}) if previous else surfaces[sf]
                dest[key] = row
            if cu:
                put('turf', 'cushion', cu, {'value':cu['value']})
            if mo:
                for sf in surfaces:
                    if sf in mo:
                        put(sf, 'moisture', mo, {'goal':mo[sf]['goal'], 'corner':mo[sf]['corner4']})
        # Live official status needs its own same-day response timestamp. Static
        # page going and going_at_measurement must never be copied as live.
        if day <= captured.date() and e.get('condition') and e.get('condition_received_at'):
            try:
                raw = load_file(base, e['condition'], 'utf-8-sig')
            except UnicodeDecodeError:
                raw = load_file(base, e['condition'], 'cp932')
            payload = json.loads(raw)
            received = stamp(e['condition_received_at'])
            cutoff = min(captured, datetime.combine(day, time.max, JST))
            live = live_condition(payload, venue=venue, at=cutoff, received_at=received)
            if live:
                for sf in surfaces:
                    if sf in live:
                        surfaces[sf]['going'] = {'date':day.isoformat(), 'as_of':live['retrieved_at'],
                                                  'source_url':source, 'value':live[sf]}
        meetings.append({'venue':v, 'date':day.isoformat(), 'schedule_source':source, 'surfaces':surfaces})
    if not stamps:
        raise ValueError('No verified meetings')
    return {'schema':1, 'status':'ready', 'updated_at':max(stamps).isoformat(), 'meetings':meetings}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    out=a.output.resolve()
    if not out.name.endswith('.candidate.json') or root in out.parents:
        p.error('Output must be a .candidate.json file outside the website checkout')
    entries=json.loads(a.manifest.read_text(encoding='utf-8'))
    result=candidate(entries,a.manifest.resolve().parent,datetime.now(JST))
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    main()
