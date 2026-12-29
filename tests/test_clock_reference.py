"""Synthetic input only. These fixtures are never a public data source."""
import sys
import unittest
from decimal import Decimal as D
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from clock_reference import build, compare, COURSE_START, minimum_dates


def row(day='2025-06-01', course='nakayama2000', race_no='1', going='良', win='120.0', finish='35.0', **kwargs):
    r = dict(date=day, course=course, race_no=race_no, age_group='3歳以上', race_class='2勝',
             restriction='混合', going=going, winning_seconds=win, race_last3f_seconds=finish,
             source_url='https://www.keiba.go.jp/example' if course in {'urawa2000','nagoya2000','sonoda1400'} else 'https://www.jra.go.jp/example', verified='yes')
    r.update(kwargs)
    return r


def calc(rows, **kwargs):
    return build(rows, as_of='2026-12-27', min_races=kwargs.pop('min_races', 2), **kwargs)


class ClockResearchTests(unittest.TestCase):
    def test_all_11_cutoffs(self):
        self.assertEqual(len(COURSE_START), 11)
        for c, cutoff in COURSE_START.items():
            data = calc([row('2023-04-01', c), row(cutoff, c)], min_races=1)
            self.assertEqual(data['audit']['outside_period'], 1)
            self.assertEqual(data['groups'][0]['going']['良']['winning_seconds']['n'], 1)
    def test_hanshin_excludes_pre_reopening(self):
        data = calc([row('2025-02-28','hanshin1600'), row('2025-03-01','hanshin1600')], min_races=1)
        self.assertEqual(data['audit']['outside_period'], 1)
    def test_kyoto_opt_in_never_pre_renovation(self):
        rs = [row('2023-04-21','kyoto1600'), row('2023-04-22','kyoto1600')]
        self.assertEqual(calc(rs)['groups'], [])
        data = calc(rs, include_kyoto_2023=True, min_races=1)
        self.assertEqual(data['audit']['outside_period'], 1)
        self.assertEqual(minimum_dates(True)['kyoto1600'], '2023-04-22')
    def test_target_day_excluded(self):
        data = calc([row('2026-12-26'), row('2026-12-27'), row('2026-12-28')], min_races=1)
        self.assertEqual(data['audit']['outside_period'], 2)
    def test_separate_groups(self):
        data = calc([row(), row(race_no='2', race_class='1勝'), row(race_no='3', age_group='2歳'), row(race_no='4', restriction='牝')], min_races=1)
        self.assertEqual(len(data['groups']), 4)
    def test_signed_deltas_and_medians(self):
        data = calc([row(race_no='1',win='120.0'), row(race_no='2',win='120.1'), row(race_no='3',going='稍重',win='119.0'), row(race_no='4',going='稍重',win='119.1')])
        group = data['groups'][0]
        self.assertEqual(group['going']['良']['winning_seconds']['seconds'], D('120.05'))
        self.assertEqual(group['going']['稍重']['winning_seconds']['delta_vs_good'], D('-1'))
        obs = compare(group,'稍重',winning_seconds='121.0')['winning_seconds']
        self.assertEqual(obs['vs_good'], D('.95'))
        self.assertEqual(obs['vs_same_going'], D('1.95'))
    def test_missing_metrics_and_small_samples(self):
        data = calc([row(), row(race_no='2',finish=''), row(race_no='3',going='重')])
        group = data['groups'][0]
        self.assertIsNone(group['going']['良']['race_last3f_seconds']['seconds'])
        self.assertIsNone(group['going']['重']['winning_seconds']['delta_vs_good'])
        result = compare(group, '重', winning_seconds='121.0')
        self.assertEqual(result['winning_seconds']['vs_good'], D('1.0'))
        self.assertIsNone(result['winning_seconds']['vs_same_going'])
    def test_no_good_reference(self):
        group = calc([row(going='重')], min_races=1)['groups'][0]
        result = compare(group,'重',winning_seconds='121.0')['winning_seconds']
        self.assertIsNone(result['vs_good'])
        self.assertEqual(result['vs_same_going'], D('1.0'))
    def test_source_gate(self):
        rows = [row(verified='no'), row(race_no='2',source_url='https://www.jra.go.jp.evil.example/data'), row(race_no='3',source_url='https://www.keiba.go.jp/example')]
        data = calc(rows)
        self.assertEqual(data['groups'], [])
        self.assertEqual(data['audit']['unverified_or_source'], 3)
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError): calc([row(),row()])
    def test_bad_numbers_rejected(self):
        for value in ('NaN','Infinity','-1','120.011','1:59.0'):
            with self.assertRaises(ValueError): calc([row(win=value)])
    def test_floor_required(self):
        with self.assertRaises(ValueError): calc([row()], min_races=0)


if __name__ == '__main__': unittest.main()
