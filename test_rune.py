from pathlib import Path
import unittest
from rune import Saga, Workflow

def load(name):
    return Path(__file__).with_name(name).read_text()


class RuneTests(unittest.TestCase):
    def test_equivalence(self):
        for name in ('expenses', 'review', 'unsafe'):
            old = Workflow(load(name + '.rule'))
            new = Saga(load(name + '.rune'))
            self.assertEqual(new.verify(), old.verify())

    def test_ward(self):
        saga = Saga(load('expenses.rune'))
        self.assertEqual(saga.run(['submit:alice', 'approve:alice'])['status'], 'DENIED')
        trace = saga.run(['submit:alice', 'approve:bob', 'pay:cara'])
        self.assertEqual(trace['history'][-1]['state'], 'Paid')

    def test_implication(self):
        text = load('expenses.rune').replace('become Pending', 'become Paid')
        self.assertEqual(Saga(text).verify()['reason'], 'approved_first')

    def test_missing_body(self):
        with self.assertRaises(ValueError):
            Saga(load('expenses.rune') + '    oath empty:\n')
