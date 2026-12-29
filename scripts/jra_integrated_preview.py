#!/usr/bin/env python3
"""Combine validated local research snapshots. No fetching or publication."""
import argparse
import json
from pathlib import Path
from datetime import date,datetime
from math import isfinite
from urllib.parse import urlsplit


def safe_url(value):
    u=urlsplit(value)
    return u.scheme=='https' and bool(u.hostname) and not u.username and not u.password


def combine(baba,clocks,tb,previous_clocks=None,evidence=None,forecasts=None):
    if baba.get('research_only') is not True or clocks.get('research_only') is not True or tb.get('research_only') is not True:
        raise ValueError('research snapshots required')
    if clocks.get('schema')!=1 or clocks.get('kind')!='official_local' or tb.get('schema')!='tb-observations-1' or tb.get('kind')!='official_local':
        raise ValueError('unexpected schema')
    day=date.fromisoformat(tb['date']);venue=tb['venue']
    for s in (baba,clocks):
        if (s['date'],s['venue'])!=(day.isoformat(),venue):raise ValueError('meeting mismatch')
    def indexed(s):
        out={}
        for r in s['races']:
            n=r['race_no']
            if type(n)!=int or n not in range(1,13) or n in out or (r['date'],r['venue'])!=(day.isoformat(),venue):raise ValueError('race mismatch')
            out[n]=r
        return out
    a,b=indexed(clocks),indexed(tb)
    # Do not silently combine different versions of the same race.
    for n in a.keys() & b.keys():
        for k in ('surface','distance','going','winning_ticks','last3f_ticks','source_url'):
            if a[n][k]!=b[n][k]:raise ValueError(f'{n}R clock/position mismatch: {k}')
    for k in ('cushion','moisture','live_going'):
        item=baba.get(k)
        if item:
            stamp=datetime.fromisoformat(item['retrieved_at' if k=='live_going' else 'measured_at'])
            if stamp.tzinfo is None or stamp.date()!=day:raise ValueError('observation date/time mismatch')
    prev=tb.get('previous_meeting') or {}
    if previous_clocks:
        if not prev.get('date') or (previous_clocks['date'],previous_clocks['venue'])!=(prev['date'],venue) or previous_clocks.get('research_only') is not True or previous_clocks.get('schema')!=1 or previous_clocks.get('kind')!='official_local' or date.fromisoformat(prev['date'])>=day:
            raise ValueError('previous clock meeting mismatch')
        seen=set();previous_positions={r['race_no']:r for r in prev.get('races',[])}
        for r in previous_clocks['races']:
            n=r['race_no']
            if type(n)!=int or n not in range(1,13) or n in seen or (r['date'],r['venue'])!=(prev['date'],venue):raise ValueError('previous race mismatch')
            seen.add(n)
            if n in previous_positions and any(r[k]!=previous_positions[n][k] for k in ('surface','distance','going','source_url')):raise ValueError('previous clock/position mismatch')
            for axis in ('time','last3f'):
                for base in ('good','same'):
                    latest=r.get('comparisons',{}).get(axis,{}).get(base,{}).get('last_date')
                    if latest and date.fromisoformat(latest)>=date.fromisoformat(prev['date']):raise ValueError('future reference clock')
    articles=[];seen=set()
    for row in evidence or []:
        stamp=datetime.fromisoformat(row['published_at']);observed=date.fromisoformat(row['observed_date'])
        if not stamp.tzinfo or row['venue']!=venue or observed.isoformat() not in (prev.get('date'),day.isoformat()) or observed>stamp.date() or stamp.date()>day or row['surface'] not in ('芝','ダート','両方','未特定') or row['kind'] not in ('騎手の見解','記者の見解') or row['topic'] not in ('時計','TB','馬場感触') or not safe_url(row['url']):raise ValueError('invalid reviewed article')
        if not all(isinstance(row[k],str) and 0<len(row[k])<=240 for k in ('summary','publisher','speaker')):raise ValueError('invalid article summary')
        key=(row['url'],row['speaker'],row['surface'],row['topic'],row['observed_date'])
        if key in seen:raise ValueError('duplicate reviewed article')
        seen.add(key);articles.append(row)
    delivered=[];seen=set()
    for f in forecasts or []:
        issued,start,end,through=[datetime.fromisoformat(f[k]) for k in ('issued_at','rain_start','rain_end','through')]
        if not all(x.tzinfo for x in (issued,start,end,through)) or f['venue']!=venue or f['date']!=day.isoformat() or issued.date()>day or through.date()!=day or not issued<=start<through<=end or not safe_url(f['source_url']) or urlsplit(f['source_url']).hostname not in ('www.data.jma.go.jp','data.jma.go.jp') or issued in seen:
            raise ValueError('invalid forecast period/source')
        if type(f['rain_mm']) not in (int,float) or not isfinite(f['rain_mm']) or f['rain_mm']<0:raise ValueError('invalid forecast rainfall')
        if not all(isinstance(f[k],str) and 0<len(f[k])<=160 for k in ('location','rain_area','weather')):raise ValueError('invalid forecast labels')
        seen.add(issued);delivered.append(f)
    return {'schema':'integrated-research-1','research_only':True,'date':day.isoformat(),'venue':venue,'baba':baba,'clocks':clocks,'tb':tb,'previous_clocks':previous_clocks,'evidence':sorted(articles,key=lambda a:a['published_at']),'forecasts':sorted(delivered,key=lambda f:f['issued_at'])}


def standalone(template,data):
    marker='<script type="application/json" id="embedded">null</script>'
    if template.count(marker)!=1:raise ValueError('missing embedded data marker')
    # Safe even if article text contains closing tags, with no executable data.
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return template.replace(marker,'<script type="application/json" id="embedded">'+raw+'</script>')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('baba','clocks','tb','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--template',type=Path)
    for k in ('previous-clocks','evidence','forecasts'):p.add_argument('--'+k,type=Path)
    a=p.parse_args();s=combine(*(json.loads(x.read_text()) for x in (a.baba,a.clocks,a.tb)),*(json.loads(x.read_text()) if x else None for x in (a.previous_clocks,a.evidence,a.forecasts)))
    a.output.write_text(standalone(a.template.read_text(),s) if a.template else json.dumps(s,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
