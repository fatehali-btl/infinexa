"""The backlog, and what has to be right before a task is committed.

python scripts/task.py add <kind> <P0-P4> <what> <accepted when>   a new task. Kinds: feature change fault ui upkeep
python scripts/task.py next                    the task in work, or else the next one
python scripts/task.py start <ID>              begin it
python scripts/task.py block <ID> <reason>     put it aside: something is missing, or three tries did not help
python scripts/task.py review <role> pass|fail what a role says about the change as it is now
python scripts/task.py check                   run all checks on the change as it is now
python scripts/task.py done <ID>               take it out of the backlog, when checks and reviews passed. Then commit
python scripts/task.py verify                  fail when a line of the backlog is wrong. Part of scripts/check.py

Checks and reviews count for exactly the files that they saw. Who changes one afterwards needs them again, so review first and check last.
"""

import hashlib
import io
import json
import re
import subprocess
import sys

import rules
import team

ROOT = rules.ROOT
KINDS = ('feature', 'change', 'fault', 'ui', 'upkeep')
ROW = re.compile(r'\| ((?:TASK|BUG)-\d{3,}) \| (\w+) \| (P[0-4]) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|')
# They tell about the work and are written after the checks. done looks at them once more.
RECORDS = ('docs/progress/', 'docs/testing/', 'docs/sdlc/')
# Files that need more than the usual tests: docs/testing/REGRESSION_MATRIX.md.
LIVE = ('src/infinexa/engine/n8n/', 'src/infinexa/agent/server.py', 'src/infinexa/domain/capabilities.py')
PACKAGE = ('packaging/', 'requirements/', 'src/infinexa/kernel/', 'src/infinexa/agent/process.py', 'src/infinexa/agent/guard.py', 'scripts/package.py')


# The backlog: ID, kind, priority, what, accepted when, state.


def rows() -> list[list[str]]:
    text = (ROOT / 'docs/sdlc/BACKLOG.md').read_text(encoding='utf-8')
    return [list(found.groups()) for line in text.splitlines() if (found := ROW.fullmatch(line))]


def write(now: list[list[str]], used: str = '') -> None:
    """In the order of the priority. Within one the order stays. used is a number that was just given away."""
    path = ROOT / 'docs/sdlc/BACKLOG.md'
    text = path.read_text(encoding='utf-8')
    if used:
        kind, number = used.split('-')
        text = re.sub(rf'{kind}-\d+(?=[^|\n]*<!-- next -->)', f'{kind}-{int(number) + 1:03}', text)
    lines = [line for line in text.splitlines() if not ROW.fullmatch(line)]
    head = next(i for i, line in enumerate(lines) if line.startswith('|---')) + 1
    lines[head:head] = [f'| {" | ".join(r)} |' for r in sorted(now, key=lambda r: r[2])]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


def cell(text: str) -> str:
    return ' '.join(text.replace('|', '/').split())


def add(kind: str, priority: str, what: str, accepted: str) -> str:
    what, accepted, now = cell(what), cell(accepted), rows()
    if kind not in KINDS or not re.fullmatch('P[0-4]', priority) or not what or not accepted:
        raise ValueError(f'It needs a kind ({", ".join(KINDS)}), a priority from P0 to P4, what is to be done, and when it is accepted.')
    if same := next((r[0] for r in now if r[3].casefold() == what.casefold()), ''):
        raise ValueError(f'{same} says the same.')
    text = (ROOT / 'docs/sdlc/BACKLOG.md').read_text(encoding='utf-8')
    free = re.search(rf'{"BUG" if kind == "fault" else "TASK"}-\d+(?=[^|\n]*<!-- next -->)', text)
    if not free:
        raise ValueError('The line with the next free numbers is missing in the backlog.')
    write([*now, [free[0], kind, priority, what, accepted, 'Open']], free[0])
    return free[0]


def mark(task: str, state: str) -> None:
    """The new state, or nothing to take the line out."""
    now = rows()
    if task not in [r[0] for r in now]:
        raise ValueError(f'{task} is not in the backlog.')
    write([[*r[:5], state] if r[0] == task else r for r in now if r[0] != task or state])


def coming() -> str:
    now = rows()
    one = next((r for r in now if r[5] == 'In work'), None) or next((r for r in now if r[5] == 'Open'), None)
    return f'{one[0]} ({one[1]}, {one[2]}, {one[5]}): {one[3]}\nAccepted when: {one[4]}' if one else 'Nothing is open. The rest is blocked.'


def verify() -> list[str]:
    lines = (ROOT / 'docs/sdlc/BACKLOG.md').read_text(encoding='utf-8').splitlines()
    found = [f'Nobody can read this line of the backlog: {x[:80]}' for x in lines if re.match(r'\| *(TASK|BUG)-', x) and not ROW.fullmatch(x)]
    known = [r[0] for r in rows()]
    return found + [f'{r[0]}: “{r[1]}” is no kind' for r in rows() if r[1] not in KINDS] + [f'{i} is there twice' for i in {*known} if known.count(i) > 1]


# The gate before a commit.


def files() -> list[str]:
    """Everything that is not pushed yet, committed or not, without the records."""
    # A new branch has no upstream yet, and a new repository has no origin.
    for pushed in ('@{upstream}', 'origin/main', 'HEAD'):
        try:
            since = rules.git('diff', '--name-only', '--no-renames', '-z', pushed)
            break
        except subprocess.CalledProcessError:
            continue
    else:
        raise ValueError('Git cannot say what was changed.')
    new = rules.git('ls-files', '-z', '--others', '--exclude-standard')
    return sorted(f for f in {*since, *new} if not f.startswith(RECORDS))


def gate() -> dict:
    """What passed for the files as they are now. For other files it is empty."""
    whole = hashlib.sha256()
    for file in files():
        path = ROOT / file
        # Git may write other line endings.
        content = path.read_bytes().replace(b'\r\n', b'\n') if path.is_file() else b'deleted'
        whole.update(f'{file}:{len(content)}:'.encode() + content)
    try:
        kept = json.loads((ROOT / '.work/team/gate.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        kept = {}
    return kept if kept.get('files') == whole.hexdigest() else {'files': whole.hexdigest(), 'checked': False, 'reviews': {}}


def keep(now: dict) -> None:
    path = ROOT / '.work/team/gate.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(now, indent=1), encoding='utf-8')


def review(role: str, result: str) -> None:
    if role not in [r.name for r in team.load()]:
        raise ValueError(f'There is no role {role}.')
    now = gate()
    now['reviews'][role] = result
    keep(now)


def check() -> bool:
    before, changed = gate(), files()
    modes = [['all', '--live'] if any(f.startswith(LIVE) for f in changed) and (ROOT / '.runtime/n8n').is_dir() else ['all']]
    if any(f.startswith(PACKAGE) for f in changed):
        modes.append(['package'])
    good = all(subprocess.run([sys.executable, 'scripts/check.py', *mode], cwd=ROOT).returncode == 0 for mode in modes)
    now = gate()
    if now['files'] != before['files']:
        raise ValueError('Files changed while the checks ran, so the result counts for nothing. Run them again.')
    keep(now | {'checked': good})
    return good


def missing() -> list[str]:
    now, changed = gate(), files()
    found = [f'{r} refused it' for r, result in now['reviews'].items() if result == 'fail']
    # The performance engineer is asked when work grows with the data, which no path tells.
    found += [f'{r} has not looked at it' for r in team.reviewers(changed) if r != 'performance-engineer' and r not in now['reviews']]
    if changed and not now['checked']:
        found.append('the checks have not passed: python scripts/task.py check')
    return found + rules.problems(rules.load()) + team.problems(team.load()) + verify()


def main(args: list[str]) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        match args:
            case ['add', kind, priority, what, accepted]:
                print(add(kind, priority, what, accepted))
            case ['next']:
                print(coming())
            case ['start', task]:
                mark(task, 'In work')
            case ['block', task, *reason] if reason:
                mark(task, f'Blocked: {cell(" ".join(reason))}')
            case ['review', role, ('pass' | 'fail') as result]:
                review(role, result)
            case ['check']:
                return 0 if check() else 1
            case ['done', task]:
                if found := missing():
                    raise ValueError('Not yet:\n' + '\n'.join(found))
                mark(task, '')
                print(f'Commit with {task} in the first line, and push.')
            case ['verify']:
                found = verify()
                print('\n'.join(found) if found else f'{len(rows())} tasks are in the backlog')
                return 1 if found else 0
            case _:
                print(__doc__)
                return 2
    except ValueError as error:
        print(error)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
