import csv
import io
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from nar_clock_pilot import time_ticks, decimal_ticks, age_class, parse_month, RACE_COLS, HORSE_COLS, LAPS

class TestNARClock(unittest.TestCase):
    def test_compact_time(self):
        self.assertEqual(time_ticks('2043'),1243)
        self.assertEqual(time_ticks('477'),477)
        self.assertEqual(time_ticks('1318'),918)
        with self.assertRaises(ValueError):time_ticks('1600')
        with self.assertRaises(ValueError):time_ticks('1:31.8')

    def test_precision(self):
        self.assertEqual(decimal_ticks('38.8'),388)
        for val in ('NaN','38.23','0',''):
            with self.assertRaises(ValueError):decimal_ticks(val)

    def test_mixed_class(self):
        r={'条件':'サラブレッド系　一般 別定','レース名':'特選Ｃ２ウＣ３ア選抜馬','競走種類名称':'普通'}
        self.assertEqual(age_class(r)[:2],('一般','C2+C3'))
        self.assertEqual(age_class(r)[3],'別定')

    def test_grade_unknown(self):
        r={'条件':'サラブレッド系　３歳以上 別定','レース名':'地区重賞オープン','競走種類名称':'重賞'}
        self.assertIn('確認要',age_class(r)[1])
        r['レース名']='指定交流JpnII３上オープン'
        self.assertEqual(age_class(r)[1],'JpnII')

    def test_age_and_sex(self):
        r={'条件':'サラブレッド系　４歳以上 定量','レース名':'Ｃ２一４歳以上牝馬限定','競走種類名称':'普通'}
        self.assertEqual(age_class(r),('4歳以上','C2','牝馬限定','定量'))

    def race(self):
        r={k:'' for k in RACE_COLS};r.update({'競馬場':'園田','競走年月日':'20260501','レース番号':'1',
             '競走種類名称':'普通','レース名':'Ｃ２一４歳以上','芝ダート区分':'ダート','回り':'右',
             '距離':'1400','馬場':'重','条件':'サラブレッド系　４歳以上 定量','上がり3F':'39.0'})
        return r
    def horse(self,**changes):
        h={k:'' for k in HORSE_COLS};h.update({'競馬場':'園田','競走年月日':'20260501','レース番号':'1',
             '着順':'1','タイム':'1310','馬番':'1'});h.update(changes);return h

    def run_month(self,races,horses,asof=date(2026,5,2)):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'202605.zip'
            with zipfile.ZipFile(p,'w') as z:
                for name,cols,rows in [('racelist',RACE_COLS,races),('horselist',HORSE_COLS,horses)]:
                    f=io.StringIO();w=csv.DictWriter(f,fieldnames=sorted(cols));w.writeheader();w.writerows(rows)
                    z.writestr('202605_'+name+'.csv',f.getvalue().encode('utf-8-sig'))
            return parse_month(p,asof)

    def test_join_and_no_laps(self):
        out,aud,issues=self.run_month([self.race()],[self.horse(),self.horse(馬番='2',着順='2',タイム='1320')])
        self.assertEqual(len(out),1);self.assertEqual(out[0]['winning_ticks'],910)
        self.assertEqual(out[0]['last3f_ticks'],390);self.assertEqual(aud['laps_unavailable'],1)
        self.assertFalse(issues)
    def test_tied_winner(self):
        out,aud,issues=self.run_month([self.race()],[self.horse(),self.horse(馬番='2')])
        self.assertEqual(len(out),1)
        out,aud,issues=self.run_month([self.race()],[self.horse(),self.horse(馬番='2',タイム='1311')])
        self.assertFalse(out);self.assertEqual(issues[0][1],'tied winners differ')
    def test_missing_winner_and_future(self):
        out,aud,issues=self.run_month([self.race()],[])
        self.assertFalse(out);self.assertEqual(issues[0][1],'no official winner')
        out,aud,issues=self.run_month([self.race()],[self.horse()],date(2026,5,1))
        self.assertFalse(out);self.assertEqual(aud['outside_period'],1)
    def test_lap_check(self):
        r=self.race()
        r.update(dict(zip(LAPS,['13.0']*7)))
        out,aud,issues=self.run_month([r],[self.horse()])
        self.assertEqual(aud['lap_verified'],1)
        r['上がり3F']='39.1'
        out,aud,issues=self.run_month([r],[self.horse()])
        self.assertEqual(issues[0][1],'clock/lap mismatch')
    def test_wrong_course(self):
        r=self.race();r['回り']='左'
        out,aud,issues=self.run_month([r],[self.horse()])
        self.assertFalse(out);self.assertFalse(issues)
    def test_duplicate(self):
        with self.assertRaises(ValueError):self.run_month([self.race(),self.race()],[self.horse()])
        with self.assertRaises(ValueError):self.run_month([self.race()],[self.horse(),self.horse()])

if __name__=='__main__':unittest.main()
