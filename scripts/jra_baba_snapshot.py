#!/usr/bin/env python3
"""Research-only parser of JRA's public measurement fragments, offline inputs.

Source page heading anchors venue and year. Do not infer live going from a
measurement. Missing/future/previous-day observations are not today's data.
"""
import argparse
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

JST=ZoneInfo('Asia/Tokyo')
COURSES={'中山','阪神','京都','東京','中京','札幌','函館','福島','新潟','小倉'}
SOURCE='https://www.jra.go.jp/keiba/baba/'
MEASUREMENT_SOURCES={'cushion':SOURCE+'_data_cushion.html','moist':SOURCE+'_data_moist.html'}
GOINGS={'良','稍重','重','不良'}
CONDITIONS={'hard':'良','wet':'稍重','soft':'重','heavy':'不良'}
VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}

@dataclass
class Node:
    tag: str
    attrs: dict=field(default_factory=dict)
    children: list=field(default_factory=list)
    parts: list=field(default_factory=list)
    def cls(self, value):
        return value in self.attrs.get('class','').split()
    def text(self):
        return ''.join(self.parts).strip()
    def descendants(self):
        for ch in self.children:
            yield ch
            yield from ch.descendants()

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root=Node('root')
        self.stack=[self.root]
    def handle_starttag(self,tag,attrs):
        n=Node(tag,dict(attrs));self.stack[-1].children.append(n)
        if tag not in VOID:self.stack.append(n)
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:
                del self.stack[i:];break
    def handle_data(self,data):
        for n in self.stack:n.parts.append(data)

def tree(s):
    p=Parser();p.feed(s);p.close();return p.root

def only(nodes):
    xs=list(nodes)
    return xs[0] if len(xs)==1 else None

def child(n,cls):
    return only(c for c in n.children if c.cls(cls)) if n else None

def parse_time(text, day):
    m=re.fullmatch(r'(\d{1,2})月(\d{1,2})日(?:[（(][^）)]*[）)])?\s*(\d{1,2})時(\d{1,2})分',text)
    if not m:return None
    mo,da,h,mi=map(int,m.groups())
    if (mo,da)!=(day.month,day.day):return None
    try:return datetime.combine(day,time(h,mi),JST)
    except ValueError:return None

def number(node,upper):
    if not node:return None
    raw=node.text()
    if not re.fullmatch(r'\d{1,3}(?:\.\d)?',raw):return None
    x=float(raw)
    return x if 0<=x<=upper else None

def day_verified(html,venue,day):
    match=rf'第\s*\d+\s*回\s*{re.escape(venue)}\s*競馬\s*第\s*\d+\s*日\s*[（(]\s*{day.year}年\s*{day.month}月\s*{day.day}日'
    return any(re.search(match,h.text()) for h in tree(html).descendants() if h.tag=='h2')

def measure(fragment,kind,venue,at):
    if not fragment:return None
    root=tree(fragment)
    listing=only(n for n in root.descendants() if n.attrs.get('id')==kind+'_data_list')
    venues=[n for n in listing.children if n.attrs.get('title')==venue] if listing else []
    v=only(venues)
    if not v:return None
    data={}
    for unit in v.children:
        if not unit.cls('unit'):continue
        stamp=child(unit,'time')
        t=parse_time(stamp.text(),at.date()) if stamp else None
        if not t or t>at:continue
        if kind=='cushion':
            val=number(child(unit,'cushion'),30)
            if val is None or val<=0:continue
            obs={'value':val}
        else:
            obs={}
            for sf in ('turf','dirt'):
                section=child(unit,sf);g=child(section,'mg');c=child(section,'m4c')
                goal,corner=number(g,100),number(c,100)
                if goal is None or corner is None:continue
                # Condition is only the official category AT THE MEASUREMENT.
                gg=CONDITIONS.get(g.attrs.get('data-condition'))
                cc=CONDITIONS.get(c.attrs.get('data-condition'))
                obs[sf]={'goal':goal,'corner4':corner,'going_at_measurement':gg if gg==cc else None}
            if not obs:continue
        if t in data and data[t]!=obs:raise ValueError('Conflicting observations at same venue/time')
        data[t]=obs
    if not data:return None
    t=max(data)
    return dict(measured_at=t.isoformat(),source_url=MEASUREMENT_SOURCES[kind],**data[t])

def live_condition(payload, *, venue, at, received_at):
    # Timestamp is the retrieval/response time, not an official observation time.
    if payload is None or received_at is None:return None
    if received_at.tzinfo is None:raise ValueError('Zoned retrieval time required')
    received=received_at.astimezone(JST)
    if received.date()!=at.date() or received>at:return None
    items=payload.get('kaisai_info') if isinstance(payload,dict) else None
    if not isinstance(items,list):return None
    r=only(x for x in items if isinstance(x,dict) and x.get('jyoname')==venue
           and x.get('kaisai_ymd')==at.strftime('%Y%m%d'))
    if not r:return None
    out={sf:r[k] for sf,k in [('turf','ba_s'),('dirt','ba_d')] if r.get(k) in GOINGS}
    if not out:return None
    return dict(**out, retrieved_at=received.isoformat(), source_url=SOURCE)

def parse(main, cushion, moist, *, venue, as_of, condition=None, condition_received_at=None):
    if venue not in COURSES or as_of.tzinfo is None:raise ValueError('Explicit venue and zoned as_of required')
    at=as_of.astimezone(JST);d=at.date()
    if not day_verified(main,venue,d):
        return dict(research_only=True,venue=venue,date=d.isoformat(),status='unverified_meeting',cushion=None,moisture=None,live_going=None)
    cu=measure(cushion,'cushion',venue,at)
    mo=measure(moist,'moist',venue,at)
    live=live_condition(condition,venue=venue,at=at,received_at=condition_received_at)
    return dict(research_only=True,venue=venue,date=d.isoformat(),status='observation_available' if live or cu or mo else 'no_today_measurements',
                checked_as_of=at.isoformat(),cushion=cu,moisture=mo,live_going=live)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--page',type=Path,required=True);p.add_argument('--cushion',type=Path);p.add_argument('--moist',type=Path)
    p.add_argument('--condition',type=Path);p.add_argument('--condition-received-at');p.add_argument('--venue',required=True);p.add_argument('--as-of',required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    read=lambda f:f.read_bytes().decode('cp932') if f else None
    result=parse(read(a.page),read(a.cushion),read(a.moist),venue=a.venue,as_of=datetime.fromisoformat(a.as_of),
        condition=json.loads(read(a.condition)) if a.condition else None,condition_received_at=datetime.fromisoformat(a.condition_received_at) if a.condition_received_at else None)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
