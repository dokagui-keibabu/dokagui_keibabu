import sys, unittest, tempfile
from pathlib import Path
from datetime import date,datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from nar_result_reference import parse_menu, parse_race, load_meeting, add_results, official_url, check_url, VENUES
DAY=date(2026,12,25)
AT=datetime.fromisoformat('2026-12-28T12:00:00+09:00')
CAP=datetime.fromisoformat('2026-12-25T17:00:00+09:00')
BASE={'schema':1,'status':'unconfigured','updated_at':None,'meetings':[]}
def doc(s):return ('<meta charset="utf-8">'+s).encode()
def menu(day=DAY,v='sonoda',n=1):
    name,_,direction=VENUES[v]
    rows=''.join(f'<tr><td>{i}R</td><td>10:30</td><td></td><td>特別</td><td>試験名</td><td>{direction}1200m</td><td>晴</td><td>重</td><td>3</td><td><a href="{official_url(day,v,i)}">成績</a></td></tr>' for i in range(1,n+1))
    return doc(f'<section class="raceTable"><table><tr><th>{day.year}年{day.month}月{day.day}日（金） {name}競馬 当日メニュー</th></tr><tr class="subHeader">'+''.join(f'<th>{x}</th>' for x in ['競走','発走時刻','変更','競走種類','競走名・出馬表','コース','天候','馬場','頭数','オッズ・映像・成績'])+'</tr>'+rows+'</table><table class="winnerSearch"><tr class="subHeader"><th>他の表</th></tr></table></section>')
def race(day=DAY,v='sonoda',rn=1,laps=True,closing=True,payment=True,corner=True,marker='',badlap=False,badclosing=False,ties=False,badpos=False):
    name,_,direction=VENUES[v]
    hs={'a':'着順','c':'馬番','k':'タイム','l':'着差','n':'コーナー通過順','o':'人気'}
    rows=''
    for i in range(1,4):
        ranks='1-1' if ties and i==2 else f'{i}-{i}'
        rr={'a':str(i),'c':str(i),'k':'1:12.0','l':marker if i==1 else '', 'n':('' if badpos and i==2 else ranks),'o':str(i)}
        rows+='<tr>'+''.join(f'<td class="{k}">{val}</td>' for k,val in rr.items())+'</tr>'
    lt='<section class="timeTable"><table><thead><tr><th></th><th>3F</th></tr></thead><tbody><tr><td>上がりタイム</td><td>'+('35.9' if badclosing else '36.0')+'</td></tr></tbody></table></section>' if closing else ''
    if laps:lt+='<section class="timeTable"><table><thead><tr><th></th>'+''.join(f'<th>{i*200}m</th>' for i in range(1,7))+'</tr></thead><tbody><tr><td>ハロンタイム</td>'+''.join(f'<td>{"12.1" if badlap and i==1 else "12.0"}</td>' for i in range(1,7))+'</tr></tbody></table></section>'
    cor='<section class="cornerPassTable"><table><tr><td>3角</td><td>1,2,3</td></tr><tr><td>4角</td><td>1,2,3</td></tr></table></section>' if corner else ''
    refund='<section class="newRefundTable"><table><tr><td class="title">単勝</td><td>1</td><td>100円</td></tr></table></section>' if payment else ''
    return doc(f'<h4>{day.year}年{day.month}月{day.day}日（金） {name} 第{rn}競走 競走成績</h4><section class="raceTitle"><h3>試験名3歳以上特別</h3><ul class="dataArea"><li>ダート 1200m（{direction}） 天候：晴 馬場：重 サラブレッド系 3歳以上 定量</li></ul></section><section class="gradeTable"><table><tr>'+''.join(f'<th class="{k}">{w}</th>' for k,w in hs.items())+'</tr>'+rows+'</table></section>'+refund+lt+cor)
class NarTests(unittest.TestCase):
    def test_identity_and_dynamic_schedule(self):
        for v in VENUES:
            m=parse_menu(menu(v=v,n=11),DAY,v,official_url(DAY,v))
            self.assertEqual(len(m),11)
            r=parse_race(race(v=v),DAY,v,1,m[1],CAP)
            self.assertEqual((r['winning_ticks'],r['last3f_ticks'],r['early_m'],r['early_ticks']),(720,360,600,360))
            self.assertEqual(r['field_size'],3)
        with self.assertRaises(ValueError):parse_menu(menu(v='urawa'),DAY,'sonoda',official_url(DAY,'sonoda'))
        with self.assertRaises(ValueError):check_url(official_url(DAY,'urawa',1),DAY,'sonoda',1)
        with self.assertRaises(ValueError):check_url(official_url(DAY,'sonoda',1)+'&k_raceNo=1',DAY,'sonoda',1)
    def test_missing_laps_positions_and_record(self):
        m=parse_menu(menu(),DAY,'sonoda',official_url(DAY,'sonoda'))[1]
        for marker,expected in [('レコード','record'),('レコードタイ','tie'),('','not_marked')]:
            r=parse_race(race(laps=False,marker=marker,badpos=True),DAY,'sonoda',1,m,CAP)
            self.assertEqual(r['record_status'],expected);self.assertIsNone(r['early_m']);self.assertIsNone(r['field_size']);self.assertEqual(r['last3f_ticks'],360)
        r=parse_race(race(laps=False,closing=False),DAY,'sonoda',1,m,CAP)
        self.assertIsNone(r['last3f_ticks'])
        r=parse_race(race(ties=True),DAY,'sonoda',1,m,CAP)
        self.assertEqual(len(r['leaders']),2)
    def test_unconfirmed_and_mismatched(self):
        m=parse_menu(menu(),DAY,'sonoda',official_url(DAY,'sonoda'))[1]
        for b in [race(day=date(2026,12,24)),race(v='urawa'),race(rn=2),race(payment=False),race(badlap=True),race(badclosing=True)]:
            with self.assertRaises(ValueError):parse_race(b,DAY,'sonoda',1,m,CAP)
        with self.assertRaises(ValueError):parse_race(race(),DAY,'sonoda',1,m,datetime.fromisoformat('2026-12-25T09:00:00+09:00'))
    def test_merge_preserves_jra_and_uses_local_previous(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)
            def entry(d,v='sonoda',n=2):
                a=d.isoformat()+v;b=a+'-race'
                (f/a).write_bytes(menu(d,v,n));(f/b).write_bytes(race(d,v))
                return dict(venue=v,date=d.isoformat(),menu=a,menu_url=official_url(d,v),races={'1':b},captured_at=d.isoformat()+'T17:00:00+09:00')
            friday=entry(DAY);sat=entry(date(2026,12,26))
            central={'venue':'nakayama','date':'2026-12-26','schedule_source':'https://www.jra.go.jp/datafile/seiseki/','surfaces':{'turf':{'articles':[{'preserve':True}]}}}
            base={'schema':1,'status':'ready','updated_at':CAP.isoformat(),'meetings':[central]}
            out,audit=add_results(base,[friday,sat],f,AT)
            self.assertEqual(out['meetings'][0],central)
            s=out['meetings'][-1]['surfaces']['dirt']
            self.assertEqual(s['previous']['date'],'2026-12-25')
            self.assertEqual(s['current']['coverage'],{'expected':2,'confirmed':1,'excluded':0,'unknown':1})
            self.assertEqual(len(audit),2)
            self.assertEqual(s['current']['time']['verdict'],'判定保留')
            self.assertNotIn('previous',base['meetings'][0]['surfaces']['turf'])
            with self.assertRaises(ValueError):add_results(base,[friday,friday],f,AT)
if __name__=='__main__':unittest.main()
