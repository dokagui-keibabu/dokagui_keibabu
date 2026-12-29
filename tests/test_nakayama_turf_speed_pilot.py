import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from nakayama_turf_speed_pilot import TARGETS, STARTS, COURSES
from jra_clock_pilot import identify, HEADER_ALL, TARGETS as ORIGINAL_TARGETS
from clock_adoption import normalized
from clock_speed_study import collect

class NakayamaTurfTests(unittest.TestCase):
    def test_distinct_surface(self):
        self.assertEqual(len(TARGETS),6)
        self.assertIn(('nakayama',1600,'芝・右・外'),TARGETS)
        self.assertNotIn(('nakayama',1600,'芝・右'),TARGETS)
        self.assertNotIn(('nakayama',1200,'ダート・右'),TARGETS)
        self.assertEqual(ORIGINAL_TARGETS[('nakayama',1200,'ダート・右')],'nakayama1200')
    def test_explicit_reference_scope(self):
        row=dict(course='nakayama_turf_1600',date='2026-01-01',race_no=5,age_group='3歳',race_class='未勝利',going='良',winning_ticks=960,last3f_ticks=360,source_url='https://www.jra.go.jp/datafile/seiseki/report/2026/2026-1nakayama1.pdf')
        rows,audit=normalized([row],course_starts=STARTS)
        self.assertEqual(audit['included'],1)
        self.assertEqual(collect(rows,courses=COURSES)[0]['distance'],1600)
        with self.assertRaises(ValueError):normalized([row])
if __name__=='__main__':unittest.main()
