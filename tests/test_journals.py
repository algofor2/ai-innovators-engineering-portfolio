import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from common import ROOT, read
from generate_journals import day_markdown, git_stats, validate_daily, reporting_period, period_dates, reporting_day_markdown


class JournalTests(unittest.TestCase):
    def test_dated_evidence_and_source_paths(self):
        self.assertTrue(validate_daily(read('evidence/daily-reports.json')))
        stats = git_stats('3bd6e07525118083f0b5f864ba4c29cb3460dc3d')
        self.assertEqual(stats['files'], 46)

    def test_rejects_fabricated_date_and_duplicate(self):
        data = copy.deepcopy(read('evidence/daily-reports.json'))
        data['reports'][0]['date'] = '2026-05-05'
        with self.assertRaises(ValueError): validate_daily(data)
        data = copy.deepcopy(read('evidence/daily-reports.json'))
        data['reports'].append(copy.deepcopy(data['reports'][0]))
        with self.assertRaises(ValueError): validate_daily(data)

    def test_rejects_missing_source_and_missing_impact(self):
        data = copy.deepcopy(read('evidence/daily-reports.json'))
        data['reports'][0]['tasks'][0]['files'] = ['nonexistent.py']
        with self.assertRaises(ValueError): validate_daily(data)
        data['reports'][0]['tasks'][0]['files'] = ['smartscale/main.py']
        data['reports'][0]['tasks'][0]['impact'] = ''
        with self.assertRaises(ValueError): validate_daily(data)

    def test_reports_preserve_limits_and_separate_execution_date(self):
        data = read('evidence/daily-reports.json')
        page = day_markdown(data['reports'][0], data['written_at'])
        self.assertIn('2026-10-21', page)
        self.assertIn('2026-06-22', page)
        self.assertIn('production', page.lower())
        self.assertNotIn('| Application tests |', page)
        self.assertIn('## Evidence references', page)
        self.assertIn('Demonstrable effect', page)
        self.assertIn('Limitations', page)

    def test_reporting_window_is_exactly_thirty_days(self):
        days = period_dates(reporting_period())
        self.assertEqual(len(days), 30)
        self.assertEqual(days[0], '2026-06-29')
        self.assertEqual(days[-1], '2026-07-28')
        self.assertNotIn('2026-07-30', days)

    def test_all_slots_have_distinct_editorial_agendas(self):
        days = period_dates(reporting_period())
        agenda = read('evidence/review-agenda.json')['days']
        self.assertEqual([item['date'] for item in agenda], days)
        self.assertEqual(len(set(item['title'] for item in agenda)), 30)
        self.assertFalse(set(days) & {record['date'] for record in read('evidence/daily-reports.json')['reports']})

    def test_missing_day_does_not_become_a_completed_activity(self):
        data = read('evidence/daily-reports.json')
        agenda = read('evidence/review-agenda.json')['days']
        days = period_dates(reporting_period())
        page = reporting_day_markdown(agenda[0], 0, days, data)
        self.assertIn('Awaiting dated activity evidence', page)
        self.assertIn('not a claim that this work was performed', page)
        self.assertIn('## Validation agenda', page)
        self.assertIn('No day-specific performance', page)
        self.assertNotIn('## Implementation and demonstrable effect', page)

    def test_payload_and_navigation_use_the_selected_window(self):
        payload = read('docs/assets/daily-reports.json')
        self.assertEqual(len(payload['reports']), 30)
        self.assertEqual(payload['reports'][0]['day'], 1)
        self.assertEqual(payload['reports'][-1]['day'], 30)
        self.assertTrue(all(record['kind'] == 'evidence-pending' for record in payload['reports']))
        for day in period_dates(reporting_period()):
            self.assertTrue((ROOT / f'docs/days/{day}.md').is_file())
        final_week = (ROOT / 'docs/weeks/week-05.md').read_text()
        self.assertIn('2026-07-27', final_week)
        self.assertIn('2026-07-28', final_week)


if __name__ == '__main__': unittest.main()
