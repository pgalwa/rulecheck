"""Expand compact handlers and collect finite state monitors."""
import re
from flow import require


def expand(source):
    lines, timers, retries, effects, limits = [], {}, {}, {}, {}
    state = event = None
    for i, raw in enumerate(source.splitlines(), 1):
        line = raw.split('#')[0].rstrip()
        if not line:
            continue
        error = f'line {i}: {line}'
        require('\t' not in line, error)
        if not line.startswith('        '):
            state = event = None
        elif not line.startswith('            '):
            event = None
        if m := re.fullmatch(r'    state (\w+):', line):
            state = m[1]
        elif m := re.fullmatch(r'    oath (\w+): at most one (\w+) per (\w+)', line):
            limits[m[1]] = (m[2], m[3])
            # Fail closed until Saga binds the count predicate.
            line = f'    oath {m[1]}: state != state'
        elif m := re.fullmatch(r'        after ([1-9]\d*) days by (\w+) -> (\w+)', line):
            require(state, error)
            timers[state] = int(m[1])
            lines.extend([f'        on day by {m[2]}:', f'            become {m[3]}'])
            continue
        elif m := re.fullmatch(r'        (on \w+(?: by \w+)?) -> (\w+)', line):
            lines.extend([f'        {m[1]}:', f'            become {m[2]}'])
            continue
        elif m := re.fullmatch(r'        on (\w+)(?: by \w+)?:', line):
            event = (state, m[1])
        elif m := re.fullmatch(r'            emit (\w+)', line):
            require(event and event not in effects, error)
            effects[event] = m[1]
            continue
        elif m := re.fullmatch(r'            retry ([1-9]\d*) times within ([1-9]\d*) days by (\w+) otherwise (\w+)', line):
            require(event and state and state not in retries and event[1] != 'day', error)
            retries[state] = (event[1], int(m[1]), int(m[2]))
            lines.extend([f'            become {m[4]}', f'        on day by {m[3]}:',
                          f'            become {m[4]}'])
            event = None
            continue
        elif line.startswith(('            become ', '            goto ')):
            event = None
        lines.append(line)
    return '\n'.join(lines), timers, retries, effects, limits
