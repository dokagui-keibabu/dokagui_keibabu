import sys,unittest
from datetime import date,datetime,timedelta
from pathlib import Path
from lxml import html
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from jra_tb_observations import (allocation,positions,pace_band,count,groups,
    historical_position_reference,validated_articles,view_at,snapshot,JST)
DAY=date(2026,12,27)
def row(rn=1,day=DAY,going='稍重',course='nakayama_turf_2000'):
    return {'date':day.isoformat(),'venue':'中山','race_no':rn,'surface':'芝','going':going,
        'course':course,'age_group':'2歳','race_class':'新馬','start_at':f'{day}T12:{rn:02}:00+09:00',
        'allocation':{'early_m':1000,'early_ticks':620,'ratio':1.02},
        'positions':{'runners':[
            {'num':1,'first_corner':1,'last_corner':4,'finish':2,'popularity':5},
            {'num':2,'first_corner':2,'last_corner':1,'finish':4,'popularity':1},
            {'num':3,'first_corner':3,'last_corner':2,'finish':1,'popularity':2},
            {'num':4,'first_corner':4,'last_corner':3,'finish':3,'popularity':4}],
            'first_leaders':[1],'last_leaders':[2]}}
def hist():
    out=[]
    for i in range(8):
        x=row(day=DAY-timedelta(days=i+1));x['allocation']['ratio']=.97+.01*i;out.append(x)
    return out
def article(hour='11:00',side='外を評価',kind='騎手の見解',surface='芝'):
    return {'venue':'中山','surface':surface,'published_at':f'2026-12-27T{hour}:00+09:00','observed_date':'2026-12-27','kind':kind,'speaker':'架空の騎手','publisher':'架空の媒体','url':'https://example.com/article','side':side,'summary':'架空の見解'}
def pos_html(last='4',bad=False,missing=False):
    # Synthetic data. Official-like separate corner and finish table.
    tr=[]
    for i in range(1,5):
        tr.append(f'<tr><td class="place">{i if not bad or i!=4 else "中止"}</td><td class="num">{i}</td><td class="pop">{i}</td><td class="corner"><ul><li>{i}</li>{"" if missing and i==4 else f"<li>{5-i}</li>"}</ul></td></tr>')
    return html.fromstring('<div><div class="result_corner_place"><table><tr><th>3コーナー</th><td>1,2,3,4</td></tr><tr><th>'+last+'コーナー</th><td>4,3,2,1</td></tr></table></div><table>'+''.join(tr)+'</table></div>')
class TBTests(unittest.TestCase):
    def test_allocation_odd_exact_boundary(self):
        a=allocation(2500,[70]+[120]*12)
        self.assertEqual((a['early_m'],a['early_ticks']),(1100,670))
        self.assertAlmostEqual(a['ratio'],670*2500/(1100*1510))
    def test_allocation_even(self):
        self.assertEqual(allocation(1800,[120]*9)['early_m'],800)
    def test_wrong_lap_length(self):
        with self.assertRaises(ValueError):allocation(2500,[120]*12)
    def test_positions_separate_first_and_last(self):
        p=positions(pos_html());self.assertEqual((p['first_leaders'],p['last_leaders']),([1],[4]))
    def test_bad_ranks_and_nonfinish(self):
        for e in [pos_html(last='3'),pos_html(bad=True),pos_html(missing=True)]:
            with self.assertRaises(ValueError):positions(e)
    def test_counts_denominators(self):
        x=count([row(),dict(row(2),positions=None)])
        self.assertEqual((x['races'],x['complete'],x['first_leader_top3'],x['last_leader_top3']),(2,1,1,0))
        self.assertEqual((x['front_top3'],x['top3_horses'],x['front_horses'],x['other_top3'],x['first_leader_nonfav_top3']),(2,3,3,1,1))
        self.assertEqual(x['changed_leader_races'],1)
    def test_tied_first_no_single_lead_metric(self):
        x=row();x['positions']['runners'][1]['first_corner']=1
        self.assertEqual(count([x])['first_leader_races'],0)
    def test_no_race_mixing(self):
        a=row();a['pace']={'band':'中央域'};b=dict(a,surface='ダート',going='重')
        self.assertEqual(len(groups([a,b])),2)
    def test_pace_excludes_future_same_date(self):
        r=row();h=hist()+[row(day=DAY),row(day=DAY+timedelta(days=1))]
        self.assertEqual(pace_band(r,h)['n'],8)
        self.assertEqual(pace_band(r,h)['scope'],'同条件')
    def test_pace_requires_matching_track(self):
        r=row();h=[dict(x,going='良') for x in hist()]
        self.assertEqual(pace_band(r,h)['band'],'未分類')
    def test_pace_broad_is_labelled_reference(self):
        h=[dict(x,race_class='1勝クラス') for x in hist()]
        self.assertEqual(pace_band(row(),h)['scope'],'同コース・同馬場（参考）')
    def test_reference_insufficient(self):
        r=row();r['pace']={'band':'未分類','scope':'基準不足'}
        h=[row(day=DAY-timedelta(days=1)),row(day=DAY)]
        z=historical_position_reference(r,h,[])
        self.assertEqual((z['course_going']['n'],z['course_going']['status'],z['course_going']['counts']),(1,'基準不足',None))
    def test_article_cutoff_and_observation(self):
        r=row(2);a=article('11:00');b=dict(article('13:00'),url='https://example.com/later');a['observed_date']='2026-12-26'
        aa=validated_articles([b,a],DAY,'中山')
        r['pace']={'band':'未分類'};v=view_at([r],aa,2)
        self.assertEqual(v['article_indexes'],[0]);self.assertEqual(v['race_nos'],[])
        self.assertEqual(view_at([r],aa,1)['article_indexes'],[])
        self.assertEqual(view_at([r],aa,13)['article_indexes'],[0,1])
    def test_article_dedup_and_bad_measurement(self):
        for a in [[article(),article()],[article(kind='記事掲載の測定値')],[dict(article(),observed_date='2026-12-28')]]:
            with self.assertRaises(ValueError):validated_articles(a,DAY,'中山')
    def test_historical_date_guard(self):
        with self.assertRaises(ValueError):snapshot([row()],[],[],[],DAY,'中山',datetime.now(JST),0,[row()])
if __name__=='__main__':unittest.main()
