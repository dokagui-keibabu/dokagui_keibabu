import sys, unittest, tempfile
from pathlib import Path
from datetime import date, datetime
from lxml import html
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from jra_result_reference import (parse_race, parse_meeting, load_meeting, add_results, expected_previous, JST)
DAY=date(2026,12,27)
AT=datetime.fromisoformat('2026-12-28T12:00:00+09:00')
def unit(rn=1,day='2026-12-27',venue='中山',going='稍重',surface='芝',age='2歳',marked='',refunded=True,broken=False):
    y,m,d=map(int,day.split('-'))
    rows=[]
    for i in range(1,7):
        rows.append(f'<tr><td class="place">{i}</td><td class="num">{i}</td><td class="pop">{i}</td><td class="corner"><ul><li>{i}</li><li>{7-i}</li></ul></td><td class="time">1:12.0</td><td class="margin">{marked if i==1 else ""}</td></tr>')
    return f'''<div class="race_result_unit"><div class="race_header"><div class="date">{y}年{m}月{d}日（日曜） 5回{venue}8日</div><div class="baba">天候晴{surface}{going}</div><div class="time">発走時刻:10時00分</div>
    <div class="race_title"><div class="race_number"><img alt="{rn}レース"></div><h2>試験競走</h2><div class="category">{age}</div><div class="class">未勝利</div><div class="course">コース：1,200メートル（{surface}・右）</div></div></div>
    <table>{''.join(rows)}</table><div class="result_time_data"><table><tr><th>ハロンタイム</th><td>12.0 - 12.0 - 12.0 - 12.0 - 12.0 - 12.0</td></tr><tr><th>上り</th><td>4F 48.0 - 3F {'35.9' if broken else '36.0'}</td></tr></table></div>
    <div class="result_corner_place"><table><tr><th>3コーナー</th><td>1,2,3,4,5,6</td></tr><tr><th>4コーナー</th><td>6,5,4,3,2,1</td></tr></table></div>
    {'<div class="refund_area">試験欄</div>' if refunded else ''}</div>'''
def markup(x):return ('<meta charset="utf-8">'+x).encode()
def menu(day='2026-12-27',venue='中山',races=(1,2)):
    y,m,d=map(int,day.split('-'));code=day.replace('-','')
    return markup(f'<div class="race_list_header">{y}年{m}月{d}日（日曜） 5回{venue}8日</div>'+''.join(f'<a href="/JRADB/accessS.html?CNAME=pw01sde010620260508{r:02}{code}/AA"><img alt="{r}レース"></a>' for r in races))
class ResultTests(unittest.TestCase):
    def test_partial_and_exclusion(self):
        rows,errors=load_meeting(markup(unit()+unit(rn=2,age='障害3歳以上')),menu(),DAY,'中山')
        self.assertEqual(len(rows),1);self.assertEqual(len(errors),11)
        self.assertEqual(errors[0]['reason'],'障害競走（対象外）')
        self.assertEqual(rows[0]['winning_ticks'],720);self.assertEqual(rows[0]['last3f_ticks'],360)
        self.assertEqual(rows[0]['positions']['last_leaders'],[6])
    def test_missing_link_or_not_confirmed(self):
        rows,err=load_meeting(markup(unit()+unit(rn=2,refunded=False)),menu(races=(1,)),DAY,'中山')
        self.assertEqual(len(rows),1);self.assertEqual(len(err),11)
        rows,err=load_meeting(markup(unit()),menu(races=()),DAY,'中山')
        self.assertEqual(len(rows),0);self.assertEqual(len(err),12)
    def test_wrong_date_venue_laps(self):
        with self.assertRaises(ValueError):parse_meeting(markup(unit()),menu(venue='阪神'),DAY,'中山')
        for bad in (unit(venue='阪神'),unit(day='2026-12-26'),unit(broken=True)):
            rows,err=parse_meeting(markup(bad),menu(),DAY,'中山')
            self.assertEqual(len(rows),0)
    def test_duplicate_and_record(self):
        with self.assertRaises(ValueError):parse_meeting(markup(unit()+unit()),menu(),DAY,'中山')
        for marker,expected in [('レコード','record'),('タイレコード','tie'),('','not_marked')]:
            self.assertEqual(parse_race(html.fromstring(unit(marked=marker)),DAY,'中山')['record_status'],expected)
    def test_merge_and_reference_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            def entry(day,surface='芝',time='12:00:00'):
                (folder/(day+'m')).write_bytes(menu(day))
                (folder/(day+'h')).write_bytes(markup(unit(day=day,marked='レコード',surface=surface)))
                return {'venue':'nakayama','date':day,'menu':day+'m','html':day+'h','captured_at':day+'T'+time+'+09:00'}
            incoming=[entry('2026-12-26'),entry('2026-12-27',surface='ダート')]
            base={'schema':1,'status':'ready','updated_at':'2026-12-27T09:00:00+09:00','meetings':[{'venue':'nakayama','date':'2026-12-27','schedule_source':'https://www.jra.go.jp/datafile/seiseki/','surfaces':{'turf':{'articles':[{'synthetic':'unchanged'}]}}}]}
            out=add_results(base,incoming,folder,AT)
            m=out['meetings'][1]
            self.assertEqual(m['surfaces']['turf']['previous']['race_rows'][0]['winning_ticks'],720)
            self.assertEqual(m['surfaces']['turf']['current']['race_rows'],[])
            self.assertEqual(m['surfaces']['dirt']['current']['time']['records'],1)
            self.assertEqual(m['surfaces']['dirt']['current']['time']['verdict'],'判定保留')
            self.assertEqual(m['surfaces']['turf']['articles'],[{'synthetic':'unchanged'}])
            self.assertEqual(m['surfaces']['turf']['previous']['coverage']['unknown'],11)
            self.assertNotIn('previous',base['meetings'][0]['surfaces']['turf'])
            early=entry('2026-12-27',time='09:00:00')
            e=add_results({'schema':1,'status':'unconfigured','meetings':[]},[early],folder,AT)
            self.assertEqual(e['meetings'][0]['surfaces']['turf']['current']['race_rows'],[])
            self.assertEqual(e['meetings'][0]['surfaces']['turf']['current']['coverage']['unknown'],12)
    def test_weekend_rule(self):
        self.assertEqual(expected_previous(DAY),date(2026,12,26))
        self.assertEqual(expected_previous(date(2026,12,26)),date(2026,12,20))
if __name__=='__main__':unittest.main()
