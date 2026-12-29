import sys,unittest
from decimal import Decimal as D
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from clock_speed_study import signed_difference,label,summarize,day_groups,collect,BANDS

class ClockSpeedStudyTests(unittest.TestCase):
    def test_scaled_distance(self):
        self.assertEqual(signed_difference(121,120,'time',2000),D('.5'))
        self.assertEqual(signed_difference(96.8,96,'time',1600),D('.5'))
    def test_last3f_not_scaled(self):
        self.assertEqual(signed_difference(36.7,36,'last3f',2500),D('.7'))
    def test_exact_boundaries(self):
        self.assertEqual(label(D('.5'),BANDS['time']),'かかる')
        self.assertEqual(label(D('-.5'),BANDS['time']),'速い')
        self.assertEqual(label(D('.499'),BANDS['time']),'標準域')
    def test_none(self):
        self.assertEqual(label(None,D('.5')),'保留')
    def test_small_sample(self):
        self.assertEqual(summarize([D('1'),D('1'),None],D('.5'))['label'],'保留')
    def test_three_same(self):
        self.assertEqual(summarize([D('1'),D('.8'),D('.3')],D('.5'))['label'],'かかる')
    def test_conflict(self):
        self.assertEqual(summarize([D('1'),D('.8'),D('-.7')],D('.5'))['label'],'混在')
    def test_mixed_middle(self):
        self.assertEqual(summarize([D('.1'),D('.2'),D('-.6'),D('-.7')],D('.5'))['label'],'混在')
    def test_standard(self):
        self.assertEqual(summarize([D('.1'),D('.2'),D('.6')],D('.5'))['label'],'標準域')
    def test_group_separation(self):
        base=dict(day='2026-01-01',venue='中山',surface='芝',going='良')
        self.assertEqual(len(day_groups([base,dict(base,going='稍重'),dict(base,venue='京都'),dict(base,surface='ダート'),dict(base,day='2026-01-02')])),5)
    def test_no_unsupported_values(self):
        from datetime import date
        base=dict(course='nakayama2000',age_group='3歳',race_class='未勝利',going='良',
                  day=date(2026,1,1),date='2026-01-01',race_no=4,winning_ticks=1200,last3f_ticks=360)
        record=collect([base])[0]
        self.assertIsNone(record['metrics']['time']['good']['delta'])
        self.assertIsNone(record['metrics']['last3f']['same']['delta'])

if __name__=='__main__':unittest.main()
