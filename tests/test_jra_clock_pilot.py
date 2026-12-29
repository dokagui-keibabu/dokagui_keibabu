import sys
from datetime import date
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from jra_clock_pilot import parse_text,compare,restrictions,reviewed_rows

def example(venue='京都',year=2025,month=1,day=5,race=1,distance='1,600',surface='芝・右・外',laps=None,weight='馬齢重量',going='良',finish=None,last=None,title='3歳未勝利'):
    laps=laps or [120]*(int(distance.replace(',',''))//200)
    fmt=lambda t:f'{t//600}:{t//10%60:02d}.{t%10}'
    l='―'.join(f'{a/10:.1f}' for a in laps)
    return f'01001 {month}月{day}日晴\n{going}\n({year}年1{venue})第1日\n第{race}競走\n{distance}\n{title}\n発走10時00分\n({surface})\n負担重量は,{weight}\n本\n賞\nコースレコード\n中央レコード\n1:32.0\n1:31.0\n良\n良\n1 1\n架空馬 480+0{finish or fmt(sum(laps))}\nハロンタイム\n{l}\n通過タイム\n上り4F 48.0―3F {last or f"{sum(laps[-3:])/10:.1f}"}\n'

class GeneralParser(unittest.TestCase):
    def parse(self,t,filename='2025-1kyoto1.pdf'):
        return parse_text(t,filename,'https://www.jra.go.jp/example.pdf',as_of=date(2026,12,27),selected={'hanshin1600','kyoto1600','kyoto3200'})
    def test_kyoto_outer(self):
        rows,au=self.parse(example())
        self.assertEqual(rows[0]['course'],'kyoto1600'); self.assertEqual(rows[0]['winning_ticks'],960)
    def test_kyoto_inner_excluded(self):
        rows,au=self.parse(example(surface='芝・右'))
        self.assertFalse(rows);self.assertEqual(au['target_count'],0)
    def test_dirt_excluded(self):
        rows,au=self.parse(example(surface='ダート・右'));self.assertFalse(rows)
    def test_3200(self):
        rows,au=self.parse(example(distance='3,200'));self.assertEqual(rows[0]['winning_ticks'],1920)
    def test_hanshin_start(self):
        rows,au=self.parse(example(venue='阪神',month=2,day=28),'2025-1hanshin1.pdf');self.assertFalse(rows)
        rows,au=self.parse(example(venue='阪神',month=3,day=1),'2025-1hanshin1.pdf');self.assertEqual(rows[0]['course'],'hanshin1600')
    def test_canceled_race(self):
        text=''.join(example(race=i) for i in range(1,13) if i!=8)
        text+='競走の中止\n第8競走\n荒天のため、第8競走を中止した。'
        rows,au=self.parse(text); self.assertEqual(au['canceled_races'],[8]);self.assertFalse(au['issues'])
    def test_canceled_suffix(self):
        text=''.join(example(race=i) for i in range(1,8))
        rows,au=self.parse(text+'特記事項\n第8 競走以降の競走を中止した。')
        self.assertEqual(au['canceled_races'],list(range(8,13)));self.assertFalse(au['issues'])
        text=''.join(example(race=i) for i in range(1,8) if i!=3)
        rows,au=self.parse(text+'特記事項\n第8競走以降の競走を中止した。')
        self.assertTrue(au['issues']);self.assertFalse(au['canceled_races'])
    def test_rail(self):
        rows,au=self.parse(example()+'\n馬場(芝Bコース)\n')
        self.assertEqual(rows[0]['rail'],'B')
    def test_reviewed(self):
        au={'recognized_headers':0,'accepted':0,'issues':['unreadable']}
        rev={'date':'2025-03-01','checked_race_numbers':list(range(1,13)), 'target_races':[dict(race_no=5,course='hanshin1600',winning_ticks=960,last3f_ticks=360,lap_ticks=[120]*8,age_group='3歳',race_class='未勝利',going='良',conditions='負担重量は,馬齢重量')]}
        rows=reviewed_rows(rev,au,'2025-1hanshin1.pdf','https://www.jra.go.jp/example.pdf',as_of=date(2026,12,27),selected={'hanshin1600'})
        self.assertEqual(len(rows),1);self.assertTrue(au['manual_review'])
        rev['target_races'][0]['winning_ticks']=961
        with self.assertRaises(ValueError):reviewed_rows(rev,au,'2025-1hanshin1.pdf','https://www.jra.go.jp/example.pdf',as_of=date(2026,12,27),selected={'hanshin1600'})
    def test_mismatch(self):
        rows,au=self.parse(example(finish='1:36.1'));self.assertFalse(rows);self.assertTrue(any('mismatch' in x for x in au['issues']))
    def test_last3f_mismatch(self):
        rows,au=self.parse(example(last='36.1'));self.assertFalse(rows)
    def test_nodate_leak(self):
        rows,au=self.parse(example(year=2026,month=12,day=27),'2026-1kyoto1.pdf');self.assertFalse(rows)
    def test_restrictions(self):
        self.assertEqual(restrictions('牝;負担重量は,馬齢重量','','未勝利'),('牝馬限定','馬齢'))
        self.assertEqual(restrictions('負担重量は,ハンデキャップ','','3勝クラス'),('性別制限記載なし','ハンデ'))
    def test_holdout_same_group(self):
        rr=self.parse(example())[0][0]
        rows=[dict(rr,date='2025-04-01',race_no=i) for i in range(1,6)]
        rows+=[dict(rr,date='2026-04-01',going='重',winning_ticks=980),dict(rr,date='2026-04-01',going='良',winning_ticks=970)]
        result=compare(rows)['holdout']['kyoto1600']['winning_ticks']
        self.assertEqual(result['重']['median_residual'],2)
        self.assertEqual(result['良']['median_residual'],1)
    def test_holdout_no_mixing(self):
        rr=self.parse(example())[0][0]
        rows=[dict(rr,date='2025-04-01',race_no=i) for i in range(1,6)]
        rows+=[dict(rr,date='2026-04-01',going='重',weight='ハンデ',winning_ticks=980)]
        self.assertFalse(compare(rows,matching_restrictions=True)['holdout'])
if __name__=='__main__':unittest.main()
