import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from clock_window_study import analyze

class TestClockWindow(unittest.TestCase):
    def row(self,day,going,clock,no=1,course='sonoda1400',cls='C2'):
        return dict(date=day,course=course,race_no=no,age_group='3歳以上',race_class=cls,
                    going=going,winning_ticks=clock,last3f_ticks=380)
    def test_prior_day_only(self):
        r=[self.row('2025-12-31','良',900),self.row('2026-01-01','良',1000),
           self.row('2026-01-01','重',910,no=2),self.row('2026-01-02','良',900)]
        a=analyze(r,min_good=1)
        heavy=next(x for x in a['descriptive'] if x['going']=='重' and x['window']=='365d' and x['metric']=='winning_ticks')
        self.assertEqual(heavy['median_residual'],1.0)
    def test_pair_common_sample(self):
        r=[self.row('2024-01-02','良',900),self.row('2026-01-01','良',910)]
        a=analyze(r,min_good=1)
        self.assertTrue(all(x['windows']==['fixed','730d'] for x in a['comparisons']))
        self.assertEqual({x['window'] for x in a['descriptive']},{'fixed','730d'})
    def test_class_scope(self):
        r=[self.row('2025-12-31','良',900),self.row('2026-01-01','良',910,cls='C3')]
        self.assertFalse(analyze(r,min_good=1)['descriptive'])
    def test_duplicate(self):
        r=self.row('2025-12-31','良',900)
        with self.assertRaises(ValueError):analyze([r,r],min_good=1)
if __name__=='__main__':unittest.main()
