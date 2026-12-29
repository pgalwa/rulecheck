"""Rune front end and CLI for the finite workflow engine."""
import argparse
import json
import re
from pathlib import Path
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
        super().__init__(lower(source))
        self.oaths = self.rules


def main():
    cli = argparse.ArgumentParser(prog='rune')
    cli.add_argument('command', choices=['check', 'run', 'trace'])
    cli.add_argument('file', type=Path)
    cli.add_argument('events', nargs='*')
    cli.add_argument('--json', action='store_true')
    args = cli.parse_args()
    try:
        saga = Saga(args.file.read_text())
        if args.command == 'check':
            require(not args.events, 'check takes no events')
            report = saga.verify()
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
