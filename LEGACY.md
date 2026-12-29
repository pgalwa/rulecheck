# Rulecheck

Give Codex a business rule and a finite set of inputs. Run the actual Python function on every combination and return the first counterexample per rule as JSON. No model or API key participates in the verdict.

## Try it

Run from the repository root with Python 3.9+ and no dependencies.

```sh
python3 rulecheck.py
python3 rulecheck.py broken
python3 -m unittest
```

The first command checks 10,403 charges and 36 permission decisions. The second intentionally exits 1. A charge of -1 creates a credit, and an admin can edit a locked record. Exit 0 means every declared case passed. Exit 2 indicates a setup or contract error.

## Write a rule

In rules.py, write a predicate with the same name and keyword inputs as the target function, plus result. Return a strict boolean. Register the predicate with its input domains.

```python
def can_edit(owner, actor, admin, locked, result):
    if locked:
        return result is False
    return result is (admin or owner == actor)

contracts = {
    can_edit: dict(owner=range(3), actor=range(3),
                   admin=(False, True), locked=(False, True)),
}
```

Use ranges, lists or tuples of integers, strings, booleans or None. Python ranges exclude the upper endpoint. Each rule has a 10 million case limit. Use a thin adapter for existing functions with a different signature.

Run **python3 rulecheck.py my_module --rules my_rules** using importable module names. For a state transition, pass the old state and event as inputs and return the new state. This checks one transition at a time.

## Use with Codex

Open this repo in Codex and try this prompt.

> Copy broken.py to candidate.py. Run python3 rulecheck.py candidate and show the failing inputs. Fix only candidate.py. Run the same command again and report the checked domains.

The regression suite expects broken.py to keep failing. Review contracts and bounds separately from implementation changes. For an independent gate, run a trusted copy of the checker and rules outside the agent's writable checkout.

## What a pass covers

Only the declared input combinations and predicates, assuming pure deterministic synchronous functions. A passing rule can still omit a business requirement. The checker executes ordinary Python in process. Only run trusted modules. It cannot isolate malicious code, detect arbitrary side effects, ensure termination, verify concurrent writes or prove correctness for unbounded inputs.
