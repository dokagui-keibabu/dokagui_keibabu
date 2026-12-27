import json, sys, tempfile, unittest
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from jra_track_reference import candidate
from test_jra_baba_snapshot import PAGE, unit, cushion, moist, munit
NOW=datetime.fromisoformat('2026-12-28T12:00:00+09:00')
class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=Path(self.tmp.name)
        self.e={'venue':'nakayama','date':'2026-12-27','captured_at':'2026-12-27T10:00:00+09:00',
                'source_url':'https://www.jra.go.jp/keiba/baba/','page':'main','cushion':'cu','moist':'mo',
                'condition':'condition','condition_received_at':'2026-12-27T09:59:00+09:00'}
        self.write('main',PAGE)
        self.write('cu',cushion(unit('12月26日（土曜）9時00分','8.1')+unit('12月27日（日曜）9時00分','8.6')+unit('12月27日（日曜）11時00分','9.8')))
        self.write('mo',moist(munit('12月27日（日曜）5時30分','12.2','12.3')))
        self.write('condition',json.dumps({'kaisai_info':[{'jyoname':'中山','kaisai_ymd':'20261227','ba_s':'良','ba_d':'稍重'}]},ensure_ascii=True))
    def tearDown(self):
        self.tmp.cleanup()
    def write(self,f,s):
        (self.base/f).write_text(s,encoding='cp932')
    def get(self):
        return candidate([self.e],self.base,NOW)['meetings'][0]['surfaces']
    def test_dates_and_values(self):
        r=self.get()
        self.assertEqual(r['turf']['cushion']['value'],8.6)
        self.assertEqual(r['turf']['prior_measurements']['cushion']['date'],'2026-12-26')
        self.assertEqual(r['turf']['moisture']['corner'],12.3)
        self.assertEqual(r['turf']['going']['value'],'良')
        self.assertEqual(r['dirt']['going']['value'],'稍重')
        self.assertNotIn('cushion',r['dirt'])
    def test_cp932_live_json(self):
        self.write('condition',json.dumps({'kaisai_info':[{'jyoname':'中山','kaisai_ymd':'20261227','ba_s':'良'}]},ensure_ascii=False))
        self.assertEqual(self.get()['turf']['going']['value'],'良')
    def test_previous_day_capture_not_current(self):
        self.e['captured_at']='2026-12-26T10:00:00+09:00'
        r=self.get()['turf']
        self.assertNotIn('cushion',r)
        self.assertNotIn('going',r)
        self.assertNotIn('moisture',r)
        self.assertEqual(r['prior_measurements']['cushion']['value'],8.1)
    def test_static_going_not_live(self):
        self.e.pop('condition_received_at')
        self.assertNotIn('going',self.get()['turf'])
    def test_wrong_date(self):
        self.e['date']='2026-12-28'
        with self.assertRaises(ValueError):self.get()
    def test_untrusted_source(self):
        self.e['source_url']='https://www.jra.go.jp.example.org/keiba/baba/'
        with self.assertRaises(ValueError):self.get()
    def test_duplicate(self):
        with self.assertRaises(ValueError):candidate([self.e,self.e],self.base,NOW)
    def test_future_capture(self):
        self.e['captured_at']='2026-12-29T10:00:00+09:00'
        with self.assertRaises(ValueError):self.get()
if __name__=='__main__':unittest.main()
