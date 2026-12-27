import sys,unittest,copy,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from jra_integrated_preview import combine,standalone

def packet():
    base={'date':'2026-12-27','venue':'中山','research_only':True}
    race=dict(base,race_no=1,surface='芝',distance=2000,going='稍重',winning_ticks=1230,last3f_ticks=360,source_url='https://www.jra.go.jp/result')
    return (dict(base,cushion={'measured_at':'2026-12-27T09:00:00+09:00','value':8.9}),dict(base,schema=1,kind='official_local',races=[race]),dict(base,schema='tb-observations-1',kind='official_local',races=[dict(race)],views={},articles=[],previous_meeting={}))
class IntegrationTests(unittest.TestCase):
    def test_correct_join(self):self.assertEqual(combine(*packet())['venue'],'中山')
    def test_wrong_date(self):
        a,b,c=packet();a['date']='2026-12-26'
        with self.assertRaises(ValueError):combine(a,b,c)
    def test_mismatched_race(self):
        a,b,c=packet();b['races'][0]['winning_ticks']=1231
        with self.assertRaises(ValueError):combine(a,b,c)
    def test_mismatched_observation(self):
        a,b,c=packet();a['cushion']['measured_at']='2026-12-26T09:00:00+09:00'
        with self.assertRaises(ValueError):combine(a,b,c)
    def test_duplicate(self):
        a,b,c=packet();b['races'].append(b['races'][0])
        with self.assertRaises(ValueError):combine(a,b,c)
    def test_morning_partial(self):
        a,b,c=packet();b['races']=[];c['races']=[]
        self.assertFalse(combine(a,b,c)['clocks']['races'])
    def test_previous_date_mismatch(self):
        a,b,c=packet();c['previous_meeting']={'date':'2026-12-26'}
        with self.assertRaises(ValueError):combine(a,b,c,b)
    def test_previous_clock_no_future_baseline(self):
        a,b,c=packet();c['previous_meeting']={'date':'2026-12-26','races':[]};prev=copy.deepcopy(b);prev['date']='2026-12-26';prev['races'][0]['date']='2026-12-26';prev['races'][0]['comparisons']={'time':{'good':{'last_date':'2026-12-26'}}}
        with self.assertRaises(ValueError):combine(a,b,c,prev)
    def test_forecast_rejected_for_wrong_date(self):
        a,b,c=packet();f={'venue':'中山','date':'2026-12-26','source_url':'https://www.data.jma.go.jp/example','issued_at':'2026-12-27T05:00:00+09:00','rain_start':'2026-12-27T06:00:00+09:00','rain_end':'2026-12-28T06:00:00+09:00','through':'2026-12-27T18:00:00+09:00'}
        with self.assertRaises(ValueError):combine(a,b,c,forecasts=[f])
    def test_prior_observation_published_on_target(self):
        a,b,c=packet();c['previous_meeting']={'date':'2026-12-26'};a1={'venue':'中山','observed_date':'2026-12-26','published_at':'2026-12-27T05:00:00+09:00','surface':'芝','kind':'記者の見解','topic':'時計','url':'https://example.org/','summary':'架空の見解','publisher':'架空','speaker':'架空'}
        self.assertEqual(len(combine(a,b,c,evidence=[a1])['evidence']),1)
    def test_safe_embedding(self):
        v=standalone('<script type="application/json" id="embedded">null</script>',{'text':'</script><script>bad</script>'})
        self.assertNotIn('<script>bad',v);self.assertIn('\\u003c',v)
if __name__=='__main__':unittest.main()
