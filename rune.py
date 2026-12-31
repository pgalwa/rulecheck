"""Rune front end and CLI for the finite workflow engine."""
import argparse
import json
import re
from pathlib import Path
from compact import expand
from flow import Workflow, require


def condition(text):
    text = re.sub(r'\bis not none\b', '!= none', text)
    text = re.sub(r'\bis none\b', '== none', text)
    parts = re.split(r'\s+implies\s+', text)
    if len(parts) == 1:
        return text
    require(len(parts) == 2 and parts[0].count('(') == parts[0].count(')'),
            'use one top-level implies per condition')
    return f'not ({parts[0]}) or ({parts[1]})'


def lower(source):
    lines = []
    pending = None
    for i, raw in enumerate(source.splitlines(), 1):
        line = raw.split('#')[0].rstrip()
        if not line:
            lines.append('')
            continue
        if pending:
            require(re.fullmatch(r'        \S.*', line), f'line {i}: expected oath condition')
            lines[pending - 1] += ' ' + condition(line.strip())
            pending = None
            line = ''
        elif m := re.fullmatch(r'    oath (\w+):(.*)', line):
            line = f'    rule {m[1]}:'
            if m[2].strip():
                line += ' ' + condition(m[2].strip())
            else:
                pending = i
        elif line.startswith('            ward '):
            line = '            require ' + condition(line.strip()[5:])
        else:
            line = re.sub(r'^saga ', 'workflow ', line)
            line = re.sub(r'^            become ', '            goto ', line)
        lines.append(line)
    require(not pending, f'line {pending}: missing oath condition')
    return '\n'.join(lines)


class Saga(Workflow):
    def __init__(self, source):
        text, self.timers, self.retries, self.effects, self.limits = expand(source)
        super().__init__(lower(text))
        self.oaths = self.rules
        self.extended = bool(self.timers or self.retries or self.effects or self.limits)
        if not self.extended:
            return
        reserved = {'elapsed_days', 'retries_left', 'emitted', 'counts'}
        require(not reserved.intersection(self.fields), 'reserved monitor field')
        for state, (failure, _, _) in self.retries.items():
            require(self.events[state, failure]['target'] != state, 'retry needs a distinct fallback')
        for name, (effect, boundary) in self.limits.items():
            require(boundary != 'day', 'use a named period boundary instead of day')
            require(effect in self.effects.values(), f'unknown effect: {effect}')
            require(any(a == boundary for _, a in self.events), f'unknown event: {boundary}')
            self.rules[name] = lambda env, key=name: env['counts'][key] <= 1
        self.initial += (0, None, None, (0,) * len(self.limits))

    def context(self, config):
        data = super().context(config)
        if self.extended:
            days, left, emitted, counts = config[-4:]
            data.update(elapsed_days=days, retries_left=left, emitted=emitted,
                        counts=dict(zip(self.limits, counts)))
        return data

    def build(self, limit=50000):
        # Serialize only graphs that passed the entire verification pass.
        report = self.verify(limit)
        if report['status'] != 'PASS':
            return report
        nodes = [self.initial]
        ids = {self.initial: 0}
        edges = []
        for source, config in enumerate(nodes):
            for state, action in self.events:
                if state != config[0]:
                    continue
                for actor in self.actors:
                    dst = self.step(config, action, actor)
                    if dst is None:
                        continue
                    if dst not in ids:
                        ids[dst] = len(nodes)
                        nodes.append(dst)
                    edges.append(dict(source=source, event=action, actor=actor, target=ids[dst]))
        return dict(report, saga=self.name, initial=0, finish=self.finish,
                    nodes=[self.context(node) for node in nodes], edges=edges)

    def step(self, config, action, actor):
        dst = super().step(config, action, actor)
        if dst is None or not self.extended:
            return dst
        state = config[0]
        days, left, _, counts = config[-4:]
        target = dst[0]
        if state in self.timers and action == 'day':
            days += 1
            if days < self.timers[state]:
                return (state, *dst[1:], days, None, None, counts)
        elif state in self.retries:
            failure, attempts, deadline = self.retries[state]
            if action == 'day':
                if left is None:
                    return None
                days += 1
                if days < deadline:
                    return (state, *dst[1:], days, left, None, counts)
            elif action == failure:
                left = attempts if left is None else left - 1
                if left:
                    target = state
        if target != state or (action == 'day' and state in self.timers):
            days, left = 0, None
        emitted = self.effects.get((state, action))
        updated = tuple((0 if action == boundary else count) + int(emitted == effect)
                        for count, (effect, boundary) in zip(counts, self.limits.values()))
        return (target, *dst[1:], days, left, emitted, updated)


def main():
    cli = argparse.ArgumentParser(prog='rune')
    cli.add_argument('command', choices=['check', 'run', 'trace', 'build'])
    cli.add_argument('file', type=Path)
    cli.add_argument('events', nargs='*')
    cli.add_argument('--json', action='store_true')
    args = cli.parse_args()
    try:
        saga = Saga(args.file.read_text())
        if args.command in ('check', 'build'):
            require(not args.events, 'check and build take no events')
            report = saga.build() if args.command == 'build' else saga.verify()
            if args.command == 'build' and report['status'] != 'PASS':
                import sys
                print(json.dumps(report), file=sys.stderr)
                return 1
        else:
            report = saga.run(args.events)
            if args.command == 'run':
                report['snapshot'] = report.pop('history')[-1]
    except (ValueError, SyntaxError, OSError, RecursionError) as error:
        cli.error(str(error))
    if args.json or args.command != 'check':
        print(json.dumps(report, indent=2))
    elif report['status'] == 'PASS':
        print(f"{saga.name}: {report['configurations']} configurations, {report['transitions']} transitions")
        print('All oaths fulfilled.')
    elif report.get('reason') in saga.oaths:
        print('Oath broken:', report['reason'])
        print('Shortest trace:', ' -> '.join(report['trace']) or 'initial state')
        print(json.dumps(report['snapshot']))
    else:
        print(json.dumps(report, indent=2))
    return 0 if report['status'] in ('PASS', 'OK') else 1


if __name__ == '__main__':
    raise SystemExit(main())
