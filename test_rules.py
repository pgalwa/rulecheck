import unittest
import app
import broken
import rules
from rulecheck import check


class Tests(unittest.TestCase):
    def test_examples(self):
        for rule, domains in rules.contracts.items():
            name = rule.__name__
            self.assertEqual(check(rule, getattr(app, name), domains)['status'], 'PASS')
            failure = check(rule, getattr(broken, name), domains)
            self.assertEqual(failure['status'], 'FAIL')
            self.assertEqual(failure['inputs'], {
                'spend': dict(balance=0, amount=-1),
                'can_edit': dict(owner=0, actor=0, admin=True, locked=True),
            }[name])

    def test_empty(self):
        with self.assertRaises(ValueError):
            check(lambda x, result: True, abs, dict(x=[]))

    def test_exception(self):
        self.assertIn('error', check(lambda x, result: True, lambda x: 1/x, dict(x=[0])))

    def test_missing_verdict(self):
        with self.assertRaises(TypeError):
            check(lambda x, result: None, lambda x: x, dict(x=[0]))
