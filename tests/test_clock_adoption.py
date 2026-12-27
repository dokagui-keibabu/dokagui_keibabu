import sys
import unittest
from datetime import date,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from clock_adoption import normalized,group_key,group_rows,reference,comparison,evaluate,snapshot

DAY=date(2026,12,27)
def make(n,*,course='nakayama2000',going='良',days=range(1,20),age='3歳',cls='未勝利',ticks=1200,kind=None):
    dates=list(days); rows=[]
    for i in range(n):
        d=DAY-timedelta(days=dates[i%len(dates)])
        r=dict(date=d.isoformat(),course=course,race_no=str(i//len(dates)+1),age_group=age,race_class=cls,
               going=going,winning_ticks=str(ticks+i),last3f_ticks=str(350+i),
               source_url='https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceMarkTable' if course=='sonoda1400' else 'https://www.jra.go.jp/test.pdf')
        if kind:r['raw_type']=kind
        rows.append(r)
    return rows

class ClockAdoptionTests(unittest.TestCase):
    def norm(self,rows):return normalized(rows)[0]
    def ref(self,r,going='良'):return reference(self.norm(r),DAY,going,'winning_ticks')
    def test_recent_first(self):
        x=self.ref(make(8)+make(10,days=range(401,411)))
        self.assertEqual((x['status'],x['n'],x['window_days']),('candidate',8,365))
    def test_730_fallback(self):
        x=self.ref(make(5)+make(3,days=range(401,404)))
        self.assertEqual((x['status'],x['n'],x['window_days']),('candidate',8,730))
    def test_limited_and_insufficient(self):
        self.assertEqual(self.ref(make(5))['status'],'limited')
        x=self.ref(make(4));self.assertEqual(x['status'],'insufficient');self.assertIsNone(x['seconds'])
    def test_independent_days(self):
        self.assertEqual(self.ref(make(8,days=[1,2]))['status'],'insufficient')
    def test_no_same_day_or_future_leak(self):
        x=self.ref(make(8,days=[0,-1,1,2,3,4,5,6]))
        self.assertEqual((x['status'],x['n']),('limited',6))
    def test_course_start(self):
        r=make(1,course='hanshin1600',days=[700])
        self.assertEqual(normalized(r)[1]['before_course_start'],1)
    def test_group_separation(self):
        a=make(8);b=make(8,course='nakayama2500');c=make(8,cls='1勝クラス',days=range(20,29))
        self.assertEqual(len(group_rows(self.norm(a+b+c))),3)
    def test_nar_race_type_separate(self):
        a=make(8,course='sonoda1400',kind='普通');b=make(8,course='sonoda1400',kind='特別',days=range(20,29))
        self.assertEqual(len(group_rows(self.norm(a+b))),2)
    def test_unclear_class(self):
        self.assertEqual(normalized(make(1,cls='分類確認要'))[1]['unresolved_group'],1)
    def test_duplicate(self):
        a=make(1)
        with self.assertRaises(ValueError):self.norm(a+a)
    def test_signed_offsets(self):
        a=make(8);b=make(8,going='重',ticks=1180,days=range(21,30))
        r=comparison(self.norm(a+b),DAY,'重','winning_ticks',119.5)
        self.assertEqual(r['offset_reference'],-2.0);self.assertEqual(r['vs_good'],-0.85)
        self.assertEqual(r['vs_same'],1.15)
    def test_no_invented_wet_offset(self):
        a=make(8);b=make(3,going='重',days=range(21,30))
        r=comparison(self.norm(a+b),DAY,'重','winning_ticks',120.0)
        self.assertIsNone(r['offset_reference']);self.assertIsNone(r['vs_same'])
    def test_no_different_window_offset(self):
        a=make(8);b=make(8,going='重',days=range(401,410))
        self.assertIsNone(comparison(self.norm(a+b),DAY,'重','winning_ticks')['offset_reference'])
    def test_holdout_sample_order(self):
        r=make(12,days=range(1,13));out=evaluate(self.norm(r))
        k=next(x for x in out if x['scope']=='JRA' and x['metric']=='winning_ticks')
        self.assertEqual(k['policies']['8/4']['n'],4);self.assertEqual(k['paired']['8/4:10/5']['n'],2)
    def test_snapshot_no_future_group(self):
        r=make(8)+make(1,days=[-1],cls='新馬')
        self.assertEqual(len(snapshot(self.norm(r),DAY)['groups']),1)

if __name__=='__main__':unittest.main()
