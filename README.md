# Rune

**The code itself should be the shortest accurate explanation of what the software does.**

AI made writing software cheap. Understanding it is still expensive.

**Maybe the human in the loop is expensive because we've given them a terrible interface for participating in that loop.**

Rune is an experimental programming language for business logic, designed to be written by AI, reviewed by humans and verified by machines.

## Conciseness is a language feature

How many times can a failed payment be retried? When does a cancellation take effect? Can a customer be charged twice? You can answer all three by reading [subscription.rune](subscription.rune).

~~~rune
saga Subscription:
    actors customer, provider, clock
    role billing = provider
    role timer = clock
    role owner = customer
    start Trial
    finish Suspended, Cancelled

    oath no_double_charge: at most one charge per period_end

    state Trial:
        after 14 days by timer -> Collecting
        on cancel by owner -> Cancelled

    state Collecting:
        on payment_failed by billing:
            retry 3 times within 7 days by timer otherwise Suspended
        on payment_succeeded by billing:
            emit charge
            become Active
        on cancel by owner -> Cancelled

    state Active:
        on period_end by timer -> Collecting
        on cancel by owner -> Ending

    state Ending:
        on period_end by timer -> Cancelled
~~~

The customer starts with a 14-day trial. Cancelling during the trial stops it immediately. Cancelling after payment keeps the subscription in `Ending` until the billing period closes.

## Try it

Run from the repository root with Python 3.9 or later. No third-party packages or API keys are required. You can substitute `python3 rune.py` for `./rune`.

~~~sh
./rune check subscription.rune
~~~

~~~text
Subscription: 40 configurations, 118 transitions
All oaths fulfilled.
~~~

Rune explores the workflow without waiting for a real clock or contacting a payment provider. To see the double-charge check in action, change `become Active` to `become Collecting` in a scratch copy. After 14 clock ticks, two consecutive payment successes break the oath.

## Timing, retries and effects

| Syntax | Behaviour |
| --- | --- |
| `on cancel by owner -> Ending` | Handle an event with a single transition. Use a block when the handler needs a ward, assignment or effect. |
| `after 14 days by timer -> Collecting` | The 14th accepted `day:clock` event moves the trial into collection. Only a member of the timer role can advance this clock. |
| `retry 3 times within 7 days by timer otherwise Suspended` | The first failure opens a seven-day window with three further attempts. A fourth failure or the seventh day tick moves the workflow to Suspended, whichever comes first. Later failures never extend the window. |
| `emit charge` | Record one named effect on the resulting snapshot. The next step replaces or clears it. |
| `oath no_double_charge: at most one charge per period_end` | Count charges from the start. Each accepted period_end resets the count before its own effects. A second charge in one period breaks the oath. |

A timer or retry policy reserves the `day` event in its state. Retry windows start only after the first failure. Leaving the state clears the timer and retry budget. The caller supplies payment outcomes and clock ticks. Rune neither schedules attempts nor processes payments. The period boundary must be a named event other than `day`.

## Build a verified transition table

~~~sh
./rune build subscription.rune
~~~

A successful build writes JSON to stdout. Start at node zero and follow the edge matching the current node, event and actor. Each target node contains the next snapshot. An absent edge means the action is denied.

A failed or incomplete check returns a nonzero exit code and writes diagnostics to stderr, leaving stdout empty. The artifact is a finite transition table. External applications still need to authenticate actors and deliver effects reliably.

## Find a permissions bug

**Can a manager approve their own expense?** Alice is a manager, so a role check alone would let her do it. Rune lets you express the company policy separately from the code that enforces it.

~~~rune
    oath separate_duties:
        approver is none or approver != requester
~~~

### Compare two implementations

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

**Scope of a pass.** Rune checks the declared identities and atomic transitions in the saga. It returns `INCOMPLETE` if exploration would exceed 50,000 configurations. It does not authenticate users, verify an external implementation, or confirm that a payment reached a bank. Amounts, wall-clock time and execution of external effects are outside the current model.

## Working with Codex

Try this prompt in a checkout of the repository.

> Copy unsafe.rune to candidate.rune and check it. Explain the shortest failing trace. Fix only the approval handler. Keep the oaths, roles and intended outcomes unchanged. Recheck the saga, then replay both self-approval and independent approval.

Review the oaths and role assignments yourself. [AGENTS.md](AGENTS.md) guides Codex through the checks. The verifier runs locally without a model.

## Compatibility

Earlier `.rule` workflows still run with `python3 flow.py expenses.rule`. For the original Python function checker, see the [legacy guide](LEGACY.md).
