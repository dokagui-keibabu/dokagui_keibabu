"""Fabricated text to test parser control flow; no race records embedded."""
import sys,unittest
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from nakayama_pdf_pilot import parse_text,stats,reviewed_rows,holdout

BASE=Path('2025-1nakayama1.pdf')
URL='https://www.jra.go.jp/datafile/seiseki/report/2025/2025-1nakayama1.pdf'

def sample(no=1,going='良',record=False,space=' ',win='2:00.0',last='36.0',laps=None,age='3歳',klass='未勝利',distance='2,000',surface='芝・右',obstacle=False):
    marks='(\n芝\n)良\n(ダート)良' if obstacle else going
    header=f'{no:05d}{space}1月5日晴\n{marks}\n(2025年1中山)第1日\n第{no}競走\n'
    title=f'{distance}\x02\n{age}{klass}\n発走10時00分\n({surface})\n負担重量は,馬齢重量\n本\n賞\n'
    clocks='コースレコード\n中央レコード\n'+('レースレコード\n' if record else '')+'1:57.0\n1:55.0\n'+('1:58.0\n' if record else '')
    return header+title+clocks+f'架空馬\n480+0{win}\nハロンタイム\n'+('―'.join(laps or ['12.0']*10))+f'\n通過タイム\n上り4F 48.0―3F {last}\n'

def parse(t): return parse_text(t,BASE,URL,as_of=date(2026,12,27))

class PilotParser(unittest.TestCase):
    def test_plain(self):
        rows,audit=parse(sample()); self.assertEqual(rows[0]['winning_ticks'],1200); self.assertEqual(rows[0]['last3f_ticks'],360);self.assertEqual(audit['accepted'],1)
    def test_no_space_and_race_record(self):
        rows,_=parse(sample(space='',record=True));self.assertEqual(rows[0]['winning_ticks'],1200)
    def test_outside_course_and_obstacle(self):
        rows,audit=parse(sample(1,distance='2,880',surface='芝・ダート',obstacle=True)+sample(2));self.assertEqual(audit['race_numbers'],[1,2]);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['race_no'],2)
    def test_clock_mismatch(self):
        rows,audit=parse(sample(win='2:00.1'));self.assertEqual(rows,[]);self.assertTrue(any('mismatch' in s for s in audit['issues']))
    def test_finish_mismatch(self):
        rows,audit=parse(sample(last='36.1'));self.assertEqual(rows,[]);self.assertTrue(any('mismatch' in s for s in audit['issues']))
    def test_incomplete_laps(self):
        rows,audit=parse(sample(laps=['12.0']*9));self.assertEqual(rows,[]);self.assertTrue(any('incomplete' in s for s in audit['issues']))
    def test_coverage(self):
        rows,audit=parse(''.join(sample(i) for i in range(1,13)));self.assertEqual(len(rows),12);self.assertEqual(audit['issues'],[])
    def test_group_stats(self):
        rows,_=parse(sample(1)+sample(2,going='稍重'));g=stats(rows);self.assertEqual(len(g),2);self.assertTrue(all(x['n']==1 for x in g));self.assertTrue(all(x['winning_ticks']['median_sec']==120 for x in g))

    def test_manual_review(self):
        audit={'recognized_headers':0,'accepted':0,'issues':['day coverage']}
        review={'date':'2025-01-05','checked_race_numbers':list(range(1,13)),'target_races':[
            {'race_no':5,'winning_ticks':1200,'last3f_ticks':360,'lap_ticks':[120]*10,
             'going':'良','age_group':'3歳','race_class':'未勝利','conditions':'馬齢'}]}
        rows=reviewed_rows(review,audit,URL,as_of=date(2026,12,27))
        self.assertEqual(len(rows),1);self.assertTrue(audit['manual_review'])
        review['target_races'][0]['winning_ticks']=1201
        with self.assertRaises(ValueError): reviewed_rows(review,audit,URL,as_of=date(2026,12,27))
    def test_manual_incomplete(self):
        with self.assertRaises(ValueError):
            reviewed_rows({'checked_race_numbers':[1,2]}, {'recognized_headers':0,'accepted':0,'issues':['day coverage']},URL,as_of=date(2026,12,27))
    def test_holdout(self):
        rows=[dict(date='2024-01-01',age_group='3歳',race_class='未勝利',going='良',winning_ticks=t,last3f_ticks=360) for t in [1200,1200,1200,1200,1250]]
        rows.append(dict(rows[0],date='2026-01-01'))
        self.assertEqual(holdout(rows)['metrics']['winning_ticks'],{'groups':1,'test_n':1,'mean_mae_sec':1.0,'median_mae_sec':0.0})

if __name__=='__main__': unittest.main()
