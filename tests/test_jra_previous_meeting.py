import sys,unittest
from pathlib import Path
from datetime import date
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from jra_previous_meeting import reference_day,weather_summary,previous_evidence
from jra_tb_observations import count,pace_band,snapshot,JST
from datetime import datetime
from test_jra_tb_observations import row

class PreviousTests(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(reference_day(date(2026,12,27)),date(2026,12,26))
        self.assertEqual(reference_day(date(2026,12,26)),date(2026,12,20))
        self.assertIsNone(reference_day(date(2026,12,28)))
    def test_exact_venue_date_and_all_surfaces(self):
        day=date(2026,12,27); prev=date(2026,12,26)
        rows=[row(1,prev),dict(row(2,prev),surface='ダート'),dict(row(3,prev),going='重'),dict(row(4,prev),venue='阪神'),row(5,date(2026,12,20))]
        p=previous_evidence(day,'中山',rows,[],count,pace_band)
        self.assertEqual([g['races'] for g in p['groups']],[2,1]);self.assertEqual(len(p['races']),3)
        self.assertEqual(len(p['groups'][0]['going_groups']),2);self.assertEqual(p['tb_status'],'未判定')
    def test_no_fallback(self):
        p=previous_evidence(date(2026,12,27),'中山',[row(day=date(2026,12,20))],[],count,pace_band)
        self.assertEqual(p['status'],'未取得');self.assertEqual(p['races'],[])
    def test_missing_not_zero(self):
        p=weather_summary(date(2026,12,26),date(2026,12,20),'中山',None)
        self.assertEqual(len(p['missing_dates']),5);self.assertIsNone(p['total_rain_mm'])
    def test_daily_boundary_and_sum(self):
        p=weather_summary(date(2026,12,26),date(2026,12,20),'中山',{'venue':'中山','kind':'近隣観測','station':'架空','source_url':'https://www.data.jma.go.jp/example','daily':[{'date':f'2026-12-{i}','rain_mm':i-20,'sun_hours':0} for i in range(20,28)]})
        self.assertEqual(p['total_rain_mm'],15);self.assertEqual(p['total_sun_hours'],0);self.assertEqual(p['reference_day']['rain_mm'],0)
        self.assertEqual(p['between'][-1]['date'],'2026-12-25')
    def test_sunday_no_inbetween_full_day(self):
        p=weather_summary(date(2026,12,27),date(2026,12,26),'中山',None)
        self.assertEqual(p['between'],[]);self.assertIsNone(p['total_rain_mm'])
    def test_morning_without_current_results(self):
        day=date(2026,12,27);prev=date(2026,12,26)
        p=snapshot([],[],[],[],day,'中山',datetime.now(JST),0,[row(day=prev)])
        self.assertEqual(p['groups'],[]);self.assertEqual(p['previous_meeting']['groups'][0]['races'],1)
        self.assertEqual(p['views']['1']['race_nos'],[])
    def test_unknown_position_not_excluded(self):
        p=previous_evidence(date(2026,12,27),'中山',[dict(row(day=date(2026,12,26)),positions=None)],[],count,pace_band)
        self.assertEqual(p['groups'][0]['races'],1);self.assertEqual(p['groups'][0]['complete'],0)
if __name__=='__main__':unittest.main()
