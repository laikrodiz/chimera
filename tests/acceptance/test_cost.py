"""Review costs describe work. They must never authorize work."""
import json
from pathlib import Path
import sys
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_v2110  # noqa: E402


class ReviewCost(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)

    def test_selected_commands_only_no_guessed_duration(self):
        g = self.g
        g.software()
        checks = yaml.safe_load((g.root / 'chimera.yml').read_text())['checks']
        checks['verify-a']['reusable'] = False
        checks['unused'] = dict(command=['unrelated'], reusable=False)
        g.change('chimera.yml', checks=checks, always=['verify-a'])
        g.focus('--review')
        self.assertEqual(g.inspect('plan')['check_cost'], {'fresh_commands': 1})
        self.assertEqual(g.calls(), 0)

    def test_exact_time_and_no_history_authority(self):
        g = self.g
        g.setup_check(reviewed=True, reusable=False, extra="print('NO_RAW_OUTPUT')")
        g.cli('finish', 'T-A', ok=False)
        history = g.report.with_name('activity.json')
        event = json.loads(history.read_text())['events'][-1]
        info = g.inspect('result')
        cost = info['check_cost']
        self.assertEqual(cost['last_finish_ms'], event['ms'])
        self.assertEqual(cost['slowest_fresh'], ['verify-a', event['checks'][0]['ms']])
        self.assertNotIn('NO_RAW_OUTPUT', str(cost))
        self.assertNotIn('repeat', cost)
        history.write_text('broken')
        after = g.inspect('result')
        self.assertEqual(after['revision'], info['revision'])
        self.assertEqual(after['check_cost'], {'fresh_commands': 1})
        g.cli('finish', 'T-A', ok=False)
        self.assertEqual(g.calls(), 1)
        g.witness("from pathlib import Path\nassert 'value=1' in Path('src/a.py').read_text()")
        g.decide('result', who='Bob')
        self.assertIn('REQUEST VERIFIED', g.cli('finish', 'T-A'))
        self.assertEqual(g.calls(), 2)

    def test_mixed_check_costs_do_not_change_attempts(self):
        g = self.g
        g.setup_check(reviewed=True, also={'network': dict(command=[sys.executable, '-c', 'print(42)'],
                                                         reusable=False)})
        g.cli('finish', 'T-A', ok=False)
        cost = g.inspect('result')['check_cost']
        self.assertEqual(cost['fresh_commands'], 1)
        self.assertEqual(cost['slowest_fresh'][0], 'network')
        g.witness("from pathlib import Path\nassert 'value=1' in Path('src/a.py').read_text()")
        g.decide('result', who='Bob')
        g.cli('finish', 'T-A')
        self.assertEqual(g.calls(), 1)
        stats = json.loads(g.cli('status', 'T-A', '--stats'))
        self.assertEqual(stats['events'][-1]['checks'][0]['attempts'] +
                         stats['events'][-1]['checks'][1]['attempts'], 1)

    def test_repeat_means_an_actual_second_launch_on_matching_files(self):
        g = self.g
        g.setup_check(reviewed=True, reusable=False)
        g.cli('finish', 'T-A', ok=False)
        g.cli('finish', 'T-A', ok=False)
        before = g.inspect('result')
        self.assertNotIn('repeat', before['check_cost'])
        g.cli('finish', 'T-A', '--reassess', 'Observe again', ok=False)
        now = g.inspect('result')
        self.assertEqual(now['revision'], before['revision'])
        self.assertEqual(now['check_cost']['repeat'], 'verify-a')
        self.assertEqual(g.calls(), 2)
        g.put('src/a.py', 'value=2')
        g.cli('finish', 'T-A', ok=False)
        cost = g.inspect('result')['check_cost']
        self.assertNotIn('repeat', cost)
        self.assertEqual(cost['after_edit'], 'verify-a')

    def test_collection_does_not_double_count_the_staging_copy(self):
        g = self.g
        g.software()
        g.put('tests/verify-a.py', g.script + "assert Path('src/a.py').read_text() == '1'\n")
        checks = yaml.safe_load((g.root / 'chimera.yml').read_text())['checks']
        checks['verify-a']['reusable'] = False
        g.change('chimera.yml', checks=checks)
        g.focus('--review')
        g.decide('plan')
        folder = Path(json.loads(g.cli('wave', '--prepare', 'T-A').splitlines()[0])['T-A']['root'])
        g.put(folder / 'src/a.py', '1')
        g.cli('collect', 'T-A', ok=False)
        cost = g.inspect('result')['check_cost']
        self.assertEqual(cost['slowest_fresh'][0], 'verify-a')
        self.assertNotIn('repeat', cost)
        self.assertNotIn('after_edit', cost)


    def test_no_fresh_command_adds_no_cost_block(self):
        g = self.g
        g.setup_check(reviewed=True)
        g.cli('finish', 'T-A', ok=False)
        self.assertNotIn('check_cost', g.inspect('result'))


if __name__ == '__main__':
    unittest.main()
