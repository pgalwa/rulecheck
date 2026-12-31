from pathlib import Path
import unittest
from rune import Saga

source = Path(__file__).with_name('subscription.rune').read_text()
trial = ['day:clock'] * 14
fail = 'payment_failed:provider'
pay = 'payment_succeeded:provider'
end = 'period_end:clock'


class SubscriptionTests(unittest.TestCase):
    def setUp(self):
        self.saga = Saga(source)

    def last(self, steps):
        report = self.saga.run(steps)
        self.assertEqual(report['status'], 'OK')
        return report['history'][-1]

    def test_trial(self):
        self.assertEqual(self.last(trial[:-1])['state'], 'Trial')
        self.assertEqual(self.last(trial)['state'], 'Collecting')
        for steps in ([pay], ['day:customer'], trial + ['payment_succeeded:customer']):
            self.assertEqual(self.saga.run(steps)['status'], 'DENIED')

    def test_retry(self):
        self.assertEqual(self.last(trial + [fail]*3)['retries_left'], 1)
        self.assertEqual(self.last(trial + [fail]*4)['state'], 'Suspended')
        self.assertEqual(self.last(trial + [fail]*3 + [pay])['state'], 'Active')

    def test_deadline(self):
        steps = trial + [fail] + trial[:6] + [fail]
        self.assertEqual(self.last(steps)['elapsed_days'], 6)
        self.assertEqual(self.last(steps + ['day:clock'])['state'], 'Suspended')

    def test_period(self):
        steps = trial + [pay, end, pay]
        self.assertEqual(self.last(steps)['counts']['no_double_charge'], 1)
        self.assertEqual(self.last(steps)['emitted'], 'charge')
        steps += ['cancel:customer']
        self.assertEqual(self.last(steps)['state'], 'Ending')
        self.assertEqual(self.last(steps + [end])['state'], 'Cancelled')

    def test_double_charge(self):
        bad = Saga(source.replace('become Active', 'become Collecting'))
        report = bad.build()
        self.assertEqual(report['reason'], 'no_double_charge')
        self.assertEqual(report['trace'], trial + [pay, pay])
        self.assertNotIn('nodes', report)

    def test_build(self):
        graph = self.saga.build()
        self.assertEqual(len(graph['nodes']), 40)
        self.assertEqual(len(graph['edges']), 118)
        self.assertEqual(self.saga.build(2), {'status':'INCOMPLETE', 'limit':2})

    def test_invalid(self):
        for text in ('0 days', '1.5 days', 'many days'):
            with self.assertRaises(ValueError):
                Saga(source.replace('14 days', text))
        with self.assertRaises(ValueError):
            Saga(source.replace('per period_end', 'per unknown'))

    def test_build_cli_rejects_broken_oath(self):
        import subprocess
        import sys
        folder = Path(__file__).resolve().parent
        result = subprocess.run([sys.executable, 'rune.py', 'build', 'unsafe.rune'],
                                cwd=folder, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '')
        self.assertIn('separate_duties', result.stderr)
