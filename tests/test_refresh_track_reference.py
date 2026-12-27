import copy
import tempfile
import unittest
from datetime import date,datetime,timedelta
from pathlib import Path
from urllib.parse import urlencode
from test_nar_result_reference import menu,race,doc,official_url
import refresh_track_reference as r

DAY=date(2026,12,25)
NEXT=date(2026,12,29)
AT=datetime.fromisoformat('2026-12-28T12:00:00+09:00')

class Fake:
    def __init__(self, pages):
        self.pages=pages;self.calls=[]
    def get(self,url,fields=None):
        key=(url,tuple(sorted((fields or {}).items())))
        self.calls.append(key)
        if key not in self.pages:raise r.FetchError('fixture unavailable')
        return self.pages[key]

def calendar(*days):
    return doc('<table class="schedule"><tr><th>園田</th>'+''.join(f'<td><a href="{official_url(d,"sonoda")}">開催</a></td>' for d in days)+'</tr></table>')

def fake_nar(available):
    cal=r.NAR_CAL+'?'+urlencode({'k_month':12,'k_year':2026})
    p={(cal,()):calendar(DAY,NEXT),
       (official_url(DAY,'sonoda'),()):menu(DAY,n=2)}
    p.update({(official_url(DAY,'sonoda',n),()):race(DAY,rn=n) for n in available})
    return Fake(p)

class RefreshTests(unittest.TestCase):
    def test_allowlist(self):
        good=official_url(DAY,'sonoda',1)
        self.assertTrue(r.valid_request(good))
        self.assertFalse(r.valid_request(good+'&extra=x'))
        self.assertFalse(r.valid_request(good.replace('www.keiba.go.jp','external.example')))
        self.assertFalse(r.valid_request(good.replace('k_raceNo=1','k_raceNo=16')))
        self.assertTrue(r.valid_request(r.JRA_DB,{'cname':'pw01sli00/AF'}))
        self.assertFalse(r.valid_request(r.JRA_DB,{'CNAME':'pw01sli00/AF'}))
        self.assertFalse(r.valid_request(r.JRA_HOME,{'blank':'x'}))
    def test_dates(self):
        d=date(2026,12,26)
        c={('nakayama',d):'x',('nakayama',d-timedelta(days=6)):'y',('nakayama',d-timedelta(days=1)):'z'}
        self.assertEqual(r.targets(c,'nakayama',d),[d,d-timedelta(days=6)])
        c[('nakayama',d+timedelta(days=1))]='a'
        self.assertEqual(r.targets(c,'nakayama',d+timedelta(days=1)),[d+timedelta(days=1),d])
        del c[('nakayama',d)]
        self.assertEqual(r.targets(c,'nakayama',d+timedelta(days=1)),[d+timedelta(days=1)])
        with self.assertRaises(ValueError):r.local_calendar(calendar(DAY),2027,1)
    def test_central_navigation(self):
        raw=doc("""<a onclick="doAction('/JRADB/accessS.html', 'pw01srl10062026050820261227/AB')">5回中山8日</a>
        <a onclick="doAction('/JRADB/accessS.html', 'pw01srl10062026050720261226/AC')">5回中山7日</a>""")
        c=r.central_calendar(raw)
        self.assertEqual(r.targets(c,'nakayama',AT.date()),[date(2026,12,27),date(2026,12,26)])
        with self.assertRaises(ValueError):r.unique_action(raw,'pw01sli','レース結果')
    def test_partial_resume_and_no_future_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp);one=fake_nar([1])
            out,a=r.refresh(r.BASE,one,f,lambda:AT,('sonoda',))
            past,future=out['meetings']
            self.assertEqual(past['surfaces']['dirt']['current']['coverage']['confirmed'],1)
            self.assertEqual(future['surfaces']['dirt']['previous']['coverage']['unknown'],1)
            self.assertNotIn('current',future['surfaces']['dirt'])
            self.assertNotIn((official_url(NEXT,'sonoda'),()),one.calls)
            two=fake_nar([2])
            out2,a=r.refresh(out,two,f,lambda:AT+timedelta(minutes=30),('sonoda',))
            g=out2['meetings'][0]['surfaces']['dirt']['current']
            self.assertEqual(g['coverage'],dict(expected=2,confirmed=2,excluded=0,unknown=0))
            self.assertNotIn((official_url(DAY,'sonoda',1),()),two.calls)
            self.assertEqual(g['race_rows'][0]['confirmed_as_of'],AT.isoformat())
            self.assertEqual(g['race_rows'][1]['confirmed_as_of'],(AT+timedelta(minutes=30)).isoformat())
            self.assertEqual(g['time']['verdict'],'判定保留')
            self.assertEqual(out2['meetings'][1]['surfaces']['dirt']['previous'],g)
            bad=Fake({})
            out3,a=r.refresh(out2,bad,f,lambda:AT+timedelta(hours=1),('sonoda',))
            self.assertEqual(out3,out2)
            self.assertTrue(all(x['status']=='unavailable' for x in a))
    def test_existing_article_and_confirmed_rows_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp);out,_=r.refresh(r.BASE,fake_nar([1]),f,lambda:AT,('sonoda',))
            old=out['meetings'][0]['surfaces']['dirt'];old['articles']=[{'preserve':True}]
            saved=copy.deepcopy(old['current'])
            out2,_=r.refresh(out,fake_nar([]),f,lambda:AT+timedelta(minutes=30),('sonoda',))
            now=out2['meetings'][0]['surfaces']['dirt']
            self.assertEqual(now['current'],saved)
            self.assertEqual(now['articles'],old['articles'])
if __name__=='__main__':unittest.main()
