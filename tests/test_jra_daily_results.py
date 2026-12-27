import sys,unittest
from datetime import date,timedelta,datetime
from pathlib import Path
from lxml import html
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from jra_daily_results import (parse_race,parse_meeting,links,post_action,
    make_snapshot,history_merge,cname_url,BASE,JST)

DAY=date(2026,12,27)
def unit(rn=1,marker='',lap='12.0 - 12.0 - 12.0 - 12.0 - 12.0 - 12.0',last='36.0',winner='1:12.0',venue='中山',refund=True,age='2歳',cls='未勝利',grade=''):
    # Entirely artificial fixture. No copied official result content.
    return f'''<div class="race_result_unit"><div class="race_header"><div class="cell date">2026年12月27日（日曜） 5回{venue}8日</div><div class="cell baba">天候晴芝稍重</div>
    <div class="race_title"><div class="race_number"><img alt="{rn}レース"></div><h2>架空のレース{grade}</h2><div class="cell category">{age}</div><div class="cell class">{cls}</div>
    <div class="cell course">コース：1,200メートル（芝・右 外）</div></div></div>
    <table><tr><td class="place">1</td><td class="time">{winner}</td><td class="margin">{marker}</td><td class="f_time">34.1</td></tr></table>
    <div class="result_time_data"><table><tr><th>ハロンタイム</th><td>{lap}</td></tr><tr><th>上り</th><td>4F 48.0 - 3F {last}</td></tr></table></div>
    {'<div class="refund_area">架空の払戻欄</div>' if refund else ''}</div>'''
def markup(s):return ('<meta charset="utf-8">'+s).encode()
def menu(venue='中山'):
    return markup('<div class="race_list_header">2026年12月27日（日曜） 5回'+venue+'8日</div>'+
        ''.join(f'<a href="/JRADB/accessS.html?CNAME=pw01sde010620260508{r:02}20261227/AA"><img alt="{r}レース"></a>' for r in range(1,13)))
def sample(**kw):return parse_race(html.fromstring(unit(**kw)),DAY,'中山')

class TestDaily(unittest.TestCase):
    def test_actual_race_closing_not_horse(self):
        r=sample()
        self.assertEqual((r['winning_ticks'],r['last3f_ticks'],r['course']),(720,360,'nakayama_turf_1200'))
    def test_record_flags(self):
        self.assertEqual(sample(marker='レコード')['record_status'],'record')
        self.assertEqual(sample(marker='タイレコード')['record_status'],'tie')
        self.assertEqual(sample(marker='<img alt="レコードタイ">')['record_status'],'tie')
        self.assertEqual(sample()['record_status'],'not_marked')
    def test_grade_from_explicit_icon(self):
        self.assertEqual(sample(cls='オープン',grade='<img alt="GⅠ">')['race_class'],'GI')
    def test_not_confirmed(self):
        with self.assertRaisesRegex(ValueError,'not confirmed'):sample(refund=False)
    def test_lap_sum_mismatch(self):
        with self.assertRaisesRegex(ValueError,'clock/lap'):sample(winner='1:12.1')
    def test_closing_mismatch(self):
        with self.assertRaisesRegex(ValueError,'clock/lap'):sample(last='35.1')
    def test_wrong_venue(self):
        with self.assertRaisesRegex(ValueError,'date/venue'):sample(venue='阪神')
    def test_wrong_menu(self):
        with self.assertRaisesRegex(ValueError,'menu date/venue'):parse_meeting(markup(unit()),menu('阪神'),DAY,'中山')
    def test_missing_and_pending(self):
        rows,errors=parse_meeting(markup(unit()+unit(rn=2,refund=False)),menu(),DAY,'中山')
        self.assertEqual(len(rows),1);self.assertEqual(len(errors),11)
    def test_duplicate_result(self):
        with self.assertRaisesRegex(ValueError,'duplicate'):parse_meeting(markup(unit()+unit()),menu(),DAY,'中山')
    def test_url_validation(self):
        for bad in ['https://other.test/JRADB/accessS.html?CNAME=pw01sde123/AA','https://www.jra.go.jp/JRADB/accessS.html?CNAME=test','http://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sde123/AA']:
            with self.assertRaises(ValueError):cname_url(bad)
    def test_group_and_day_cutoff(self):
        rows,err=parse_meeting(markup(unit()),menu(),DAY,'中山')
        h=[]
        for i in range(1,9):
            h.append(dict(course='nakayama_turf_1200',date=(DAY-timedelta(days=i)).isoformat(),race_no=3,age_group='2歳',race_class='未勝利',going='良',winning_ticks=710,last3f_ticks=350,source_url='https://www.jra.go.jp/example.pdf'))
        for d in [DAY,DAY+timedelta(days=1)]:
            h.append(dict(h[0],date=d.isoformat(),winning_ticks=500))
        snap=make_snapshot(rows,err,DAY,'中山',datetime.now(JST),h)
        ref=snap['races'][0]['comparisons']['time']
        self.assertEqual((ref['good']['n'],ref['good']['seconds'],ref['vs_good'],ref['same']['status']),(8,71.0,1.0,'insufficient'))
        self.assertEqual(ref['good']['provisional_label'],'かかる')
    def test_conflict_history(self):
        r=dict(date='2026-01-01',course='nakayama2000',race_no=1,age_group='2歳',race_class='新馬',going='良',winning_ticks=1200,last3f_ticks=360)
        self.assertEqual(len(history_merge([r,dict(r,course='nakayama_turf_2000')])),1)
        with self.assertRaises(ValueError):history_merge([r,dict(r,winning_ticks=1201)])
    def test_navigation_from_visible_result(self):
        h=html.fromstring('<a onclick="return doAction(\'/JRADB/accessS.html\', \'pw01srl123/AA\');">レース選択へ戻る</a>')
        self.assertEqual(post_action(h,'pw01srl','レース選択'),'pw01srl123/AA')
if __name__=='__main__':unittest.main()
