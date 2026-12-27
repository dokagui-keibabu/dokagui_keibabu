#!/usr/bin/env python3
"""One bounded refresh of the private JRA/NAR reference feed, with no publishing.

Official source discovery only; do not invent database codes or scrape news.
The scheduler may call this command after the operator confirms source terms.
"""
import argparse
import copy
import json
import os
import re
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from lxml import html
import jra_result_reference as jra
import jra_track_reference as baba
import nar_result_reference as nar

JST=jra.JST
JRA_HOME='https://www.jra.go.jp/keiba/'
JRA_BABA='https://www.jra.go.jp/keiba/baba/'
JRA_DB=jra.BASE
NAR_CAL='https://www.keiba.go.jp/KeibaWeb/MonthlyConveneInfo/MonthlyConveneInfoTop'
BASE={'schema':1,'status':'unconfigured','updated_at':None,'meetings':[]}
VENUES=tuple(baba.VENUES)+tuple(nar.VENUES)
MAX_BYTES=8_000_000
ACTION=re.compile(r"doAction\('/JRADB/accessS\.html',\s*'((?:pw01sli|pw01srl|pw01ses)\d+/[A-Fa-f0-9]{2})'\)")

class FetchError(Exception):pass

def valid_request(url,fields=None):
    p=urlsplit(url)
    if p.scheme!='https' or p.fragment or p.username or p.password or p.port is not None:return False
    q=parse_qs(p.query,keep_blank_values=True)
    if p.netloc=='www.jra.go.jp':
        if fields is not None:
            if q:return False
            if p.path=='/JRADB/accessS.html':
                return set(fields)=={'cname'} and bool(re.fullmatch(r'pw01s(?:li|rl|es)\d+/[A-Fa-f0-9]{2}',fields['cname']))
            return p.path=='/JRADB/accessJ.html' and fields=={'CNAME':'pw01iwtS3/CD'}
        return not q and (p.path=='/keiba/' or bool(re.fullmatch(r'/keiba/baba/(?:index[1-3]?\.html|_data_(?:cushion|moist)\.html)?',p.path)))
    if p.netloc!='www.keiba.go.jp' or fields is not None:return False
    if p.path==urlsplit(NAR_CAL).path:
        return set(q)=={'k_year','k_month'} and all(len(v)==1 for v in q.values()) and bool(re.fullmatch(r'20\d\d',q['k_year'][0])) and q['k_month'][0].isdigit() and 1<=int(q['k_month'][0])<=12
    if p.path not in (urlsplit(nar.BASE+'RaceList').path,urlsplit(nar.BASE+'RaceMarkTable').path):return False
    try:
        code=q['k_babaCode'][0];venue=next(k for k,v in nar.VENUES.items() if str(v[1])==code)
        day=datetime.strptime(q['k_raceDate'][0],'%Y/%m/%d').date()
        rn=int(q['k_raceNo'][0]) if p.path.endswith('RaceMarkTable') else None
        if rn is not None and rn not in range(1,nar.MAX_RACES+1):return False
        nar.check_url(url,day,venue,rn)
        return True
    except (KeyError,IndexError,StopIteration,ValueError):return False

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        # Never follow a redirection to an unreviewed route or replay POST data.
        raise FetchError('unexpected HTTP redirect')

class Transport:
    def __init__(self,limit=40,delay=1.5):
        if not 1<=limit<=60 or delay<1:raise ValueError('bounded request budget required')
        self.limit=limit;self.delay=delay;self.calls=0;self.last=0;self.blocked=set()
        self.opener=build_opener(NoRedirect())
    def get(self,url,fields=None):
        if not valid_request(url,fields):raise FetchError('unapproved source route')
        host=urlsplit(url).netloc
        if host in self.blocked:raise FetchError('source unavailable; stopped for this refresh')
        if self.calls>=self.limit:raise FetchError('request budget reached')
        time.sleep(max(0,self.delay-(time.monotonic()-self.last)))
        self.calls+=1;self.last=time.monotonic()
        payload=urlencode(fields).encode() if fields is not None else None
        req=Request(url,data=payload,headers={'User-Agent':'DokaguiKeibaClub reference updater (limited, non-public review)','Accept':'text/html,application/json'})
        try:
            with self.opener.open(req,timeout=20) as r:
                if r.status!=200 or r.url!=url:raise FetchError('unexpected response')
                raw=r.read(MAX_BYTES+1)
                if not raw or len(raw)>MAX_BYTES:raise FetchError('empty or over-size source')
                return raw
        except (HTTPError,URLError,OSError,FetchError) as e:
            # Stop a host for the run on access refusal or throttling; no evasion.
            if isinstance(e,HTTPError) and e.code in (401,403,429,503):self.blocked.add(host)
            raise FetchError('source response unavailable') from e

def action_links(raw,prefix):
    out=[]
    for a in html.fromstring(raw).xpath('//a[@onclick]'):
        m=ACTION.search(a.get('onclick',''))
        if m and m[1].startswith(prefix):out.append((jra.content(a),m[1]))
    return out

def unique_action(raw,prefix,label):
    actions={code for title,code in action_links(raw,prefix) if label in title}
    if len(actions)!=1:raise ValueError('official navigation unavailable')
    return actions.pop()

def central_calendar(raw):
    out={}
    for title,code in action_links(raw,'pw01srl'):
        m=re.fullmatch(r'\d+回(中山|阪神|京都|東京|中京)\d+日',title)
        d=re.search(r'(\d{8})/[A-Fa-f0-9]{2}$',code)
        if not m or not d:continue
        day=datetime.strptime(d[1],'%Y%m%d').date()
        key=(jra.VENUES[m[1]],day)
        if key in out and out[key]!=code:raise ValueError('ambiguous central schedule')
        out[key]=code
    return out

def local_calendar(raw,year,month):
    doc=html.fromstring(raw)
    tables=doc.xpath('//table[@class="schedule"]')
    if len(tables)!=1:raise ValueError('NAR calendar missing')
    result={}
    for tr in tables[0].xpath('.//tr'):
        cells=tr.xpath('./th|./td')
        if not cells:continue
        name=jra.content(cells[0]);v=next((k for k,x in nar.VENUES.items() if x[0]==name),None)
        if not v:continue
        for a in tr.xpath('.//a[contains(@href,"RaceList")]'):
            url=urljoin(nar.BASE,a.get('href'));q=parse_qs(urlsplit(url).query)
            day=datetime.strptime(q['k_raceDate'][0],'%Y/%m/%d').date()
            if (day.year,day.month)!=(year,month):raise ValueError('NAR calendar month mismatch')
            nar.check_url(url,day,v);result[v,day]=url
    return result

def targets(calendar,venue,today):
    """Target date, its reference date, and today when available. Never guess a meeting."""
    days=sorted(d for v,d in calendar if v==venue and today-timedelta(days=14)<=d<=today+timedelta(days=7))
    near=[d for d in days if d>=today-timedelta(days=7)]
    if not near:return []
    selected=today if today in near else next((d for d in near if d>today),near[-1])
    previous=jra.expected_previous(selected) if venue in baba.VENUES else None
    if previous is None:previous=max((d for d in days if selected-timedelta(days=7)<=d<selected),default=None)
    # A future date verified via the calendar remains a schedule, not a result.
    chosen=[selected]
    if previous in days and previous<=today:chosen.append(previous)
    return chosen

def valid_base(base,now):
    if base.get('schema')!=1 or base.get('status') not in ('ready','unconfigured') or not isinstance(base.get('meetings'),list) or len(base['meetings'])>200:
        raise ValueError('invalid private feed')
    if base['status']=='ready' and not base.get('updated_at'):raise ValueError('missing private feed timestamp')
    if base['status']=='unconfigured' and (base['meetings'] or base.get('updated_at')):raise ValueError('invalid empty feed')
    if base.get('updated_at') and jra.stamp(base['updated_at'])>now:raise ValueError('future private feed')
    seen=set()
    for m in base['meetings']:
        k=(m['venue'],date.fromisoformat(m['date']))
        if k in seen or k[0] not in VENUES or not jra.official_source(m['schedule_source']):raise ValueError('invalid meeting identity')
        seen.add(k)

def upsert_meeting(feed,v,day,url):
    found=next((m for m in feed['meetings'] if m['venue']==v and m['date']==day.isoformat()),None)
    if found is None:
        found={'venue':v,'date':day.isoformat(),'schedule_source':url,'surfaces':{}}
        feed['meetings'].append(found)
    found.setdefault('surfaces',{})
    return found

def update_stamp(feed,t):
    if feed.get('updated_at') is None or jra.stamp(feed['updated_at'])<t:feed['updated_at']=t.isoformat()
    feed['status']='ready'

def current_groups(m):
    return [s['current'] for s in m.get('surfaces',{}).values() if isinstance(s,dict) and 'current' in s]

def completed(m):
    groups=current_groups(m)
    return bool(groups) and all(g.get('coverage',{}).get('unknown')==0 for g in groups)

def keep_progress(old,new):
    """Never replace already confirmed values with a failed/partial capture."""
    if old is None:return new
    old_r={r['race_no'] for r in old.get('race_rows',[])}
    new_r={r['race_no'] for r in new.get('race_rows',[])}
    if not old_r<=new_r or jra.stamp(new['as_of'])<jra.stamp(old['as_of']):return old
    return new

def reusable_nar_rows(old,menu,day,venue,now):
    # Reuse only confirmed entries whose official identity and menu fields still agree.
    result={}
    if not old or old.get('date')!=day.isoformat():return result
    for row in old.get('race_rows',[]):
        r=menu.get(row.get('race_no'))
        if not r or not r['start'] or not r['url']:continue
        if (row.get('source_url'),row.get('distance'),row.get('track'),row.get('going'),row.get('start_at')) != (r['url'],r['distance'],'ダート・'+str(r['direction']),r['going'],r['start'].isoformat()):continue
        if r['start']>now:continue
        item=copy.deepcopy(row)
        item['confirmed_as_of']=row.get('confirmed_as_of',old['as_of'])
        if jra.stamp(item['confirmed_as_of'])>now:continue
        result[row['race_no']]=item
    return result

def combine_nar_group(new,cached):
    rows=dict(cached)
    for r in new['race_rows']:
        rows[r['race_no']]=dict(r,confirmed_as_of=new['as_of'])
    new=copy.deepcopy(new)
    new['race_rows']=[rows[n] for n in sorted(rows)]
    n=len(rows)
    axis={'total':n,'compared':0,'faster':0,'standard':0,'slower':0,'verdict':'判定保留'}
    new['time']=dict(axis,records=sum(r['record_status']=='record' for r in rows.values()),record_ties=sum(r['record_status']=='tie' for r in rows.values()))
    new['last3f']=dict(axis)
    new['coverage'].update(confirmed=n,unknown=new['coverage']['expected']-n)
    return new

def merge_snapshot(feed,parsed):
    for m in parsed['meetings']:
        dest=upsert_meeting(feed,m['venue'],date.fromisoformat(m['date']),m['schedule_source'])
        for sf,s in m.get('surfaces',{}).items():
            d=dest['surfaces'].setdefault(sf,{})
            for key,val in s.items():
                if key=='current':
                    d[key]=keep_progress(d.get(key),val)
                elif key=='prior_measurements':
                    for mk,obs in val.items():
                        cur=d.setdefault(key,{}).get(mk)
                        if cur is None or jra.stamp(obs['as_of'])>=jra.stamp(cur['as_of']):d[key][mk]=obs
                elif key in ('going','cushion','moisture'):
                    if key not in d or jra.stamp(val['as_of'])>=jra.stamp(d[key]['as_of']):d[key]=val
                elif key!='previous' and key not in d:d[key]=val
    if parsed.get('updated_at'):update_stamp(feed,jra.stamp(parsed['updated_at']))

def attach_previous(feed,today):
    index={(m['venue'],date.fromisoformat(m['date'])):m for m in feed['meetings']}
    for (v,d),m in index.items():
        expected=jra.expected_previous(d) if v in baba.VENUES else None
        prev=expected if expected is not None else max((p for w,p in index if w==v and d-timedelta(days=7)<=p<d),default=None)
        for sf,s in m.get('surfaces',{}).items():
            ref=index.get((v,prev),{}).get('surfaces',{}).get(sf,{}).get('current')
            if ref and prev<=today:s['previous']=copy.deepcopy(ref)
            elif 'previous' in s and s['previous']['date']!=(prev.isoformat() if prev else None):s.pop('previous')
    # Future schedule-only meetings still need the previous surface data.
    for (v,d),m in index.items():
        expected=jra.expected_previous(d) if v in baba.VENUES else None
        prev=expected if expected is not None else max((p for w,p in index if w==v and d-timedelta(days=7)<=p<d),default=None)
        if prev is None or prev>today:continue
        for sf,s in index.get((v,prev),{}).get('surfaces',{}).items():
            if s.get('current'):m.setdefault('surfaces',{}).setdefault(sf,{})['previous']=copy.deepcopy(s['current'])

def refresh(base,transport,folder,clock,venues=VENUES,refresh_complete=False):
    at=clock();today=at.astimezone(JST).date();valid_base(base,at)
    feed=copy.deepcopy(base);audit=[];folder=Path(folder)
    def get(url,fields=None):return transport.get(url,fields)
    def save(name,raw):
        p=folder/name;p.write_bytes(raw);return name
    def fail(stage,v=None,d=None):
        audit.append({'stage':stage,'venue':v,'date':d.isoformat() if d else None,'status':'unavailable'})
    def success(stage,v=None,d=None,count=None):
        audit.append({'stage':stage,'venue':v,'date':d.isoformat() if d else None,'status':'verified','count':count})
    central={};local={}
    if any(v in baba.VENUES for v in venues):
        try:
            home=get(JRA_HOME)
            code=unique_action(home,'pw01sli','レース結果')
            central=central_calendar(get(JRA_DB,{'cname':code}))
            success('JRA schedule',count=len(central))
        except (ValueError,FetchError,KeyError):fail('JRA schedule')
        # Measurement page contains the exact date (today or upcoming) and venue.
        # Shared fragments are fetched at most once per run, not per race.
        try:
            page=get(JRA_BABA)
            pages={JRA_BABA:page}
            for a in html.fromstring(page).xpath('//a[@href]'):
                h=a.get('href','');u=urljoin(JRA_BABA,h)
                if re.fullmatch(r'https://www\.jra\.go\.jp/keiba/baba/index[1-3]?\.html',u) and u not in pages:
                    if u.endswith('/index.html'):continue
                    try:pages[u]=get(u)
                    except FetchError:fail('JRA secondary measurement page')
            entries=[];seen=set()
            for u,raw in pages.items():
                s=raw.decode('cp932')
                for v in venues:
                    if v not in baba.VENUES:continue
                    for d in (today,today+timedelta(days=1)):
                        if (v,d) not in seen and baba.day_verified(s,baba.VENUES[v],d):
                            seen.add((v,d))
                            entries.append({'venue':v,'date':d.isoformat(),'page':save(f'baba-{v}-{d}.html',raw),'source_url':u})
                            central.setdefault((v,d),None)
            if entries:
                files={}
                for key,end in [('cushion','_data_cushion.html'),('moist','_data_moist.html')]:
                    try:files[key]=save(end,get(JRA_BABA+end))
                    except FetchError:fail('JRA '+key)
                # This is the same official request used by the public measurement page.
                if any(e['date']==today.isoformat() for e in entries):
                    try:
                        raw=get('https://www.jra.go.jp/JRADB/accessJ.html',{'CNAME':'pw01iwtS3/CD'})
                        files['condition']=save('condition.json',raw);files['condition_received_at']=clock().isoformat()
                    except FetchError:fail('JRA condition')
                cap=clock()
                for e in entries:e.update(files,captured_at=cap.isoformat())
                parsed=baba.candidate(entries,folder,cap);merge_snapshot(feed,parsed);success('JRA measurement',count=len(entries))
        except (ValueError,FetchError,KeyError,UnicodeError):fail('JRA measurement')
    if any(v in nar.VENUES for v in venues):
        months={(d.year,d.month) for d in (today-timedelta(days=14),today,today+timedelta(days=7))}
        for y,m in sorted(months):
            try:
                url=NAR_CAL+'?'+urlencode({'k_month':m,'k_year':y})
                data=local_calendar(get(url),y,m);local.update(data);success('NAR calendar',count=len(data))
            except (ValueError,FetchError,KeyError):fail('NAR calendar')
    # Actual parsed current/previous only; do not issue requests for nonexistent meetings.
    for v in venues:
        calendar=central if v in baba.VENUES else local
        for d in targets(calendar,v,today):
            ref=calendar[v,d]
            if v in nar.VENUES:
                dest=upsert_meeting(feed,v,d,ref);update_stamp(feed,clock())
            else:
                dest=next((m for m in feed['meetings'] if m['venue']==v and m['date']==d.isoformat()),None)
            if d>today:continue
            if dest and not refresh_complete and d<today and completed(dest):continue
            try:
                if v in baba.VENUES:
                    if ref is None:continue
                    raw=get(JRA_DB,{'cname':ref})
                    # The parser confirms menu identity; all-result navigation is discovered, not guessed.
                    title=jra.content(jra.one(html.fromstring(raw),'race_list_header'))
                    if not re.search(rf'{d.year}年{d.month}月{d.day}日\([^)]*\) \d+回{baba.VENUES[v]}\d+日',title):raise ValueError('menu mismatch')
                    upsert_meeting(feed,v,d,jra.RESULT_INDEX);update_stamp(feed,clock())
                    code=unique_action(raw,'pw01ses','全てのレースを表示')
                    all_raw=get(JRA_DB,{'cname':code})
                    cap=clock();e={'venue':v,'date':d.isoformat(),'menu':save(f'{v}-{d}-menu.html',raw),'html':save(f'{v}-{d}-all.html',all_raw),'captured_at':cap.isoformat()}
                    parsed=jra.add_results(BASE,[e],folder,cap)
                    merge_snapshot(feed,parsed)
                    new=parsed['meetings'][0];count=current_groups(new)[0]['coverage']['confirmed']
                else:
                    raw=get(ref);menu=nar.parse_menu(raw,d,v,ref)
                    old=dest.get('surfaces',{}).get('dirt',{}).get('current')
                    cached=reusable_nar_rows(old,menu,d,v,clock()) if not refresh_complete else {}
                    paths={}
                    # At most one request per race and only when the official menu links a result.
                    for n,r in sorted(menu.items()):
                        if n not in cached and r['url'] and r['start'] and r['start']<=clock():
                            try:paths[str(n)]=save(f'{v}-{d}-{n}.html',get(r['url']))
                            except FetchError:fail('NAR race result',v,d)
                    cap=clock();e={'venue':v,'date':d.isoformat(),'menu':save(f'{v}-{d}-menu.html',raw),'menu_url':ref,'races':paths,'captured_at':cap.isoformat()}
                    parsed,_=nar.add_results(BASE,[e],folder,cap)
                    current=parsed['meetings'][0]['surfaces']['dirt']['current']
                    count_new=len(current['race_rows'])
                    combined=combine_nar_group(current,cached)
                    if old and not count_new:combined=old
                    parsed['meetings'][0]['surfaces']['dirt']['current']=combined
                    merge_snapshot(feed,parsed)
                    count=dest.get('surfaces',{}).get('dirt',{}).get('current',{}).get('coverage',{}).get('confirmed',0)
                success('results',v,d,count)
            except (ValueError,FetchError,KeyError,IndexError,TypeError):fail('results',v,d)
    if not any(x['status']=='verified' for x in audit) and feed==base:return base,audit
    attach_previous(feed,today)
    # Retention is bounded to the dates useful to this tool; historical research is separate.
    feed['meetings']=[m for m in feed['meetings'] if today-timedelta(days=14)<=date.fromisoformat(m['date'])<=today+timedelta(days=7)]
    feed['meetings'].sort(key=lambda m:(m['venue'],m['date']))
    valid_base(feed,clock())
    return feed,audit

def atomic_json(path,data):
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,prefix='.track-',delete=False) as f:
        tmp=Path(f.name);json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--state-dir',type=Path,required=True)
    p.add_argument('--venues',nargs='+',choices=VENUES,default=list(VENUES))
    p.add_argument('--max-requests',type=int,default=40)
    p.add_argument('--refresh-complete',action='store_true')
    p.add_argument('--approved-live-fetch',action='store_true',help='operator confirms the permitted source access scope')
    a=p.parse_args()
    if not a.approved_live_fetch:p.error('source-access approval required (no requests sent)')
    state=a.state_dir.resolve();root=Path(__file__).resolve().parents[1]
    if state==root or root in state.parents or state in root.parents:p.error('private state directory outside website checkout required')
    state.mkdir(parents=True,exist_ok=True,mode=0o700)
    output=state/'current.candidate.json';log=state/'refresh-status.json'
    if output.is_symlink() or log.is_symlink():p.error('symlinks are not permitted')
    # Linux/macOS scheduler: concurrent invocations must not overlap.
    import fcntl
    with (state/'refresh.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:p.error('another refresh is running')
        base=json.loads(output.read_text()) if output.exists() else copy.deepcopy(BASE)
        transport=Transport(a.max_requests);clock=lambda:datetime.now(JST)
        with tempfile.TemporaryDirectory(dir=state) as tmp:
            feed,audit=refresh(base,transport,Path(tmp),clock,tuple(dict.fromkeys(a.venues)),a.refresh_complete)
        atomic_json(output,feed)
        atomic_json(log,{'attempted_at':clock().isoformat(),'requests':transport.calls,'blocked_hosts':sorted(transport.blocked),'checks':audit})
        print(json.dumps({'requests':transport.calls,'verified_checks':sum(x['status']=='verified' for x in audit),'unavailable_checks':sum(x['status']=='unavailable' for x in audit),'meetings':len(feed['meetings'])},ensure_ascii=False))
if __name__=='__main__':main()
