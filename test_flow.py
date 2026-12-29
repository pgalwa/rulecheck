from pathlib import Path
import unittest
from flow import Workflow

source = Path(__file__).with_name('expenses.rule').read_text()


class WorkflowTests(unittest.TestCase):
    def test_graph(self):
        flow = Workflow(source)
        self.assertEqual(flow.verify(), dict(status='PASS', configurations=15, transitions=17))
        self.assertEqual(flow.run(['submit:alice','approve:bob','pay:cara'])['history'][-1]['state'], 'Paid')

    def test_failures(self):
        for steps in ('submit:alice approve:alice', 'submit:bob approve:cara',
                      'submit:bob approve:alice pay:bob', 'pay:cara',
                      'submit:unknown', 'submit:bob reject:alice approve:alice'):
            self.assertEqual(Workflow(source).run(steps.split())['status'], 'DENIED')

    def test_minimal_trace(self):
        flow = Workflow(Path(__file__).with_name('unsafe.rule').read_text())
        self.assertEqual(flow.verify()['trace'], ['submit:alice', 'approve:alice'])

    def test_loop_with_exit(self):
        loop = source.replace('on reject by manager:', 'on revise:\n            goto Draft\n        on reject by manager:')
        self.assertEqual(Workflow(loop).verify()['status'], 'PASS')

    def test_trapped_cycle(self):
        flow = Workflow(source.replace('goto Paid', 'goto Approved'))
        self.assertEqual(flow.verify()['reason'], 'no path to finish')

    def test_unreachable(self):
        self.assertEqual(Workflow(source.replace('Paid, Rejected','Paid, Rejected, Void')).verify()['unreachable_states'], ['Void'])

    def test_dead_event(self):
        flow = Workflow(source.replace('actor != requester','actor != actor'))
        self.assertIn(('Pending','approve'), flow.verify()['disabled_events'])

    def test_invalid(self):
        for edit in ('goto Missing', 'goto', 'require foo()', 'require actor == typo',
                     'require actor.name == alice', 'require actor == alice == bob'):
            with self.assertRaises(ValueError):
                Workflow(source.replace('goto Paid', edit + '\n            goto Paid'))
        with self.assertRaises(ValueError):
            Workflow(source.replace('goto Paid','goto Missing'))

    def test_limit(self):
        self.assertEqual(Workflow(source).verify(2)['status'], 'INCOMPLETE')

    def test_amendment_resets_approval(self):
        text = Path(__file__).with_name('review.rule').read_text()
        self.assertEqual(Workflow(text).verify()['status'], 'PASS')
        stale = Workflow(text.replace('reviewer = none', ''))
        self.assertEqual(stale.verify()['trace'], ['submit:writer','sign_off:editor','amend:writer'])
