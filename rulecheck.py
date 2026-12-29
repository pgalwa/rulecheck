"""Exhaustive checks for pure Python functions over small finite domains."""
import argparse
import importlib
import inspect
import itertools
import json
import math
import sys


def check(rule, fn, domains):
    name = rule.__name__
    if not domains or 'result' in domains:
        raise ValueError('Declare inputs and reserve result for the return value')
    if set(inspect.signature(rule).parameters) != set(domains) | {'result'}:
        raise ValueError(f'{name} must declare all inputs and result')
    for key, values in domains.items():
        if type(values) not in (range, tuple, list) or not values:
            raise ValueError(f'{key} needs a nonempty finite domain')
    total = math.prod(map(len, domains.values()))
    if total > 10_000_000:
        raise ValueError('Domain exceeds 10 million cases')
    for values in domains.values():
        if not isinstance(values, range) and any(
            type(x) not in (int, bool, str, type(None)) for x in values
        ):
            raise ValueError('Use integers, booleans, strings or None')
    for i, row in enumerate(itertools.product(*domains.values()), 1):
        inputs = dict(zip(domains, row))
        failure = dict(name=name, status='FAIL', inputs=inputs, checked=i, total=total)
        try:
            result = fn(**inputs)
            if inspect.isawaitable(result) or inspect.isgenerator(result):
                raise TypeError('Expected synchronous return value')
        except Exception as exc:
            return dict(failure, error=repr(exc))
        verdict = rule(**inputs, result=result)
        if type(verdict) is not bool:
            raise TypeError(f'{name} contract must return True or False')
        if not verdict:
            return dict(failure, result=repr(result))
    return dict(name=name, status='PASS', checked=total, total=total)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module', nargs='?', default='app')
    parser.add_argument('--rules', default='rules')
    args = parser.parse_args()
    contracts = importlib.import_module(args.rules).contracts
    if not contracts:
        raise ValueError('No contracts')
    app = importlib.import_module(args.module)
    failed = False
    for rule, domains in contracts.items():
        report = check(rule, getattr(app, rule.__name__), domains)
        print(json.dumps(report, sort_keys=True))
        failed |= report['status'] != 'PASS'
    return int(failed)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(f'ERROR {exc!r}', file=sys.stderr)
        sys.exit(2)
