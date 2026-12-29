# Rulecheck

An experimental language for executable business workflows. Write a .rule file, run a sequence of events, or check every reachable configuration against independent business rules. Python 3.9+ hosts the interpreter. No packages, model calls or credentials required.

## Try it

Run from the repository root.

~~~sh
python3 flow.py expenses.rule
python3 flow.py expenses.rule submit:alice approve:bob pay:cara
python3 flow.py unsafe.rule
python3 flow.py review.rule
python3 -m unittest
~~~

The expense example has 15 reachable configurations and 17 allowed transitions. The second command replays one valid payment. The third intentionally exits 1. In unsafe.rule, Alice can submit her own expense and then approve it. The checker returns both events and the resulting field values. The publication example includes review cycles and invalidates prior approval when the writer amends a draft.

## Reading a workflow

~~~rule
workflow Expense:
    actors alice, bob, cara
    role manager = alice, bob
    role finance = cara
    start Draft
    finish Paid, Rejected

    rule separate_duties: approver == none or approver != requester
    rule approved_first: state != Paid or approver in manager

    state Draft:
        on submit:
            requester = actor
            goto Pending

    state Pending:
        on approve by manager:
            require actor != requester
            approver = actor
            goto Approved

        on reject by manager:
            goto Rejected

    state Approved:
        on pay by finance:
            goto Paid
~~~

**require** controls whether an event can happen. **rule** states what must hold after every step, including the initial configuration. Keeping those separate lets you detect a missing guard or a new path that bypasses it.

## Language reference

- Use four spaces per level. A # starts a comment. Names are case sensitive. Give each role, actor, field and state a distinct simple identifier.
- Declare one workflow, a finite actor list, one start state, at least one terminal state and one or more named rules. Terminal states have no body.
- Each state can handle each event once. Without a by clause, any declared actor may issue that event. All require clauses must pass. Missing events and failed guards deny the request without changing state.
- Assignments introduce identity fields initialized to none. Assign an actor name, actor (the caller), another field or none. All right sides and guards read the pre-event snapshot. Updates are simultaneous. End each handler with goto.
- Conditions support ==, !=, in and not in (role membership), and, or, not and parentheses. Use state for the current state. Only guards and assignments can reference actor. No host code, calls or imports.
- Replay uses event:actor pairs. OK means the trace was accepted so far. Inspect its final state for completion. Pass no events for full graph checking.

## What the checker establishes

Breadth-first search visits each reachable combination of state and field values once. A failed invariant yields a shortest trace. Reverse search checks whether every reachable configuration has some path to a finish. Unreachable states and handlers that can never fire also fail verification. With cycles, an exit may exist even if someone can keep looping forever.

The 50,000 configuration cutoff returns INCOMPLETE. Exit 0 means PASS or accepted replay, 1 means failure, denial or incomplete exploration, and 2 means invalid input.

The model assumes atomic events and the declared identities. It cannot authenticate callers, verify external Python or TypeScript code, or establish that a payment actually happened. This prototype models identities, roles and lifecycle states. Amounts, time and external side effects are outside the language.

## Working with Codex

> Copy unsafe.rule to candidate.rule. Run python3 flow.py candidate.rule. Explain the counterexample. Fix only the handler, preserving all rules, actors, roles and allowed business outcomes. Recheck and replay both self-approval and independent approval.

Review rules and role membership yourself. The agent instructions guide edits without enforcing a security boundary.

The original Python function checker is still available. See [the legacy guide](LEGACY.md).
