#!/usr/bin/env python3
"""Combine validated local research snapshots. No fetching or publication."""
import argparse
import json
from pathlib import Path
from datetime import date,datetime


def combine(baba,clocks,tb):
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
    return {'schema':'integrated-research-1','research_only':True,'date':day.isoformat(),'venue':venue,'baba':baba,'clocks':clocks,'tb':tb}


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
    a=p.parse_args();s=combine(*(json.loads(x.read_text()) for x in (a.baba,a.clocks,a.tb)))
    a.output.write_text(standalone(a.template.read_text(),s) if a.template else json.dumps(s,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
