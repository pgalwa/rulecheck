"""Rulecheck workflow language. Python is the host, never the guest runtime."""
import argparse
import ast
import json
import re
from collections import defaultdict, deque
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def names(text):
    items = tuple(x.strip() for x in text.split(','))
    require(all(re.fullmatch(r'[A-Za-z_]\w*', x, re.ASCII) for x in items)
            and len(set(items)) == len(items), f'invalid names: {text}')
    return items


def predicate(text, variables, roles):
    """Compile the expression subset to small predicates. No eval or exec."""
    def build(node):
        if isinstance(node, ast.BoolOp):
            parts = [build(x) for x in node.values]
            combine = all if isinstance(node.op, ast.And) else any
            return lambda env: combine(f(env) for f in parts)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            part = build(node.operand)
            return lambda env: not part(env)
        require(isinstance(node, ast.Compare) and len(node.ops) == 1
                and isinstance(node.left, ast.Name)
                and isinstance(node.comparators[0], ast.Name), f'invalid condition: {text}')
        a, b = node.left.id, node.comparators[0].id
        op = node.ops[0]
        require(a in variables, f'unknown name: {a}')
        if isinstance(op, (ast.In, ast.NotIn)):
            require(b in roles, f'unknown role: {b}')
            return lambda env: (env[a] in roles[b]) == isinstance(op, ast.In)
        require(b in variables and isinstance(op, (ast.Eq, ast.NotEq)),
                f'invalid comparison: {text}')
        return lambda env: (env[a] == env[b]) == isinstance(op, ast.Eq)
    return build(ast.parse(text, mode='eval').body)


class Workflow:
    def __init__(self, source):
        self.roles, self.rules, self.events = {}, {}, {}
        self.states, fields = set(), set()
        self.start = self.finish = self.actors = None
        state = event = None
        for line, raw in enumerate(source.splitlines(), 1):
            raw = raw.split('#')[0].rstrip()
            if not raw:
                continue
            err = f'line {line}: {raw}'
            require('\t' not in raw, err)
            s = raw.lstrip()
            depth = len(raw) - len(s)
            if not hasattr(self, 'name'):
                m = re.fullmatch(r'workflow (\w+):', raw)
                require(m, err)
                self.name = m[1]
            elif depth == 4:
                state = event = None
                if m := re.fullmatch(r'(actors|start|finish) (.+)', s):
                    key, value = m.groups()
                    require(getattr(self, key) is None, err)
                    items = names(value)
                    require(key != 'start' or len(items) == 1, err)
                    setattr(self, key, items[0] if key == 'start' else items)
                elif m := re.fullmatch(r'role (\w+) = (.+)', s):
                    require(m[1] not in self.roles, err)
                    self.roles[m[1]] = names(m[2])
                elif m := re.fullmatch(r'rule (\w+): (.+)', s):
                    require(m[1] not in self.rules, err)
                    self.rules[m[1]] = m[2]
                elif m := re.fullmatch(r'state (\w+):', s):
                    state = m[1]
                    require(state not in self.states, err)
                    self.states.add(state)
                else:
                    raise ValueError(err)
            elif depth == 8 and state:
                m = re.fullmatch(r'on (\w+)(?: by (\w+))?:', s)
                require(m and (state, m[1]) not in self.events, err)
                event = dict(role=m[2], guards=[], writes={}, target=None)
                self.events[state, m[1]] = event
            elif depth == 12 and event and event['target'] is None:
                if m := re.fullmatch(r'require (.+)', s):
                    event['guards'].append(m[1])
                elif m := re.fullmatch(r'(\w+) = (\w+)', s):
                    require(m[1] not in event['writes'], err)
                    fields.add(m[1])
                    event['writes'][m[1]] = m[2]
                elif m := re.fullmatch(r'goto (\w+)', s):
                    event['target'] = m[1]
                else:
                    raise ValueError(err)
            else:
                raise ValueError(err)
        require(self.actors and self.finish and self.start in self.states and self.rules,
                'need actors, finish, start state and at least one rule')
        require(not self.states.intersection(self.finish), 'finish states must be terminal')
        self.states.update(self.finish)
        symbols = ['actor','state','none','and','or','not','in', *self.actors,
                   *self.roles, *fields, *self.states]
        names(','.join(symbols))
        for role, members in self.roles.items():
            require(set(members) <= set(self.actors), f'unknown actor in {role}')
        self.fields = sorted(fields)
        self.initial = (self.start,) + ('none',) * len(fields)
        self.constants = {x:x for x in (*self.states, *self.actors, 'none')}
        scope = set(self.constants) | fields | {'state'}
        self.rules = {k:predicate(v, scope, self.roles) for k,v in self.rules.items()}
        for key, e in self.events.items():
            require(e['target'] in self.states, f'{key}: missing or unknown goto')
            require(e['role'] is None or e['role'] in self.roles, f'{key}: unknown role')
            require(set(e['writes'].values()) <= fields | set(self.actors) | {'actor','none'},
                    f'{key}: invalid assignment')
            e['guards'] = [predicate(g, scope | {'actor'}, self.roles) for g in e['guards']]

    def context(self, config):
        return dict(zip(['state', *self.fields], config))

    def step(self, config, action, actor):
        e = self.events.get((config[0], action))
        if not e or actor not in self.roles.get(e['role'], self.actors):
            return None
        env = dict(self.constants, **self.context(config), actor=actor)
        if not all(g(env) for g in e['guards']):
            return None
        return (e['target'], *(env[e['writes'].get(k,k)] for k in self.fields))

    def violation(self, config):
        env = self.constants | self.context(config)
        return next((k for k,f in self.rules.items() if not f(env)), None)

    def verify(self, limit=50000):
        queue = deque([self.initial])
        parents = {self.initial: None}
        reverse = defaultdict(set)
        covered = set()
        edges = 0

        def fail(reason, node):
            trace = []
            cursor = node
            while parents[cursor]:
                cursor, event = parents[cursor]
                trace.append(event)
            return dict(status='FAIL', reason=reason, trace=trace[::-1], snapshot=self.context(node))

        while queue:
            node = queue.popleft()
            bad = self.violation(node)
            if bad:
                return fail(bad, node)
            for state, action in self.events:
                if state != node[0]:
                    continue
                for actor in self.actors:
                    dst = self.step(node, action, actor)
                    if dst is None:
                        continue
                    edges += 1
                    covered.add((state, action))
                    reverse[dst].add(node)
                    if dst not in parents:
                        if len(parents) >= limit:
                            return dict(status='INCOMPLETE', limit=limit)
                        parents[dst] = node, f'{action}:{actor}'
                        queue.append(dst)
        can_finish = {n for n in parents if n[0] in self.finish}
        queue.extend(can_finish)
        while queue:
            for prev in reverse[queue.popleft()]:
                if prev not in can_finish:
                    can_finish.add(prev)
                    queue.append(prev)
        for node in parents:
            if node not in can_finish:
                return fail('no path to finish', node)
        missing = sorted(self.states - {n[0] for n in parents})
        unused = sorted(set(self.events) - covered)
        if missing or unused:
            return dict(status='FAIL', unreachable_states=missing, disabled_events=unused)
        return dict(status='PASS', configurations=len(parents), transitions=edges)

    def run(self, steps):
        current = self.initial
        history = [self.context(current)]
        for step in steps:
            if self.violation(current):
                break
            action, actor = step.split(':')
            dst = self.step(current, action, actor)
            if dst is None:
                return dict(status='DENIED', event=step, history=history)
            current = dst
            history.append(self.context(current))
        bad = self.violation(current)
        return dict(status='FAIL' if bad else 'OK', violation=bad, history=history)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('file', type=Path)
    parser.add_argument('steps', nargs='*')
    args = parser.parse_args()
    try:
        flow = Workflow(args.file.read_text())
        result = flow.run(args.steps) if args.steps else flow.verify()
    except (ValueError, SyntaxError, OSError, RecursionError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['status'] in ('PASS','OK') else 1)
