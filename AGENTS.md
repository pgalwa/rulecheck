The primary artifact is a Rune saga (.rune). Read README.md and the relevant model before editing.
For new behavior, describe the actors, permissions, states, outcomes and invariants. Flag missing policy decisions. Keep changes to business rules separate from handler fixes.
When fixing handlers preserve reviewed rules, role memberships, actors, finish states and intended positive paths. Never lower coverage to get a pass. Keep unsafe.rune as a failing fixture.
Run python3 rune.py check FILE before and after each change. Use python3 rune.py trace FILE EVENT:ACTOR ... for an allowed path and a denied path. Preserve oaths when fixing wards. Run python3 -m unittest. Report the counterexample or graph counts and any limits. INCOMPLETE is never success.
For work on the legacy checker follow the guidance below.

For a new behavior, draft the predicate and input domains first. Explain exclusions and ambiguous cases. Keep contract changes separate from implementation fixes.
When fixing code against existing rules, preserve rules.py, rulecheck.py, test_rules.py and broken.py. Run python3 rulecheck.py MODULE before and after the edit, replacing MODULE with the target module name. Run python3 -m unittest. Report counterexamples, exit codes, case counts and limits. Never describe a bounded pass as an unrestricted proof.
