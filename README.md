# Rune

Rune is an experimental programming language for business workflows. Describe who can do what, how each action changes the workflow, and which rules must always hold. Rune explores every reachable combination of state and field values and shows the shortest sequence of actions that breaks a rule.

**Can a manager approve their own expense?** Alice is a manager, so a role check alone would let her do it. Rune lets you express the company policy separately from the code that enforces it.

~~~rune
    oath separate_duties:
        approver is none or approver != requester
~~~

## Find a bug in two commands

From the repository root, use Python 3.9 or later. No third-party packages or API keys are required. On systems without an executable launcher, replace `./rune` with `python3 rune.py`.

Start with [the broken expense workflow](unsafe.rune).

~~~sh
./rune check unsafe.rune
~~~

~~~text
Oath broken: separate_duties
Shortest trace: submit:alice -> approve:alice
{"state": "Approved", "approver": "alice", "requester": "alice"}
~~~

This command intentionally exits with code 1. The [corrected workflow](expenses.rune) adds one line to the approval handler, `ward actor != requester`. Check it against the same oath.

~~~sh
./rune check expenses.rune
~~~

~~~text
Expense: 15 configurations, 17 transitions
All oaths fulfilled.
~~~

## Read a saga

A **saga** describes one workflow. A **ward** can block an event before it changes anything. An **oath** is a condition Rune checks at the start and after every accepted event. If someone later adds a second approval path and forgets the ward, the oath still applies.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending : submit
    Pending --> Approved : approve
    Pending --> Rejected : reject
    Approved --> Paid : pay
    Paid --> [*]
    Rejected --> [*]
~~~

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

## Replay a decision

Use `run` for the final snapshot and `trace` for the history. Each argument pairs an event with the actor performing it.

~~~sh
./rune run expenses.rune submit:alice approve:bob pay:cara
~~~

Bob approves Alice’s request and Cara pays it. The final state is `Paid`. Try the same request with Alice as the approver.

~~~sh
./rune trace expenses.rune submit:alice approve:alice
~~~

Rune returns `DENIED` and exits with code 1. The last accepted state is `Pending`. The ward worked. A `FAIL` would mean the workflow itself violated a rule.

For a workflow with a loop, try [publication review](review.rune). When a writer amends a signed-off draft, the previous approval expires. The writer must resubmit before publication.

~~~sh
./rune trace review.rune submit:writer sign_off:editor amend:writer
~~~

The trace ends in `Draft` with `reviewer` set to `none`.

## Language reference

| Construct | Meaning |
| --- | --- |
| `saga Expense:` | Define one workflow per file. |
| `actors alice, bob, cara` | Declare the finite set of identities. |
| `role manager = alice, bob` | Group actors for permission checks. |
| `start Draft` and `finish Paid, Rejected` | Declare one initial state and one or more terminal states. Terminal states have no handlers. |
| `state Pending:` | Group the events available in this state. |
| `on approve by manager:` | Restrict an event to a role. Omitting `by` allows any declared actor. |
| `ward actor != requester` | Require a condition before accepting the event. Every ward must pass. |
| `approver = actor` | Record the caller’s identity. Fields initially hold `none`. |
| `become Approved` | End the handler by moving to another state. |
| `oath separate_duties:` | Name a condition that must hold in every reachable configuration. |

Use four spaces per indentation level and `#` for comments. Names are case sensitive. Give each role, actor, field and state a distinct identifier.

Each state can handle an event once. Unhandled events are denied. Wards and assignments read the snapshot from before the event. Updates take effect together. You can assign an actor name, the caller (`actor`), another identity field or `none`.

Write an oath’s condition on the same line or indent it on the next line. Conditions support `==`, `!=`, `is none`, `is not none`, role membership with `in` and `not in`, and Boolean expressions with `and`, `or`, `not` and parentheses. One top-level `A implies B` means `(not A) or B`. Only wards and assignments can refer to the current caller.

## Verification and automation

~~~sh
./rune check review.rune --json
python3 -m unittest
~~~

| Exit code | Meaning |
| --- | --- |
| 0 | All checks passed, or the supplied replay was accepted. An accepted replay can still be mid-workflow. |
| 1 | A check failed, a replay was denied, or exploration returned `INCOMPLETE`. |
| 2 | Invalid input, such as a missing file or malformed saga. |

The checker uses breadth-first search to find a shortest counterexample to a broken oath. It also reports unreachable states, handlers that can never fire, and configurations with no path to a terminal state. A loop with an exit passes that last check even if actors could keep looping forever.

**Scope of a pass.** Rune checks the declared identities and atomic transitions in the saga. It returns `INCOMPLETE` if exploration would exceed 50,000 configurations. It does not authenticate users, verify an external implementation, or confirm that a payment reached a bank. Amounts, time and external side effects are outside the current model.

## Working with Codex

Try this prompt in a checkout of the repository.

> Copy unsafe.rune to candidate.rune and check it. Explain the shortest failing trace. Fix only the approval handler. Keep the oaths, roles and intended outcomes unchanged. Recheck the saga, then replay both self-approval and independent approval.

Review the oaths and role assignments yourself. [AGENTS.md](AGENTS.md) guides Codex through the checks. The verifier runs locally without a model.

## Compatibility

Earlier `.rule` workflows still run with `python3 flow.py expenses.rule`. For the original Python function checker, see the [legacy guide](LEGACY.md).
