import sys
import unittest
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from jra_baba_snapshot import parse

AS=datetime.fromisoformat('2026-12-27T10:00:00+09:00')
PAGE='<h2>第5回中山競馬第8日<span>（2026年12月27日（日曜））</span></h2>'
def unit(t,v):return f'<div class="unit"><div class="time">{t}</div><div class="cushion">{v}</div></div>'
def cushion(s):return '<div id="cushion_data_list"><div title="中山">'+s+'</div></div>'
def moist(s):return '<div id="moist_data_list"><div title="中山">'+s+'</div></div>'
def munit(t,g,c,cond='wet'):
    return '<div class="unit"><div class="time">'+t+'</div><div class="turf"><span class="mg" data-condition="'+cond+'">'+g+'</span><span class="m4c" data-condition="'+cond+'">'+c+'</span></div></div>'
class BabaSnapshotTests(unittest.TestCase):
    def get(self,c=None,m=None,html=PAGE,venue='中山'):return parse(html,c,m,venue=venue,as_of=AS)
    def test_date_and_venue(self):
        self.assertEqual(self.get(cushion(unit('12月27日（日曜）9時00分','8.8')))['cushion']['value'],8.8)
        self.assertEqual(self.get(html=PAGE.replace('2026','2025'))['status'],'unverified_meeting')
        self.assertEqual(self.get(venue='阪神')['status'],'unverified_meeting')
    def test_old_not_today(self):
        self.assertIsNone(self.get(cushion(unit('12月26日（土曜）9時00分','8.8')))['cushion'])
    def test_future_not_used(self):
        self.assertEqual(self.get(cushion(unit('12月27日（日曜）11時00分','9.4')+unit('12月27日（日曜）9時00分','8.8')))['cushion']['value'],8.8)
    def test_latest_measured(self):
        self.assertEqual(self.get(cushion(unit('12月27日（日曜）7時00分','8.0')+unit('12月27日（日曜）9時00分','8.8')))['cushion']['value'],8.8)
    def test_wrong_venue_fragment(self):
        self.assertIsNone(self.get(cushion(unit('12月27日（日曜）9時00分','8.8')).replace('title="中山"','title="阪神"'))['cushion'])
    def test_condition_at_measurement_not_live(self):
        r=self.get(m=moist(munit('12月27日（日曜）5時30分','13.5','14.3')))
        self.assertEqual(r['moisture']['turf']['going_at_measurement'],'稍重')
        self.assertIsNone(r['live_going'])
    def test_invalid_numbers(self):
        self.assertIsNone(self.get(cushion(unit('12月27日（日曜）9時00分','999')))['cushion'])
        self.assertIsNone(self.get(m=moist(munit('12月27日（日曜）5時30分','101','14.3')))['moisture'])
    def test_duplicate_conflict(self):
        with self.assertRaises(ValueError):self.get(cushion(unit('12月27日（日曜）9時00分','8.8')+unit('12月27日（日曜）9時00分','9.0')))
    def test_missing(self):
        self.assertEqual(self.get()['status'],'no_today_measurements')
    def test_live_condition_retrieval_not_measurement_time(self):
        stamp=datetime.fromisoformat('2026-12-27T09:55:00+09:00')
        payload={'kaisai_info':[{'jyoname':'中山','kaisai_ymd':'20261227','ba_s':'良','ba_d':'稍重'}]}
        r=parse(PAGE,None,None,venue='中山',as_of=AS,condition=payload,condition_received_at=stamp)
        self.assertEqual(r['live_going']['turf'],'良')
        self.assertEqual(r['live_going']['retrieved_at'],stamp.isoformat())
        payload['kaisai_info'][0]['kaisai_ymd']='20261226'
        self.assertIsNone(parse(PAGE,None,None,venue='中山',as_of=AS,condition=payload,condition_received_at=stamp)['live_going'])
    def test_old_retrieval(self):
        stamp=datetime.fromisoformat('2026-12-26T09:55:00+09:00')
        payload={'kaisai_info':[{'jyoname':'中山','kaisai_ymd':'20261227','ba_s':'良'}]}
        self.assertIsNone(parse(PAGE,None,None,venue='中山',as_of=AS,condition=payload,condition_received_at=stamp)['live_going'])
    def test_timezone(self):
        with self.assertRaises(ValueError):parse(PAGE,None,None,venue='中山',as_of=datetime(2026,12,27,10))
if __name__=='__main__':unittest.main()
