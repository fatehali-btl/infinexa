"""The backlog, and what has to be right before a task is committed.

python scripts/task.py add <kind> <P0-P4> <what> <accepted when>   a new task. Kinds: feature change fault ui upkeep
python scripts/task.py next                    the task in work, or else the next one
python scripts/task.py start <ID>              begin it. One at a time
python scripts/task.py block <ID> <reason>     put it aside: something is missing, or three tries did not help
python scripts/task.py state                   what the task in work still needs, and the mark that its reviewers write
python scripts/task.py check                   run all checks on the change as it is now
python scripts/task.py done <ID> [--blocked]   take it out of the backlog, when checks and reviews passed. Then commit.
                                               --blocked accepts that a needed check could not run. The commit says so
python scripts/task.py pushed <commit>         fail when code since then did not pass the gate. Asked by GitHub
python scripts/task.py hook                    the same for what is about to be pushed to main. Asked by Git
python scripts/task.py verify                  fail when a line of the backlog is wrong. Part of scripts/check.py

The mark stands for one task and exactly these files. What lay there unfinished at “start” belongs to somebody else and is left out while nobody touches it. Who changes one afterwards needs reviews and checks again, so review first and check last.
A review is read from what Claude Code wrote down about the agent, so nobody can enter one: the agent has the role, wrote none of the files,
and its last word about the mark is a line of its own: “REVIEW <ID> <mark> pass”. This keeps an honest lead from mistakes. It is no protection against a forged record.
"""

import hashlib
import io
import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterable
from functools import partial
from os.path import normcase
from typing import Any

import rules
import team
import usage

ROOT = rules.ROOT
KINDS = ('feature', 'change', 'fault', 'ui', 'upkeep')
ROW = re.compile(r'\| ((?:TASK|BUG)-\d{3,}) \| (\w+) \| (P[0-4]) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|')
NOTES = ROOT / '.work/team/gate.json'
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


def here() -> str:
    """Where Git really stands. No document repeats it, so none can be wrong about it."""
    behind, ahead = ''.join(rules.git('rev-list', '--left-right', '--count', f'{since()}...HEAD')).split()
    last = ''.join(rules.git('log', '-1', '--format=%h %s')).strip()
    return f'Git: {len(rules.git("status", "--porcelain", "-z"))} changed files, {ahead} commits not pushed, {behind} not here. Last: {last}'


def named(text: str) -> set[str]:
    """Every task that a text names, also in “TASK-332, 334 to 336”."""
    found = set()
    for kind, numbers in re.findall(r'(TASK|BUG)-(\d{3,}(?:(?:, | to )\d{3,})*)', text):
        for part in numbers.split(', '):
            first, *last = part.split(' to ')
            found |= {f'{kind}-{n:03}' for n in range(int(first), int((last or [first])[-1]) + 1)}
    return found


def lost(known: set[str]) -> list[str]:
    """What the owner wants, is not finished, and has no task any more. Read from the tables that end with the column Tasks."""
    found = []
    for path in sorted((ROOT / 'docs/sdlc').glob('*_REQUIREMENTS.md')):
        looking = read = False
        for line in path.read_text(encoding='utf-8').splitlines():
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if cells[0] == 'ID':
                looking = cells[-1] == 'Tasks'
            elif looking and cells[0].startswith('REQ-'):
                read, left = True, named(cells[-1])
                if not left & known if left else not cells[2].startswith('Verified'):
                    found.append(f'{path.name}: {cells[0]} has no open task. Is it finished, say so and take the tasks out')
        # These two describe what the program does, with a state and without tasks.
        if not read and path.name not in ('FUNCTIONAL_REQUIREMENTS.md', 'NON_FUNCTIONAL_REQUIREMENTS.md'):
            found.append(f'{path.name} has no table of requirements that begins with ID and ends with Tasks')
    return found


def verify(ending: str = '') -> list[str]:
    """ending is the task that leaves the backlog now."""
    lines = (ROOT / 'docs/sdlc/BACKLOG.md').read_text(encoding='utf-8').splitlines()
    found = [f'Nobody can read this line of the backlog: {x[:80]}' for x in lines if re.match(r'\| *(TASK|BUG)-', x) and not ROW.fullmatch(x)]
    known = [r[0] for r in rows()]
    for name in ('docs/sdlc/ROADMAP.md', 'docs/progress/NEXT_STEPS.md'):
        text = (ROOT / name).read_text(encoding='utf-8') if (ROOT / name).is_file() else ''
        found += [f'{name} speaks of {i}, which is not open any more' for i in sorted(named(text) - ({*known} - {ending}))]
    found += lost({*known} - {ending})
    return found + [f'{r[0]}: “{r[1]}” is no kind' for r in rows() if r[1] not in KINDS] + [f'{i} is there twice' for i in {*known} if known.count(i) > 1]


# The gate before a commit.


def since() -> str:
    """What was pushed last. A new branch has no upstream yet, and a new repository has no origin."""
    for pushed in ('@{upstream}', 'origin/main', 'HEAD'):
        try:
            return rules.git('rev-parse', '--verify', pushed)[0].strip()
        except subprocess.CalledProcessError:
            continue
    raise ValueError('Git cannot say what was changed.')


def counted(names: set[str]) -> list[str]:
    """Records are looked at only when a task changed nothing else. The backlog changes with every task."""
    return sorted(n for n in names if not n.startswith(RECORDS)) or sorted(names - {'docs/sdlc/BACKLOG.md'})


def lying() -> dict[str, str]:
    """What is changed and not committed, with its content."""
    changed = {*rules.git('diff', '--name-only', '--no-renames', '-z', 'HEAD'), *rules.git('ls-files', '-z', '--others', '--exclude-standard')}
    return {name: mark_of('', [name], on_disk) for name in sorted(changed)}


def others(task: str) -> set[str]:
    return {name for name, seen in kept('before').get(task, {}).items() if mark_of('', [name], on_disk) == seen}


def files(task: str) -> list[str]:
    """Everything that is not pushed yet, committed or not, without what lay there before the task."""
    changed = {*rules.git('diff', '--name-only', '--no-renames', '-z', since()), *rules.git('ls-files', '-z', '--others', '--exclude-standard')}
    return counted(changed - others(task))


def kept(what: str) -> Any:
    """before: what lay there at the first start of each task. checks: their last result. done: the mark that went through the gate last."""
    try:
        return json.loads(NOTES.read_text(encoding='utf-8')).get(what) or {}
    except (FileNotFoundError, ValueError):
        return {}


def keep(what: str, value: object) -> None:
    now = {name: kept(name) for name in ('before', 'checks', 'done')}
    NOTES.parent.mkdir(parents=True, exist_ok=True)
    NOTES.write_text(json.dumps(now | {what: value}, indent=1), encoding='utf-8')


def mark_of(task: str, names: list[str], read: Callable[[str], bytes | None]) -> str:
    whole = hashlib.sha256(task.encode())
    for name in names:
        content = read(name)
        # Git may write other line endings.
        content = b'deleted' if content is None else content.replace(b'\r\n', b'\n')
        whole.update(f'{name}:{len(content)}:'.encode() + content)
    return whole.hexdigest()[:16]


def on_disk(name: str) -> bytes | None:
    return (ROOT / name).read_bytes() if (ROOT / name).is_file() else None


def in_commit(commit: str, name: str) -> bytes | None:
    done = subprocess.run(['git', 'show', f'{commit}:{name}'], cwd=ROOT, capture_output=True, check=False)
    return done.stdout if done.returncode == 0 else None


def working() -> str:
    found = [r[0] for r in rows() if r[5] == 'In work']
    if len(found) != 1:
        raise ValueError(f'One task has to be in work, not {len(found)}. python scripts/task.py start <ID>')
    return found[0]


def reviews(task: str, seen: str, names: list[str]) -> dict[str, tuple[str, str]]:
    """The last word of each role about exactly this, and which agent said it."""
    found: dict[str, tuple[str, str, str]] = {}
    for agent in usage.agents():
        if not agent.role:
            continue
        said = [(at, text) for at, text in agent.answers if f'REVIEW {task} {seen}' in text]
        if said and not {*map(normcase, agent.wrote)} & {*map(normcase, names)} and (agent.role not in found or found[agent.role][0] < said[-1][0]):
            # Its last word counts, and whatever is not clearly a pass is none.
            at, text = said[-1]
            good = re.search(rf'^[*`]*REVIEW {task} {seen} pass[*`]*\Z', text, re.M)
            found[agent.role] = (at, 'pass' if good else 'fail', agent.name)
    return {role: (result, name) for role, (_, result, name) in found.items()}


def checked(seen: str) -> dict:
    """What the checks said about exactly this."""
    last = kept('checks')
    return last if last.get('mark') == seen else {'mark': seen, 'passed': False, 'blocked': []}


def check() -> bool:
    import dev_n8n  # It needs libraries that GitHub has not installed yet when it asks for “pushed”.

    task = working()
    names = files(task)
    seen, blocked, hit = mark_of(task, names, on_disk), [], lambda paths: any(n.startswith(paths) for n in names)
    modes = [['all']]
    if hit(LIVE):
        if dev_n8n.installed():
            modes = [['all', '--live']]
        else:
            blocked.append('live tests of n8n')
            print('BLOCKED live n8n: it is not installed here. python scripts/dev_n8n.py install')
    if any(rules.pattern(g).fullmatch(n) for g in team.SPEED for n in names):
        modes.append(['speed'])
    if hit(PACKAGE):
        modes.append(['package'])
    good = all(subprocess.run([sys.executable, 'scripts/check.py', *mode], cwd=ROOT).returncode == 0 for mode in modes)
    if mark_of(task, files(task), on_disk) != seen:
        raise ValueError('Files changed while the checks ran, so the result counts for nothing. Run them again.')
    keep('checks', {'mark': seen, 'passed': good, 'blocked': blocked})
    return good


def missing(task: str, accept: bool = False) -> list[str]:
    names = files(task)
    if not names:
        return ['nothing was changed']
    seen = mark_of(task, names, on_disk)
    said, now = reviews(task, seen, names), checked(seen)
    found = [f'{role} refused it ({agent})' for role, (result, agent) in said.items() if result == 'fail']
    # What work costs that grows with the data is measured. The performance engineer is asked when the numbers are not enough.
    found += [f'{r} has not looked at it' for r in (team.reviewers(names) or ['code-reviewer']) if r != 'performance-engineer' and r not in said]
    if not now['passed']:
        found.append('the checks have not passed: python scripts/task.py check')
    if not accept:
        found += [f'blocked and not verified: {b}. Make it possible, or accept it with --blocked and a line in the backlog' for b in now['blocked']]
    return found + rules.problems(rules.load()) + team.problems(team.load()) + verify(task)


def done(task: str, accept: bool) -> str:
    if working() != task:
        raise ValueError(f'{task} is not in work.')
    if found := missing(task, accept):
        raise ValueError('Not yet:\n' + '\n'.join(found))
    names = files(task)
    seen = mark_of(task, names, on_disk)
    who = ', '.join(f'{role} ({agent})' for role, (_, agent) in sorted(reviews(task, seen, names).items()))
    mark(task, '')
    keep('done', seen)
    blocked = checked(seen)['blocked']
    return f'Commit with {task} in the first line and these at the end, then push:\nGate: {task} {seen}\nReviewed-by: {who}' + (
        f'\nNot-verified: {", ".join(blocked)}' if blocked else ''
    )


def pushed(base: str, commit: str = 'HEAD', known: str = '') -> str:
    """Why the commits since base must not be there. It reads only what is committed, so it says the same here and on GitHub.
    known is the mark that went through the gate on this computer, which GitHub cannot see."""
    try:
        changed = rules.git('diff', '--name-only', '--no-renames', '-z', base, commit)
    except subprocess.CalledProcessError:
        return f'Git does not know {base} here, so nobody can say what is new. Fetch first.'
    names = counted({*changed})
    if not names or names[0].startswith(RECORDS):
        return ''
    told = re.findall(r'^Gate: (\S+) (\w{16})$', ''.join(rules.git('log', '--format=%B', f'{base}..{commit}')), re.M)
    if told and mark_of(told[0][0], names, partial(in_commit, commit)) == told[0][1] and known in ('', told[0][1]):
        return ''
    return 'These commits did not pass the gate as they are: python scripts/task.py done <ID>, and its lines in the message of the last commit.'


def hook(lines: Iterable[str]) -> str:
    """Git says for each branch what it is about to push: here, its commit, there, the commit there. Only main is delivered."""
    for line in lines:
        _, commit, there, base = line.split()
        if there != 'refs/heads/main':
            continue
        if not commit.strip('0'):
            return 'The branch main is not deleted.'
        if why := pushed(base, commit, kept('done') or 'none'):
            return why
    return ''


def state() -> str:
    task = working()
    names = files(task)
    lines = [here(), f'{task}, mark {mark_of(task, names, on_disk)}, {len(names)} files']
    if left := counted(others(task)):
        lines.append(f'Left out, because it lay there before: {", ".join(left)}')
    return '\n'.join(lines + [f'- {m}' for m in missing(task)])


def main(args: list[str]) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        match args:
            case ['add', kind, priority, what, accepted]:
                print(add(kind, priority, what, accepted))
            case ['next']:
                print(f'{here()}\n{coming()}')
            case ['start', task]:
                if other := [r[0] for r in rows() if r[5] == 'In work' and r[0] != task]:
                    raise ValueError(f'{other[0]} is in work. Finish it or block it first.')
                mark(task, 'In work')
                # What the task itself left when it was put aside is still its own. Tasks that are finished are forgotten.
                keep('before', {r[0]: kept('before').get(r[0], {}) for r in rows() if r[0] in kept('before')} | {task: kept('before').get(task, lying())})
            case ['block', task, *reason] if reason:
                mark(task, f'Blocked: {cell(" ".join(reason))}')
            case ['state']:
                print(state())
            case ['check']:
                return 0 if check() else 1
            case ['done', task, *more] if more in ([], ['--blocked']):
                print(done(task, bool(more)))
            case ['pushed', base]:
                if why := pushed(base):
                    raise ValueError(why)
            case ['hook']:
                if why := hook(sys.stdin):
                    raise ValueError(why)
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
