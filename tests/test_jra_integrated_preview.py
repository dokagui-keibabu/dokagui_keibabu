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
    def test_safe_embedding(self):
        v=standalone('<script type="application/json" id="embedded">null</script>',{'text':'</script><script>bad</script>'})
        self.assertNotIn('<script>bad',v);self.assertIn('\\u003c',v)
if __name__=='__main__':unittest.main()
