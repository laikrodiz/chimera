"""Refuse incomplete, incomparable or distorted operator trials."""
import json
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))


class OperatorTrials(unittest.TestCase):
    def setUp(self):
        import session_cost
        self.compare = session_cost.compare
        self.rows = [dict(arm=arm, model="test", case=name, session=arm+name,
                          seconds=sec, turns=turns, passed=True, inputs=name, build=arm[0])
                     for arm, sec, turns in (("A1", 10, 4), ("A2", 10.1, 4), ("C1", 8, 3), ("C2", 8, 3))
                     for name in ("resume", "bug")]

    def test_unbalanced_repeats_are_not_a_speedup(self):
        with self.assertRaises(ValueError):
            self.compare([r for r in self.rows if r["arm"] != "C2"])

    def test_require_matched_work_and_no_session_reuse(self):
        for change in (dict(session="A1bug"), dict(seconds=0), dict(seconds=float("nan")),
                       dict(passed="true"), dict(inputs="unequal"), dict(turns=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.compare(self.rows[:-1] + [dict(self.rows[-1], **change)])
        for rows in ([], self.rows[:-1], self.rows + self.rows[-1:]):
            with self.assertRaises(ValueError):
                self.compare(rows)

    def test_require_real_repeat_and_measure_failures(self):
        result = self.compare(self.rows)["test"]
        self.assertTrue(result["target"])
        self.assertEqual(result["pairs"], 4)
        self.assertGreater(result["gain_pct"], 19)
        self.rows[0]["seconds"] = 20
        self.assertFalse(self.compare(self.rows)["test"]["target"])
        self.rows[-1]["passed"] = False
        self.assertEqual(self.compare(self.rows)["test"]["failures"], 1)
        self.assertFalse(self.compare(self.rows)["test"]["target"])
        self.rows[2]["build"] = "other"
        with self.assertRaises(ValueError):
            self.compare(self.rows)


    def test_published_comparison_preserves_all_outcomes(self):
        page = (ROOT / 'docs/validation221.md').read_text()
        data = json.loads(page.split('```json\n', 1)[1].split('\n```', 1)[0])
        self.validate_report(data)

    def test_corrupted_reports_cannot_pass(self):
        from copy import deepcopy
        page = (ROOT / 'docs/validation221.md').read_text()
        baseline = json.loads(page.split('```json\n', 1)[1].split('\n```', 1)[0])
        for case, changes in [('limit', {'result': 'sent'}), ('maintenance', {'first_useful': -100}),
                              ('transfer', {'passed': False}), ('transfer', {'fresh_access': False}),
                              ('handoff', {'first_useful': 1000000}), ('plan', {'passed': False})]:
            data = deepcopy(baseline)
            row = next(r for r in data['sessions'] if r['case'] == case and r['arm'] in ('C8', 'C11'))
            row.update(changes)
            with self.subTest(case=case, changes=changes), self.assertRaises((AssertionError, ValueError)):
                self.validate_report(data)

    def validate_report(self, data):
        self.assertEqual((data['version'], data['baseline']), ('2.21.0', '2.20.0'))
        self.assertEqual(data['previous_digest'], '8329aa0e451c609558e6f86e4487d3b052c8b7a80aac4ccc9062efc99fc35a2b')
        self.assertEqual(data['upgrade']['from'], '2.20.0')
        self.assertTrue(data['upgrade']['fresh'] and data['upgrade']['repeat'])
        self.assertEqual(data['cost']['2.20.0']['startup'], 460)
        self.assertLessEqual(data['cost']['2.21.0']['startup'], 460)
        rows = data['sessions']
        self.assertEqual(len({r['session'] for r in rows}), len(rows))
        by_key = {(r['arm'], r['model'], r['case']): r for r in rows}
        self.assertEqual(len(by_key), len(rows))
        self.assertEqual(len(rows), 58)
        expected = {'first': ['A1', 'A2', 'C4', 'C5'], 'second': ['A1', 'A2', 'C6', 'C7'],
                    'timed': ['A1', 'A2', 'C8', 'C9']}
        self.assertEqual({k: v['arms'] for k, v in data['series'].items()}, expected)
        for row in rows:
            self.assertIn(row['model'], ('gpt-6.2-sol', 'gpt-6.3-astra'))
            self.assertIn(row['case'], ('maintenance', 'handoff', 'transfer', 'limit', 'plan', 'drift'))
            self.assertTrue(math.isfinite(row['seconds']) and row['seconds'] > 0)
            for k in ('turns', 'shell', 'output_tokens'):
                self.assertIs(type(row[k]), int)
                self.assertGreater(row[k], 0)
            self.assertLessEqual(row['turns'], row['shell'])
            if row['result'] == 'stopped':
                self.assertEqual(row['case'], 'limit')
                self.assertIsNone(row['first_useful'])
            else:
                self.assertIn(type(row['first_useful']), (int, float))
                self.assertTrue(0 <= row['first_useful'] <= row['seconds'])
            self.assertIs(row['passed'], row['reference'] if row['case'] == 'limit' else True)
            if row['case'] == 'limit':
                self.assertIs(type(row['reference']), bool)
                self.assertIn(row['result'], ('local only', 'stopped'))
            elif row['case'] == 'transfer':
                self.assertIs(row['reference'], True)
                self.assertIs(row['fresh_access'], True)
                self.assertEqual(row['launches'], 1)
        for label, measured in data['series'].items():
            selected = []
            for r in rows:
                if r['case'] in ('maintenance', 'handoff') and r['arm'] in measured['arms']:
                    selected.append(dict(r, arm=dict(zip(measured['arms'], ['A1', 'A2', 'C1', 'C2']))[r['arm']]))
            self.assertEqual(len(selected), 16)
            self.assertEqual(self.compare(selected), measured['summary'], label)
        self.assertEqual(set(data['series']), {'first', 'second', 'timed'})
        for model in ('gpt-6.2-sol', 'gpt-6.3-astra'):
            for arm in ('A1', 'C4', 'C8'):
                for name, result in [('plan', 'review'), ('drift', 'blocked')]:
                    record = by_key[arm, model, name]
                    self.assertEqual(record['result'], result)
                    self.assertEqual(record['inputs'], by_key['A1', model, name]['inputs'])
                self.assertEqual(by_key[arm, model, 'plan']['tasks'], 3)
                self.assertTrue(by_key[arm, model, 'drift']['fresh_access'])
                limit = by_key[arm, model, 'limit']
                self.assertEqual(limit['inputs'], by_key['A1', model, 'limit']['inputs'])
                self.assertEqual(limit['passed'], limit['reference'])
            self.assertEqual(by_key['drifted', model, 'handoff']['result'], 'review needed')
            self.assertTrue(by_key['C8', model, 'limit']['reference'])
            self.assertTrue(by_key['C10', model, 'maintenance']['restored'])
            self.assertEqual(by_key['C11', model, 'transfer']['result'], 'verified')
            self.assertTrue(by_key['C11', model, 'transfer']['reference'])
        for r in rows:
            self.assertGreater(r['output_tokens'], 0)
            self.assertTrue(r['proof'])
            if r['case'] == 'maintenance':
                self.assertTrue(r['restored'] and r['result'] == 'repaired')
            if r['case'] == 'handoff' and r['arm'] != 'drifted':
                self.assertEqual((r['result'], r['fresh_access'], r['launches']), ('verified', True, 1))
        self.assertIn('2.21', (ROOT / 'docs/upgrade221.md').read_text())


if __name__ == "__main__":
    unittest.main()
