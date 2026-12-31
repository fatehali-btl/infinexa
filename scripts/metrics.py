"""What the board and the report of scripts/parallel.py say: how far each task is, its reviews, its times and what the computer has free.

Everything comes from records that are there anyway: claims, the notes of the scripts, the gate of each worktree and what Claude Code wrote
down about its agents. No AI is asked, and no text of a conversation is shown. What was not recorded is left out, never guessed.
"""

import contextlib
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

import parallel
import usage

# A record that was written this recently is taken for an agent at work.
AWAKE = 900


def free_gb() -> float:
    """Free memory in GB, or -1 where it cannot be asked."""
    if sys.platform == 'win32':
        import win32api

        return round(win32api.GlobalMemoryStatusEx()['AvailPhys'] / 2**30, 1)
    with contextlib.suppress(OSError, ValueError):
        return round(os.sysconf('SC_AVPHYS_PAGES') * os.sysconf('SC_PAGE_SIZE') / 2**30, 1)
    return -1


def _agents() -> list[usage.Agent]:
    """Of the main checkout and of every worktree, also of those that are gone: a session writes under the folder that it began in."""
    main = parallel.main_checkout()
    worktrees = main.parent / f'{main.name}-Worktrees'
    known = {e['task'] for e in parallel.events()} | {*parallel.claims()} | ({p.name for p in worktrees.iterdir()} if worktrees.is_dir() else set())
    return usage.agents(also=(main, *(worktrees / task for task in sorted(known))))


def _verdicts(agent: usage.Agent, task: str) -> list[tuple[str, str]]:
    """The mark and the word of each answer that ends as a review of the task."""
    found = (re.search(rf'^[*`]*REVIEW {re.escape(task)} (\w{{16}}) (pass|fail)[*`]*\Z', text, re.M) for _, text in agent.answers)
    return [(m[1], m[2]) for m in found if m]


def _named(agent: usage.Agent) -> set[str]:
    """The tasks that it was told of."""
    return {x for x in agent.about if '-' in x}


def _of(agents: list[usage.Agent], task: str) -> list[usage.Agent]:
    """Who worked on this task: it reviewed it, or it was told of no other one."""
    return [a for a in agents if _verdicts(a, task) or _named(a) == {task}]


def reviews(task: str, state: str, agents: list[usage.Agent], now: float) -> str:
    """Who passed, refused, is at work or is still to be asked. state is what task.py state says in the worktree of the task."""
    mark = re.search(r'^((?:TASK|BUG)-\d{3,}(?:\+(?:TASK|BUG)-\d{3,})*), mark (\w{16}),', state, re.M)
    if not mark or task not in mark[1].split('+'):
        return ''
    # A bundle is reviewed under the key of all its tasks.
    task, mark = mark[1], ('', mark[2])
    queued = re.findall(r'^- ([\w-]+) has not looked at it$', state, re.M)
    refused = re.findall(r'^- ([\w-]+) refused it', state, re.M)
    passed = sorted({a.role for a in agents if a.role and (mark[1], 'pass') in _verdicts(a, task)} - {*queued, *refused})
    # Asked about exactly these files and not answered yet. Also a role that the gate does not ask for.
    at_work = set()
    for a in agents:
        with contextlib.suppress(OSError):
            if a.role and mark[1] in a.about and mark[1] not in [m for m, _ in _verdicts(a, task)] and now - a.path.stat().st_mtime < AWAKE:
                at_work.add(a.role)
    running = sorted(at_work)
    passed, refused = [r for r in passed if r not in at_work], [r for r in refused if r not in at_work]
    said = (('passed', passed), ('refused', refused), ('running', running), ('queued', [r for r in queued if r not in running]))
    return '; '.join(f'{what} {", ".join(roles)}' for what, roles in said if roles)


def _sum(events: list[dict], event: str) -> float:
    return sum(e.get('seconds', 0) for e in events if e['event'] == event)


def times(task: str, events: list[dict], agents: list[usage.Agent]) -> str:
    theirs = _of(agents, task)
    written = 0
    for a in theirs:
        with contextlib.suppress(OSError):
            written += sum(model['output_tokens'] for model in usage.measure(a.path).values())
    mine = [e for e in events if e['task'] == task]
    found = []
    if any(e['event'] == 'check' for e in mine):
        # The time from the start to the end of each run: its parts run side by side, so their sum would be too high.
        found.append(f'checks {_sum(mine, "check") / 60:.1f} min')
    else:
        found.append('no check times recorded')
    if any(e['event'] == 'wait' for e in mine):
        found.append(f'waited {_sum(mine, "wait") / 60:.1f} min for others')
    found.append(f'{len(theirs)} agents, {sum(a.busy for a in theirs) / 60:.0f} min, {written:,} tokens written')
    free = [e['free_gb'] for e in mine if e.get('free_gb', -1) >= 0]
    return ', '.join(found + ([f'least free memory {min(free)} GB'] if free else []))


def _state_of(where: Path) -> str:
    """Asked of the gate of the worktree itself, so that nothing is judged twice. That runs the script of its branch, which its own session runs
    anyway. It writes nothing."""
    env = {**os.environ, 'PYTHONUTF8': '1', 'GIT_OPTIONAL_LOCKS': '0'}
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        command = [sys.executable, 'scripts/task.py', 'state']
        return subprocess.run(command, cwd=where, env=env, capture_output=True, text=True, encoding='utf-8', timeout=60, check=False).stdout
    return ''


def _heavy() -> str:
    try:
        with parallel.locked('heavy', wait=False):
            return 'free'
    except ValueError:
        return 'busy'


def board() -> str:
    main = parallel.main_checkout()
    lines = [
        f'Room for {parallel.capacity()} tasks at the same time.',
        f'Free: {free_gb()} GB memory, {shutil.disk_usage(main).free / 2**30:.0f} GB disk. {os.cpu_count()} processors. Heavy checks: {_heavy()}.',
    ]
    claims = sorted(parallel.claims().items())
    if not claims:
        return '\n'.join(lines) + ' None is taken.'
    events, agents, now = parallel.events(), _agents(), time.time()
    for task, one in claims:
        where = Path(one['where'])
        alive = parallel.live(one)
        state = parallel.stage(task, where) if alive else 'worktree is gone, the task is free'
        hours = (now - one['at']) / 3600
        lines.append(f'{task:10} {state:34} {hours:5.1f} h  {where}' + (f'  [{", ".join(one["paths"])}]' if one['paths'] else ''))
        if alive and (where / '.git').exists():
            if said := reviews(task, _state_of(where), agents, now):
                lines.append(f'           reviews: {said}')
            lines.append(f'           {times(task, events, agents)}')
    return '\n'.join(lines)


def wall(spans: list[tuple[float, float]]) -> float:
    """The time in which at least one of them ran."""
    total, end = 0.0, 0.0
    for begun, ended in sorted(spans):
        total += max(0.0, ended - max(begun, end))
        end = max(end, ended)
    return total


def spans(events: list[dict]) -> dict[str, list[tuple[float, float]]]:
    """The times in which each finished task was held. Finished is what was integrated, or done in the main checkout. A pause after a block or
    a release does not count."""
    held: dict[str, list[tuple[float, float]]] = {}
    since: dict[str, float] = {}
    finished = set()
    for e in events:
        task, event = e['task'], e['event']
        end = event == 'integrate' or (event == 'done' and e.get('main'))
        if event in ('claim', 'start'):
            since.setdefault(task, e['at'])
        elif (end or event in ('block', 'release')) and task in since:
            held.setdefault(task, []).append((since.pop(task), e['at']))
        if end:
            finished.add(task)
    return {task: times for task, times in held.items() if task in finished}


def bundled(events: list[dict]) -> str:
    """The time of the checks of bundles against what the same number of separate tasks took."""
    runs = [e for e in events if e['event'] == 'check' and e.get('seconds') is not None]
    one = [e['seconds'] for e in runs if e.get('bundle', 1) <= 1]
    together = [e for e in runs if e.get('bundle', 1) > 1]
    if not together:
        return 'Bundles: none has been checked yet.'
    spent = sum(e['seconds'] for e in together) / 60
    tasks = sum(e['bundle'] for e in together)
    line = f'Bundles: {len(together)} check runs for {tasks} tasks took {spent:.1f} min'
    if not one:
        return line + '. No separate task has a check time to compare with.'
    median = statistics.median(one) / 60
    return line + f'; one check run of a separate task takes {median:.1f} min at the median, so {tasks} separate tasks about {median * tasks:.1f} min.'


def report() -> str:
    events, agents = parallel.events(), _agents()
    found = spans(events)
    lines = ['Recorded while finished tasks were held:']
    for task, held in sorted(found.items()):
        lines.append(f'  {task}: {sum(b - a for a, b in held) / 3600:.1f} h, {times(task, events, agents)}')
    if found:
        single, together = sum(b - a for held in found.values() for a, b in held), wall([x for held in found.values() for x in held])
        factor = single / together if together else 1
        lines.append(f'  {len(found)} tasks: {single / 3600:.1f} h one after the other, {together / 3600:.1f} h as they ran, factor {factor:.2f}.')
        lines.append('  Waiting for each other is in these hours, so one alone would have been quicker than its line says.')
    else:
        lines.append('  No finished task has its times yet.')
    lines.append(bundled(events))
    parts: dict[str, list[float]] = {}
    for e in events:
        if e['event'] == 'part' and e.get('passed'):
            parts.setdefault(e['name'], []).append(e['seconds'])
    if parts:
        lines.append('Checks that passed, median seconds: ' + ', '.join(f'{n} {statistics.median(v):.0f} ({len(v)}x)' for n, v in sorted(parts.items())))
    reviewed: dict[str, list[tuple[str, float]]] = {}
    for a in agents:
        for task in _named(a):
            if said := _verdicts(a, task):
                reviewed.setdefault(task, []).extend((word, a.busy / len(said)) for _, word in said)
    if reviewed:
        count = [len(v) for v in reviewed.values()]
        refused = sum(word == 'fail' for v in reviewed.values() for word, _ in v)
        minutes = statistics.median(sum(seconds for _, seconds in v) / 60 for v in reviewed.values())
        lines.append(
            f'Reviews on record, also from before: {len(reviewed)} tasks, {sum(count)} verdicts, {refused} refusals, '
            f'median {statistics.median(count):.0f} verdicts and {minutes:.0f} reviewer minutes for each task.'
        )
    return '\n'.join(lines)
