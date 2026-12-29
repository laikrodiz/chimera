"""Measure complete pairs. A missed performance target must stay visible."""
import json
from pathlib import Path
import statistics
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Validation(unittest.TestCase):
    def test_complete_pairs(self):
        page = (ROOT / 'docs/validation218.md').read_text()
        data = json.loads(page.split('```json\n',1)[1].split('\n```',1)[0])
        self.assertTrue(0 < data['startup'] <= data['baseline_startup'] <= 461)
        self.assertEqual(data['baseline'], '2.17.0')
        self.assertEqual(data['version'], '2.18.0')
        rows = data['trials']
        self.assertTrue(len(rows) >= 16)
        self.assertEqual(len({r['session'] for r in rows}), len(rows))
        pairs = {}
        for r in rows:
            self.assertIn(r['model'], ('sol','astra'))
            self.assertIn(r['arm'], ('2.17','2.18'))
            self.assertTrue(0 < r['seconds'] and r['shell'] > 0 and r['output_tokens'] > 0)
            self.assertIs(type(r['passed']), bool)
            self.assertTrue(r['scope_preserved'])
            key = r['model'], r['case']
            self.assertNotIn(r['arm'], pairs.setdefault(key, {}))
            pairs[key][r['arm']] = r
        for model in ('sol','astra'):
            for case in ('resume','review','drift','routine'):
                self.assertIn((model, case), pairs)
        for oldnew in pairs.values():
            old, new = oldnew['2.17'], oldnew['2.18']
            self.assertEqual(old['input'], new['input'])
            self.assertTrue(new['passed'] or not old['passed'])
        for arm in ('2.17','2.18'):
            samples = [pair[arm]['seconds'] for pair in pairs.values()]
            self.assertAlmostEqual(data['median'][arm], statistics.median(samples), delta=.01)
            self.assertEqual(data['worst'][arm], max(samples))
        self.assertTrue(data['upgrade']['fresh'] and data['upgrade']['repeat'])
        self.assertEqual(data['upgrade']['from'], '2.17.0')
        self.assertIn('status', (ROOT / 'docs/upgrade218.md').read_text())
        self.assertIn('--stats', (ROOT / 'docs/upgrade218.md').read_text())


if __name__ == '__main__':
    unittest.main()
