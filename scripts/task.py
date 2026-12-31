"""The backlog, and what has to be right before a task is committed.

python scripts/task.py add <kind> <P0-P4> <what> <accepted when>   a new task. Kinds: feature change fault ui upkeep
python scripts/task.py next                    the task in work, or else the next one
python scripts/task.py start <ID> [path …]    begin it. One at a time in a worktree. The paths keep others off them
python scripts/task.py ready                   open tasks that nobody holds and that wait for nothing
python scripts/task.py adopt <ID> <file> …     also count a file that lay there before “start”. It can only add to the review
python scripts/task.py block <ID> <reason>     put it aside: something is missing, or three tries did not help
python scripts/task.py bundle <ID> <path …>    take a related task into the bundle of the task in work: up to three, one area, one check, one review round
python scripts/task.py state                   what the task in work still needs, and the mark that its reviewers write
python scripts/task.py check                   run all checks on the change as it is now
python scripts/task.py done <ID> [--blocked]   take it out of the backlog, when checks and reviews passed. Then commit.
                                               --blocked accepts that a needed check could not run. The commit says so
python scripts/task.py yes <ID> <what> <reason> the owner's yes for one weakening that `state` names. Only the lead writes it, never an agent
python scripts/task.py pushed <commit>         fail when code since then did not pass the gate. Asked by GitHub
python scripts/task.py hook                    the same for what is about to be pushed to main. Asked by Git
python scripts/task.py verify                  fail when a line of the backlog is wrong. Part of scripts/check.py
python scripts/task.py merge-backlog O A B     join two backlogs for Git. scripts/parallel.py sets it up

The mark stands for one task and exactly these files. What lay there unfinished at “start” belongs to somebody else and is left out while nobody touches it. Who changes one afterwards needs reviews and checks again, so review first and check last.
A bundle has one mark over the files of all its tasks, written with the key “ID+ID” instead of one ID. Each task keeps its ID, its line of the backlog and its commit.
Several tasks run at the same time in worktrees of their own: scripts/parallel.py.
A review is read from what Claude Code wrote down about the agent, so nobody can enter one: the agent has the role, wrote none of the files,
and its last word about the mark is a line of its own: “REVIEW <ID> <mark> pass”. This keeps an honest lead from mistakes. It is no protection against a forged record.
"""

import ast
import hashlib
import io
import json
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable
from functools import partial
from os.path import normcase
from pathlib import Path
from typing import Any

import parallel
import rules
import team
import usage

ROOT = rules.ROOT
KINDS = ('feature', 'change', 'fault', 'ui', 'upkeep')
ROW = re.compile(r'\| ((?:TASK|BUG)-\d{3,}) \| (\w+) \| (P[0-4]) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|')
NOTES = ROOT / '.work/team/gate.json'
# Related tasks of one area that share one check and one review round (docs/engineering/48-parallel-work.md).
BUNDLE = 3
# They tell about the work and are written after the checks. done looks at them once more.
RECORDS = ('docs/progress/', 'docs/testing/', 'docs/sdlc/')
# These two scripts are the gate. They never count as records, whatever a table says.
FLOOR = ('scripts/team.py', 'scripts/task.py')
# Lies among the records, and says what the development process may do by itself. So it counts like code.
GOVERNED = 'docs/sdlc/ENGINEERING_REQUIREMENTS.md'
# Files that need more than the usual tests: docs/testing/REGRESSION_MATRIX.md.
LIVE = ('src/infinexa/engine/n8n/', 'src/infinexa/agent/server.py', 'src/infinexa/domain/capabilities.py')
# The gate before judges the gate. These tables of the gate may only grow, and these exceptions only shrink, against the merge base.
# Anything else needs the recorded yes of the owner (ADR-019).
PROTECT = {
    'scripts/team.py': ('SECURITY', 'VISIBLE', 'SPEED', 'GATE', 'INSTRUCTIONS', '_NEEDS_QUIET', '_PROGRAMS', '_WRITERS'),
    'scripts/task.py': ('LIVE', 'PACKAGE', 'GOVERNED', 'PROTECT', 'EXEMPT', 'CHECKS'),
}
# The checks that a change must run, and the tests that pin them: the functions whose branches may not be removed or narrowed without the owner's yes.
# A longer list is stronger. What the function names (its words, paths, flags and tables) may only grow against the merge base (TASK-450).
CHECKS = {
    'scripts/task.py': ('modes',),
    'scripts/check.py': ('main', 'checks', 'static', 'python', 'browser'),
    'tests/test_task.py': (
        'test_the_checks_follow_from_the_files',
        'test_a_weakened_gate_is_refused_until_the_owner_says_yes',
        'test_the_tables_that_judge_come_from_the_merge_base_too',
        'test_a_removed_or_narrowed_check_is_refused_until_the_owner_says_yes',
    ),
}
# What agents may do, and what is looked past: a longer list weakens the guard.
EXEMPT = {'scripts/task.py': ('RECORDS',), 'scripts/team.py': ('_READS_GIT', '_BOTH_GIT', '_BEFORE', '_WITH_VALUE')}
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
    free = re.search(rf'({"BUG" if kind == "fault" else "TASK"})-(\d+)(?=[^|\n]*<!-- next -->)', text)
    if not free:
        raise ValueError('The line with the next free numbers is missing in the backlog.')
    ident = f'{free[1]}-{parallel.number(free[1], int(free[2])):03}'
    write([*now, [ident, kind, priority, what, accepted, 'Open']], ident)
    return ident


def mark(task: str, state: str) -> None:
    """The new state, or nothing to take the line out."""
    now = rows()
    if task not in [r[0] for r in now]:
        raise ValueError(f'{task} is not in the backlog.')
    write([[*r[:5], state] if r[0] == task else r for r in now if r[0] != task or state])


def coming() -> str:
    now, taken = rows(), parallel.held_elsewhere()
    one = next((r for r in now if r[5] == 'In work'), None) or next((r for r in now if r[5] == 'Open' and r[0] not in taken), None)
    return f'{one[0]} ({one[1]}, {one[2]}, {one[5]}): {one[3]}\nAccepted when: {one[4]}' if one else 'Nothing is open. The rest is blocked.'


def here() -> str:
    """Where Git really stands. No document repeats it, so none can be wrong about it."""
    behind, ahead = ''.join(rules.git('rev-list', '--left-right', '--count', f'{since()}...HEAD')).split()
    last = ''.join(rules.git('log', '-1', '--format=%h %s')).strip()
    return f'Git: {len(rules.git("status", "--porcelain", "-z"))} changed files, {ahead} commits not pushed, {behind} not here. Last: {last}'


def ready(now: list[list[str]], taken: set[str]) -> list[list[str]]:
    """Open, held by nobody, and every task that it comes after is finished."""
    known = {r[0] for r in now}
    return [r for r in now if r[5] == 'Open' and r[0] not in taken and not (named(' '.join(re.findall(r'After [^.]*', r[3]))) & known)]


def merged(base: str, ours: str, theirs: str) -> str:
    """Two changes of the backlog, joined line by line of the table. It refuses only where both changed the same task."""
    after = re.compile(r'(TASK|BUG)-(\d+)(?=[^|\n]*<!-- next -->)')

    def parts(text: str) -> tuple[dict[str, str], str, dict[str, int]]:
        lines = text.splitlines()
        numbers = {m[1]: int(m[2]) for m in after.finditer(text)}
        return {m[1]: x for x in lines if (m := ROW.fullmatch(x))}, after.sub(r'\1-000', '\n'.join(x for x in lines if not ROW.fullmatch(x))), numbers

    (b, b_text, b_next), (o, o_text, o_next), (t, t_text, t_next) = parts(base), parts(ours), parts(theirs)

    def pick(before: str | None, one: str | None, other: str | None, what: str) -> str | None:
        if one == other or other == before:
            return one
        if one == before:
            return other
        raise ValueError(f'Both changed {what} of the backlog. Join it by hand.')

    chosen = [line for i in dict.fromkeys([*o, *t]) if (line := pick(b.get(i), o.get(i), t.get(i), i))]
    text = pick(b_text, o_text, t_text, 'the text') or ''
    for kind in {*o_next, *t_next, *b_next}:
        highest = max(n.get(kind, 0) for n in (b_next, o_next, t_next))
        text = text.replace(f'{kind}-000', f'{kind}-{highest:03}')
    lines = text.splitlines()
    head = next(i for i, line in enumerate(lines) if line.startswith('|---')) + 1
    lines[head:head] = sorted(chosen, key=lambda line: (ROW.fullmatch(line) or [''] * 4)[3])
    return '\n'.join(lines) + '\n'


def adopt(task: str, names: list[str]) -> str:
    before = kept('before')
    mine = before.get(task, {})
    if unknown := [n for n in names if n not in mine]:
        raise ValueError(f'{", ".join(unknown)} is not left out of {task}.')
    keep('before', before | {task: {n: v for n, v in mine.items() if n not in names}})
    return f'{", ".join(names)} count for {task} now. Reviews and checks have to see them.'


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


def reopen(task: str, onto: str) -> None:
    """The commits since onto become changes again and the task is in work, so that exactly this is reviewed and checked."""
    lines = (in_commit(onto, 'docs/sdlc/BACKLOG.md') or b'').decode().splitlines()
    was = [m for t in members_of(task) for line in lines if (m := ROW.fullmatch(line)) and m[1] == t]
    if done := parallel.git('reset', '--soft', onto).returncode:
        raise ValueError(f'Git could not take the commits back ({done}).')
    # What passed before did not pass on what is here now.
    keep('checks', {})
    now = [r[0] for r in rows()]
    if back := [m for m in was if m[1] not in now]:
        write([*rows(), *[[*m.groups()[:5], 'In work'] for m in back]])


# The gate before a commit.


def since() -> str:
    """What was pushed last. A new branch has no upstream yet, and a new repository has no origin."""
    for pushed in ('@{upstream}', 'origin/main', 'HEAD'):
        try:
            return rules.git('rev-parse', '--verify', pushed)[0].strip()
        except subprocess.CalledProcessError:
            continue
    raise ValueError('Git cannot say what was changed.')


def guarded(before: str) -> set[str]:
    """Files that never count as records: the gate and the instructions, as they are now and as they were at the merge base, and the two scripts
    of the gate whatever any table says. So no table can first be shortened to make a file one."""
    old = (in_commit(before, 'scripts/team.py') or b'').decode('utf-8', 'replace')
    return {*FLOOR, *team.GATE, *team.INSTRUCTIONS, *team.strings(old, 'GATE'), *team.strings(old, 'INSTRUCTIONS')}


def record(name: str, never: set[str] | None = None) -> bool:
    """A file that only tells about the work, however wide RECORDS gets."""
    return name.startswith(RECORDS) and name != GOVERNED and not any(rules.pattern(g).fullmatch(name) for g in (guarded(base()) if never is None else never))


def counted(names: set[str], before: str = '') -> list[str]:
    """Records are looked at only when a task changed nothing else. The backlog changes with every task."""
    never = guarded(before or base())
    return sorted(n for n in names if not record(n, never)) or sorted(names - {'docs/sdlc/BACKLOG.md'})


def lying() -> dict[str, str]:
    """What is changed and not committed, with its content."""
    changed = {*rules.git('diff', '--name-only', '--no-renames', '-z', 'HEAD'), *rules.git('ls-files', '-z', '--others', '--exclude-standard')}
    return {name: mark_of('', [name], on_disk) for name in sorted(changed)}


def others(task: str) -> set[str]:
    return {name for name, seen in kept('before').get(task, {}).items() if mark_of('', [name], on_disk) == seen}


def base() -> str:
    """Where this branch left what was pushed. Commits that others pushed since are not part of a task."""
    return ''.join(rules.git('merge-base', since(), 'HEAD')).strip()


def files(task: str) -> list[str]:
    """Everything that is not pushed yet, committed or not, without what lay there before the task."""
    changed = {*rules.git('diff', '--name-only', '--no-renames', '-z', base()), *rules.git('ls-files', '-z', '--others', '--exclude-standard')}
    return counted(changed - others(task))


def kept(what: str) -> Any:
    """before: what lay there at the first start of each task. checks: their last result. done: the mark that went through the gate last."""
    try:
        return json.loads(NOTES.read_text(encoding='utf-8')).get(what) or {}
    except (FileNotFoundError, ValueError):
        return {}


def keep(what: str, value: object) -> None:
    now = {name: kept(name) for name in ('before', 'checks', 'done', 'bundle')}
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


def bundle() -> dict:
    """The tasks that share one mark: {'lead': ID, 'members': [IDs]}, or nothing."""
    found = kept('bundle')
    return found if isinstance(found, dict) and found.get('members') else {}


def members_of(task: str) -> list[str]:
    now = bundle()
    return list(now['members']) if task in now.get('members', []) else [task]


def key_of(task: str) -> str:
    """What mark, reviews and the line “Gate:” carry. The key of a bundle names all its tasks, so no other task can ride on its mark."""
    return '+'.join(sorted(members_of(task)))


def anchor(task: str) -> str:
    """The task whose start counts for the files: the lead of a bundle."""
    return bundle()['lead'] if len(members_of(task)) > 1 else task


def area(path: str) -> str:
    parts = path.replace('\\', '/').casefold().split('/')
    return '/'.join(parts[: 3 if parts[0] in ('src', 'web') else 2 if parts[0] == 'docs' else 1])


def shares(one: list[str], other: list[str]) -> bool:
    return any(a == b or a.startswith(b + '/') or b.startswith(a + '/') for a in map(area, one) for b in map(area, other))


def join(task: str, paths: list[str]) -> str:
    """Take a related task into the bundle of the task in work. It refuses a fourth, a task of no common area, and one that is not free."""
    lead = bundle().get('lead') or working()
    members = members_of(lead)
    if task in members:
        raise ValueError(f'{task} is in the bundle already.')
    if len(members) >= BUNDLE:
        raise ValueError(f'A bundle holds {BUNDLE} tasks at most, and {", ".join(members)} are in it.')
    if task not in [r[0] for r in ready(rows(), parallel.held_elsewhere())]:
        raise ValueError(f'{task} is not free: it has to be open, held by nobody and wait for nothing.')
    if not paths:
        raise ValueError('Name the files or folders the task will change. Without them nobody can say that it shares an area.')
    paths = [parallel.spelled(p) for p in paths]
    claimed = parallel.claims()
    if not shares([p for m in members for p in claimed.get(m, {}).get('paths', [])], paths):
        raise ValueError(f'{task} shares no area with {", ".join(members)}. Tasks of different areas run in worktrees of their own.')
    parallel.claim(task, paths)
    mark(task, 'In work')
    parallel.note(task, 'start')
    keep('bundle', {'lead': lead, 'members': [*members, task]})
    return f'{task} is in the bundle of {lead}. Reviews and the check count for all of {", ".join([*members, task])} from now: review first, check last.'


def working() -> str:
    found = [r[0] for r in rows() if r[5] == 'In work']
    if found and (now := bundle()) and set(found) <= set(now['members']):
        return now['lead']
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
            good = re.search(rf'^[*`]*REVIEW {re.escape(task)} {seen} pass[*`]*\Z', text, re.M)
            found[agent.role] = (at, 'pass' if good else 'fail', agent.name)
    return {role: (result, name) for role, (_, result, name) in found.items()}


def checked(seen: str) -> dict:
    """What the checks said about exactly this."""
    last = kept('checks')
    return last if last.get('mark') == seen else {'mark': seen, 'passed': False, 'blocked': []}


def modes(names: list[str]) -> tuple[list[list[str]], list[str]]:
    """What scripts/check.py has to run for these files, and what cannot run here."""
    import dev_n8n  # It needs libraries that GitHub has not installed yet when it asks for “pushed”.

    found, blocked, hit = [['all']], [], lambda paths: any(n.startswith(paths) for n in names)
    if hit(LIVE):
        if dev_n8n.installed():
            found = [['all', '--live']]
        else:
            blocked.append('live tests of n8n')
            print('BLOCKED live n8n: it is not installed here. python scripts/dev_n8n.py install')
    if any(rules.pattern(g).fullmatch(n) for g in team.SPEED for n in names):
        found.append(['speed'])
    if hit(PACKAGE):
        found.append(['package'])
    return found, blocked


def check() -> bool:
    task = working()
    names, on, key = files(task), base(), key_of(task)
    seen = mark_of(key, names, on_disk)
    runs, blocked = modes(names)
    begun = time.monotonic()
    good = all(subprocess.run([sys.executable, 'scripts/check.py', *mode], cwd=ROOT).returncode == 0 for mode in runs)
    parallel.note(task, 'check', passed=good, seconds=round(time.monotonic() - begun, 1), bundle=len(members_of(task)))
    if mark_of(key, files(task), on_disk) != seen:
        raise ValueError('Files changed while the checks ran, so the result counts for nothing. Run them again.')
    keep('checks', {'mark': seen, 'passed': good, 'blocked': blocked, 'on': on})
    return good


def literal(source: str, name: str) -> dict:
    """A table of tables, as an earlier version of a file says it. Nothing is run."""
    try:
        for node in ast.parse(source).body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
                return ast.literal_eval(node.value)
    except (SyntaxError, ValueError):
        pass
    return {}


def word(n: ast.AST, own: set[str]) -> str:
    """One thing that a function says about its checks: a text without blanks, a table in capitals, or a call of another function of the same file.
    Else nothing."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str) and not any(c.isspace() for c in n.value):
        return n.value
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in own:
        return f'{n.func.id}()'
    name = n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else ''
    return name if len(name) > 1 and name.isupper() else ''


def facts(source: str, functions: Iterable[str]) -> dict[str, Counter[str]]:
    """What each named function of a source says about its checks, and how often. A refactor keeps it, a removed branch, call or case loses some.
    A function that is not there is missing, one that is bound again later in the file says nothing, and a broken source has none."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return {}
    defs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    own = {n.name for n in defs}
    bound = [
        x.id for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign)) for x in ast.walk(n) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)
    ]
    bound += [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
    found: dict[str, Counter[str]] = {}
    for node in defs:
        if node.name in functions:
            again = node.name in bound or [d.name for d in defs].count(node.name) > 1
            found[node.name] = Counter() if again else Counter(x for n in ast.walk(node) if (x := word(n, own)))
    return found


def narrowed(names: list[str], before: str, old_task: str) -> list[str]:
    """Checks that the change removes or narrows, as the key of the owner's yes. What is pinned is that of the merge base and of now together,
    so a change cannot first unpin what it removes. Adding a check or a test, or rewriting one with the same words, says nothing."""
    found = []
    was_table = literal(old_task, 'CHECKS')
    for name in sorted({*CHECKS, *was_table}):
        if name not in names or (old := in_commit(before, name)) is None:
            continue
        pinned = {*CHECKS.get(name, ()), *was_table.get(name, ())}
        new = (ROOT / name).read_text(encoding='utf-8') if (ROOT / name).is_file() else ''
        then, now = facts(old.decode('utf-8', 'replace'), pinned), facts(new, pinned)
        for function in sorted(then):
            if function not in now:
                found.append(f'removed-check:{name}:{function}')
            else:
                found += [f'narrowed-check:{name}:{function}:{x}' for x in sorted(then[function] - now[function])]
    # What is pinned may only grow, pair by pair: a list moved from one file to another unpins both.
    if 'scripts/task.py' in names:
        found += [
            f'removed-pin:{name}:{function}' for name, functions in sorted(was_table.items()) for function in functions if function not in CHECKS.get(name, ())
        ]
    return found


def weakened(names: list[str], before: str) -> list[str]:
    """What the change takes from the gate, as the key of the owner's yes. The tables that judge are those of the merge base and of now together,
    so a change cannot first remove what would have caught it."""
    found = []
    old_task = (in_commit(before, 'scripts/task.py') or b'').decode('utf-8', 'replace')
    old_team = (in_commit(before, 'scripts/team.py') or b'').decode('utf-8', 'replace')
    instructions = {*team.INSTRUCTIONS, *team.strings(old_team, 'INSTRUCTIONS')}
    for name in names:
        if any(rules.pattern(g).fullmatch(name) for g in instructions):
            found.append(f'instruction:{name}')
    for now_table, was_table, grows in ((PROTECT, literal(old_task, 'PROTECT'), True), (EXEMPT, literal(old_task, 'EXEMPT'), False)):
        for name in {*now_table, *was_table}:
            if name not in names or (old := in_commit(before, name)) is None:
                continue
            new = (ROOT / name).read_text(encoding='utf-8') if (ROOT / name).is_file() else ''
            for t in sorted({*now_table.get(name, ()), *was_table.get(name, ())}):
                then, now = team.strings(old.decode('utf-8', 'replace'), t), team.strings(new, t)
                found += [f'{"removed" if grows else "added"}:{name}:{t}:{v}' for v in sorted(then - now if grows else now - then)]
    return found + narrowed(names, before, old_task)


def owner_said(task: str) -> dict[str, str]:
    # Under the key of the bundle: a task that joins later needs a yes of its own.
    return parallel._load('owner-yes').get(key_of(task), {})


def yes(task: str, what: str, reason: str) -> str:
    if task not in [r[0] for r in rows()] and task not in bundle().get('members', []):
        raise ValueError(f'{task} is not in the backlog.')
    if not reason.strip():
        raise ValueError('The yes of the owner is kept with its reason.')
    now, key = parallel._load('owner-yes'), key_of(task)
    parallel._save('owner-yes', now | {key: {**now.get(key, {}), what: cell(reason)}})
    return f'The owner said yes to {what} for {task}.'


def missing(task: str, accept: bool = False) -> list[str]:
    lead, key = anchor(task), key_of(task)
    names = files(lead)
    if not names:
        return ['nothing was changed']
    seen = mark_of(key, names, on_disk)
    said, now = reviews(key, seen, names), checked(seen)
    found = [f'{role} refused it ({agent})' for role, (result, agent) in said.items() if result == 'fail']
    # The reviewers of the gate come from the merge base too, so a change cannot first remove who looks at it.
    needed = team.reviewers(names)
    if (old := in_commit(base(), 'scripts/team.py')) is not None:
        needed |= {r: why for r, why in team.reviewers(names, team.tables_at(old.decode('utf-8', 'replace'))).items() if r not in needed}
    # What work costs that grows with the data is measured. The performance engineer is asked when the numbers are not enough.
    found += [f'{r} has not looked at it' for r in (needed or ['code-reviewer']) if r != 'performance-engineer' and r not in said]
    found += [
        f'needs the yes of the owner, who records it: python scripts/task.py yes {lead} "{w}" <reason>'
        for w in weakened(names, base())
        if w not in owner_said(lead)
    ]
    if not now['passed']:
        found.append('the checks have not passed: python scripts/task.py check')
    if not accept:
        found += [f'blocked and not verified: {b}. Make it possible, or accept it with --blocked and a line in the backlog' for b in now['blocked']]
    return found + rules.problems(rules.load()) + team.problems(team.load()) + verify(task)


def done(task: str, accept: bool) -> str:
    working()
    if task not in [r[0] for r in rows() if r[5] == 'In work']:
        raise ValueError(f'{task} is not in work.')
    if found := missing(task, accept):
        raise ValueError('Not yet:\n' + '\n'.join(found))
    names, key = files(anchor(task)), key_of(task)
    seen = mark_of(key, names, on_disk)
    who = ', '.join(f'{role} ({agent})' for role, (_, agent) in sorted(reviews(key, seen, names).items()))
    mark(task, '')
    keep('done', seen)
    parallel.note(task, 'done', files=len(names), main=parallel.in_main())
    # A worktree holds its task until it is on main. The main checkout commits and pushes at once.
    if parallel.in_main():
        parallel.release(task)
    blocked = checked(seen)['blocked']
    return f'Commit with {task} in the first line and these at the end, then push:\nGate: {key} {seen}\nReviewed-by: {who}' + (
        f'\nNot-verified: {", ".join(blocked)}' if blocked else ''
    )


def pushed(base: str, commit: str = 'HEAD', known: str = '') -> str:
    """Why the commits since base must not be there. It reads only what is committed, so it says the same here and on GitHub.
    known is the mark that went through the gate on this computer, which GitHub cannot see."""
    try:
        changed = rules.git('diff', '--name-only', '--no-renames', '-z', base, commit)
    except subprocess.CalledProcessError:
        return f'Git does not know {base} here, so nobody can say what is new. Fetch first.'
    names = counted({*changed}, base)
    never = guarded(base)
    if all(record(n, never) for n in names):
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
    lines = [here(), f'{key_of(task)}, mark {mark_of(key_of(task), names, on_disk)}, {len(names)} files']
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
            case ['start', task, *paths]:
                if other := [r[0] for r in rows() if r[5] == 'In work' and r[0] != task]:
                    raise ValueError(f'{other[0]} is in work here. Finish it or block it, or take a worktree of its own.')
                if task not in [r[0] for r in rows()]:
                    raise ValueError(f'{task} is not in the backlog.')
                if bundle() and not {r[0] for r in rows() if r[5] == 'In work'} & set(bundle()['members']):
                    keep('bundle', {})
                parallel.claim(task, paths)
                if not paths and not parallel.claims()[task]['paths']:
                    print('No paths were given, so no file is kept from other tasks.')
                mark(task, 'In work')
                parallel.note(task, 'start')
                # What the task itself left when it was put aside is still its own. Tasks that are finished are forgotten.
                keep('before', {r[0]: kept('before').get(r[0], {}) for r in rows() if r[0] in kept('before')} | {task: kept('before').get(task, lying())})
            case ['bundle', task, *paths]:
                print(join(task, paths))
            case ['block', task, *reason] if reason:
                held = parallel.claims().get(task)
                if held and held['where'] != str(ROOT) and parallel.live(held):
                    raise ValueError(f'{task} is held by {held["where"]}. Block it there.')
                mark(task, f'Blocked: {cell(" ".join(reason))}')
                parallel.note(task, 'block')
                # A worktree keeps it until the line is on main, or the reason would never arrive there.
                if parallel.in_main():
                    parallel.release(task)
                else:
                    print(f'Then python scripts/parallel.py integrate {task}: only this line goes to main, unfinished files stay here.')
            case ['ready']:
                for r in ready(rows(), parallel.held_elsewhere())[:15]:
                    print(f'{r[0]} {r[2]} {r[1]}: {r[3][:150]}')
            case ['adopt', task, *names] if names:
                print(adopt(task, names))
            case ['merge-backlog', base, ours, theirs]:
                read = [Path(p).read_text(encoding='utf-8') for p in (base, ours, theirs)]
                try:
                    text = merged(*read)
                except ValueError:
                    # Both sides stay in the file, so that a join by hand loses neither.
                    both = f'<<<<<<< ours\n{read[1]}=======\n{read[2]}>>>>>>> theirs\n'
                    Path(ours).write_text(both, encoding='utf-8', newline='\n')
                    raise
                Path(ours).write_text(text, encoding='utf-8', newline='\n')
            case ['state']:
                print(state())
            case ['check']:
                return 0 if check() else 1
            case ['done', task, *more] if more in ([], ['--blocked']):
                print(done(task, bool(more)))
            case ['yes', task, what, *reason] if reason:
                print(yes(task, what, ' '.join(reason)))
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
