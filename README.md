# Rune

Rune is a keyboard-friendly language for verifiable business workflows. A saga describes the process. An oath must hold in every reachable configuration. A ward decides whether an event may proceed. Use become to change state.

## Try it

Run from the repository root with Python 3.9+ and no dependencies.

~~~sh
./rune check expenses.rune
./rune run expenses.rune submit:alice approve:bob pay:cara
./rune trace expenses.rune submit:alice approve:alice
./rune check unsafe.rune
./rune check review.rune --json
python3 -m unittest
~~~

Run prints the final snapshot. Trace includes the full history. The third command denies self-approval. The fourth checks a deliberately broken saga and finds the shortest violating trace, submit:alice followed by approve:alice.

## Expense approval

~~~rune
saga Expense:
    actors alice, bob, cara
    role manager = alice, bob
    role finance = cara
    start Draft
    finish Paid, Rejected

    oath separate_duties:
        approver is none or approver != requester
    oath approved_first:
        state == Paid implies approver in manager

    state Draft:
        on submit:
            requester = actor
            become Pending

    state Pending:
        on approve by manager:
            ward actor != requester
            approver = actor
            become Approved

        on reject by manager:
            become Rejected

    state Approved:
        on pay by finance:
            become Paid
~~~

## Language reference

Write a named oath on one line or put its condition on the next line, indented by four additional spaces. Use is none or is not none for missing identities. A single top-level A implies B means (not A) or B. Existing .rule programs still run with flow.py.

- Use four spaces per level. A # starts a comment. Names are case sensitive. Give each role, actor, field and state a distinct simple identifier.
- Declare one workflow, a finite actor list, one start state, at least one terminal state and one or more named rules. Terminal states have no body.
- Each state can handle each event once. Without a by clause, any declared actor may issue that event. All ward clauses must pass. Missing events and failed guards deny the request without changing state.
- Assignments introduce identity fields initialized to none. Assign an actor name, actor (the caller), another field or none. All right sides and guards read the pre-event snapshot. Updates are simultaneous. End each handler with become.
- Conditions support ==, !=, in and not in (role membership), and, or, not and parentheses. Use state for the current state. Only guards and assignments can reference actor. No host code, calls or imports.
- Replay uses event:actor pairs. OK means the trace was accepted so far. Inspect its final state for completion. Use check for full graph exploration.

## What the checker establishes

Breadth-first search visits each reachable combination of state and field values once. A failed invariant yields a shortest trace. Reverse search checks whether every reachable configuration has some path to a finish. Unreachable states and handlers that can never fire also fail verification. With cycles, an exit may exist even if someone can keep looping forever.

The 50,000 configuration cutoff returns INCOMPLETE. Exit 0 means PASS or accepted replay, 1 means failure, denial or incomplete exploration, and 2 means invalid input.

The model assumes atomic events and the declared identities. It cannot authenticate callers, verify external Python or TypeScript code, or establish that a payment actually happened. This prototype models identities, roles and lifecycle states. Amounts, time and external side effects are outside the language.

## Working with Codex

> Copy unsafe.rune to candidate.rune. Run ./rune check candidate.rune. Explain the counterexample. Fix only the handler, preserving all rules, actors, roles and allowed business outcomes. Recheck and replay both self-approval and independent approval.

Review rules and role membership yourself. The agent instructions guide edits without enforcing a security boundary.

The original Python function checker is still available. See [the legacy guide](LEGACY.md).
