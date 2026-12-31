"""Several tasks at once: who holds what, numbers that are given once, one heavy run at a time, and a backlog that two tasks change."""

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import parallel
import rules
import task
import usage

HEAD = '| Task | Kind | P | What | Accepted when | State |\n|---|---|---|---|---|---|\n'
NEXT = 'The next free: TASK-010 and BUG-005 <!-- next -->\n'


def backlog(*rows: str, numbers: str = NEXT) -> str:
    return f'# Backlog\n\n{numbers}\n{HEAD}' + ''.join(f'{r}\n' for r in rows) + '\n## Done\n'


def row(ident: str, priority: str = 'P2', state: str = 'Open', what: str = 'x') -> str:
    return f'| {ident} | change | {priority} | {what} | it works | {state} |'


@pytest.fixture
def shared(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / 'shared'
    folder.mkdir()
    monkeypatch.setattr(parallel, 'shared', lambda: folder)
    return folder


def test_a_task_is_held_by_one_worktree_until_its_worktree_is_gone(shared, tmp_path):
    one, other = tmp_path / 'one', tmp_path / 'other'
    one.mkdir(), other.mkdir()
    parallel.claim('TASK-001', ['src/a.py'], str(one))
    with pytest.raises(ValueError, match='is held by'):
        parallel.claim('TASK-001', [], str(other))
    parallel.claim('TASK-001', [], str(one))
    one.rmdir()
    parallel.claim('TASK-001', [], str(other))
    assert parallel.claims()['TASK-001']['where'] == str(other)


def test_two_tasks_never_work_on_the_same_files(shared, tmp_path):
    one, other = tmp_path / 'one', tmp_path / 'other'
    one.mkdir(), other.mkdir()
    parallel.claim('TASK-001', ['src/infinexa/app', 'web/src/App.tsx'], str(one))
    for wanted in (['src/infinexa/app/context.py'], ['web/src/App.tsx'], ['src/infinexa']):
        with pytest.raises(ValueError, match='works on'):
            parallel.claim('TASK-002', wanted, str(other))
    parallel.claim('TASK-002', ['src/infinexa/domain', 'web/src/pages'], str(other))


def test_a_released_task_is_free(shared, tmp_path):
    parallel.claim('TASK-001', [])
    parallel.release('TASK-001')
    assert parallel.claims() == {}


def test_a_number_is_given_to_one_task_only(shared):
    assert [parallel.number('TASK', 10), parallel.number('TASK', 10), parallel.number('BUG', 5), parallel.number('TASK', 30)] == [10, 11, 5, 30]


def test_only_one_process_runs_the_heavy_checks_at_a_time(shared):
    ask = 'import sys\nsys.path.insert(0, sys.argv[1])\nimport parallel\nfrom pathlib import Path\nparallel.shared = lambda: Path(sys.argv[2])\n'
    ask += 'try:\n    with parallel.locked("heavy", wait=False):\n        print("got it")\nexcept ValueError:\n    print("busy")\n'
    other = [sys.executable, '-c', ask, str(Path(parallel.__file__).parent), str(shared)]
    with parallel.locked('heavy'):
        assert subprocess.run(other, capture_output=True, text=True, check=True).stdout.strip() == 'busy'
    assert subprocess.run(other, capture_output=True, text=True, check=True).stdout.strip() == 'got it'


def test_two_tasks_that_change_the_backlog_join_by_their_numbers():
    base = backlog(row('TASK-001'), row('TASK-002'))
    ours = backlog(row('TASK-002'), row('TASK-010'), numbers=NEXT.replace('TASK-010', 'TASK-011'))
    theirs = backlog(row('TASK-001', state='In work'), row('TASK-002'), row('BUG-005', 'P1'), numbers=NEXT.replace('BUG-005', 'BUG-006'))
    with pytest.raises(ValueError, match='Both changed TASK-001'):
        task.merged(base, ours, theirs)
    theirs = backlog(row('TASK-001'), row('TASK-002'), row('BUG-005', 'P1'), numbers=NEXT.replace('BUG-005', 'BUG-006'))
    found = task.merged(base, ours, theirs)
    assert [r for r in found.splitlines() if task.ROW.fullmatch(r)] == [row('BUG-005', 'P1'), row('TASK-002'), row('TASK-010')]
    assert 'TASK-011 and BUG-006' in found and '## Done' in found


def test_a_task_that_waits_for_another_or_is_held_is_not_ready():
    rows = [
        ['TASK-001', 'change', 'P2', 'x', 'y', 'Open'],
        ['TASK-002', 'change', 'P2', 'After TASK-001. x', 'y', 'Open'],
        ['TASK-003', 'change', 'P2', 'After TASK-000. x', 'y', 'Open'],
        ['TASK-004', 'change', 'P2', 'x', 'y', 'Blocked: money'],
        ['TASK-005', 'change', 'P2', 'x', 'y', 'Open'],
    ]
    assert [r[0] for r in task.ready(rows, {'TASK-005'})] == ['TASK-001', 'TASK-003']


def test_adopting_a_file_only_adds_to_what_is_reviewed(tmp_path, monkeypatch):
    monkeypatch.setattr(task, 'NOTES', tmp_path / 'gate.json')
    task.keep('before', {'TASK-001': {'a.py': 'seen', 'b.py': 'seen'}})
    task.adopt('TASK-001', ['a.py'])
    assert task.kept('before') == {'TASK-001': {'b.py': 'seen'}}
    with pytest.raises(ValueError, match='not left out'):
        task.adopt('TASK-001', ['a.py'])


def test_links_are_taken_away_without_what_they_lead_to(tmp_path):
    source, target = tmp_path / 'source', tmp_path / 'worktree' / '.venv'
    source.mkdir()
    (source / 'kept').write_text('x')
    parallel.link(source, target)
    assert (target / 'kept').read_text() == 'x'
    parallel.unlink(target)
    assert not target.exists() and (source / 'kept').read_text() == 'x'


def test_a_path_is_the_same_however_it_is_typed(shared, tmp_path):
    one, other = tmp_path / 'one', tmp_path / 'other'
    one.mkdir(), other.mkdir()
    parallel.claim('TASK-001', ['src/app'], str(one))
    for wanted in ('src\\app\\x.py', './src/app/x.py', 'SRC/App', 'web/../src/app', str(rules.ROOT / 'src/app/x.py')):
        with pytest.raises(ValueError, match='works on'):
            parallel.claim('TASK-002', [wanted], str(other))
    for wanted in ('.', '../x', tmp_path.anchor + 'elsewhere'):
        with pytest.raises(ValueError, match='not a file or folder inside'):
            parallel.claim('TASK-002', [wanted], str(other))


def test_no_more_tasks_are_taken_than_the_computer_has_room_for(shared, tmp_path):
    one, other = tmp_path / 'one', tmp_path / 'other'
    one.mkdir(), other.mkdir()
    parallel.claim('TASK-001', [], str(one), most=1)
    with pytest.raises(ValueError, match='at the same time'):
        parallel.claim('TASK-002', [], str(other), most=1)


# The rows of the two tasks lie apart, so that Git joins what each takes out without the driver of the real project.
ROWS = backlog(row('TASK-001'), row('TASK-003'), row('TASK-004'), row('TASK-002'))
# Fails once two tasks have each added their file: they only break together.
CHECKS = 'import pathlib, sys\nsys.exit(pathlib.Path("a.txt").exists() and pathlib.Path("b.txt").exists() and pathlib.Path("break").exists())\n'


def git(place, *args) -> str:
    done = subprocess.run(['git', *args], cwd=place, check=True, capture_output=True, text=True)
    return done.stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A repository with its own origin, and a way to work in one of its worktrees as the task there would."""
    origin, main = tmp_path / 'origin.git', tmp_path / 'project'
    git(tmp_path, 'init', '-q', '--bare', '-b', 'main', str(origin))
    git(tmp_path, 'clone', '-q', str(origin), str(main))
    git(main, 'config', 'user.name', 't')
    git(main, 'config', 'user.email', 't@example.com')
    files = {'.gitignore': '.work/\n.venv\n', 'docs/sdlc/BACKLOG.md': ROWS, 'scripts/check.py': CHECKS, 'shared.txt': '1\n2\n3\n4\n5\n6\n7\n'}
    for name, text in files.items():
        (main / name).parent.mkdir(parents=True, exist_ok=True)
        (main / name).write_text(text, encoding='utf-8', newline='\n')
    git(main, 'add', '.')
    git(main, 'commit', '-qm', 'first')
    git(main, 'push', '-q', 'origin', 'HEAD:main')
    (main / '.venv').mkdir()
    (main / '.venv/kept').write_text('x')

    def enter(place):
        monkeypatch.setattr(rules, 'ROOT', place)
        monkeypatch.setattr(task, 'ROOT', place)
        monkeypatch.setattr(task, 'NOTES', place / '.work/team/gate.json')

    enter(main)
    monkeypatch.setattr(parallel, 'capacity', lambda: 3)
    # The board reads what Claude Code wrote down, and a test never reads that of this computer.
    monkeypatch.setattr(usage, 'sessions', lambda *_: [])

    def begin(ident):
        enter(main)
        parallel.new(ident)
        where = tmp_path / 'project-Worktrees' / ident
        enter(where)
        return where

    return main, origin, begin, enter


def finish(where, ident, files):
    """What done and the commit leave behind, without the reviews that test_task.py covers."""
    for name, text in files.items():
        (where / name).parent.mkdir(parents=True, exist_ok=True)
        (where / name).write_text(text, encoding='utf-8', newline='\n')
    names, on = task.files(ident), task.base()
    seen = task.mark_of(ident, names, task.on_disk)
    task.keep('checks', {'mark': seen, 'passed': True, 'blocked': [], 'on': on})
    task.mark(ident, '')
    task.keep('done', seen)
    git(where, 'add', '.')
    git(where, 'commit', '-qm', f'{ident} x\n\nGate: {ident} {seen}')


def test_what_another_task_pushed_is_not_part_of_this_one(world):
    _, _, begin, enter = world
    one, other = begin('TASK-001'), begin('TASK-002')
    enter(one)
    (one / 'a.txt').write_text('a')
    seen = task.mark_of('TASK-001', task.files('TASK-001'), task.on_disk)
    enter(other)
    finish(other, 'TASK-002', {'b.txt': 'b'})
    parallel.integrate('TASK-002')
    enter(one)
    assert task.files('TASK-001') == ['a.txt']
    assert task.mark_of('TASK-001', task.files('TASK-001'), task.on_disk) == seen


def test_what_happens_to_a_task_is_noted_up_to_main(world):
    _, _, begin, _ = world
    finish(begin('TASK-001'), 'TASK-001', {'a.txt': 'a'})
    parallel.integrate('TASK-001')
    assert [(e['task'], e['event']) for e in parallel.events()] == [('TASK-001', 'claim'), ('TASK-001', 'integrate')]


def test_checks_that_failed_after_main_moved_run_again_and_nothing_is_pushed(world):
    _, origin, begin, enter = world
    one, other = begin('TASK-001'), begin('TASK-002')
    enter(one)
    finish(one, 'TASK-001', {'a.txt': 'a', 'break': ''})
    enter(other)
    finish(other, 'TASK-002', {'b.txt': 'b'})
    parallel.integrate('TASK-002')
    enter(one)
    # A record of a failed run on this main must not count as a pass.
    task.keep('checks', task.kept('checks') | {'passed': False, 'on': git(one, 'rev-parse', 'origin/main')})
    with pytest.raises(ValueError, match='checks fail'):
        parallel.integrate('TASK-001')
    assert task.working() == 'TASK-001' and sorted(task.files('TASK-001')) == ['a.txt', 'break']
    assert task.kept('checks') == {}
    with pytest.raises(ValueError, match='Commit first'):
        parallel.integrate('TASK-001')
    assert 'a.txt' not in git(origin, 'ls-tree', '--name-only', 'main').split()


def test_main_moved_only_by_a_record_is_no_reason_to_check_again(world):
    _, origin, begin, enter = world
    one, other = begin('TASK-001'), begin('TASK-002')
    enter(one)
    # Its checks would fail now, so a push shows that none ran.
    finish(one, 'TASK-001', {'a.txt': 'a', 'break': ''})
    enter(other)
    finish(other, 'TASK-002', {'docs/sdlc/BACKLOG.md': ROWS + '| a line |\n', 'docs/progress/NOTE.md': 'n'})
    parallel.integrate('TASK-002')
    enter(one)
    # The words of a commit decide nothing, only its files.
    parallel.integrate('TASK-001')
    assert 'a.txt' in git(origin, 'ls-tree', '--name-only', 'main').split()


def test_main_moved_by_code_and_a_record_is_checked_again(world):
    _, origin, begin, enter = world
    one, other = begin('TASK-001'), begin('TASK-002')
    enter(one)
    finish(one, 'TASK-001', {'a.txt': 'a', 'break': ''})
    enter(other)
    finish(other, 'TASK-002', {'docs/sdlc/BACKLOG.md': ROWS + '| a line |\n', 'b.txt': 'b'})
    parallel.integrate('TASK-002')
    enter(one)
    with pytest.raises(ValueError, match='checks fail'):
        parallel.integrate('TASK-001')
    assert 'a.txt' not in git(origin, 'ls-tree', '--name-only', 'main').split()


def test_what_git_cannot_compare_counts_as_code(world):
    assert not parallel._only_records('', 'HEAD')
    assert not parallel._only_records('0' * 40, 'HEAD')


def test_a_task_whose_files_main_changed_too_is_in_work_again(world):
    _, origin, begin, enter = world
    one, other = begin('TASK-001'), begin('TASK-002')
    enter(one)
    finish(one, 'TASK-001', {'shared.txt': 'one\n2\n3\n4\n5\n6\n7\n'})
    enter(other)
    finish(other, 'TASK-002', {'shared.txt': '1\n2\n3\n4\n5\n6\nseven\n'})
    parallel.integrate('TASK-002')
    enter(one)
    with pytest.raises(ValueError, match='in work again'):
        parallel.integrate('TASK-001')
    assert task.working() == 'TASK-001' and task.files('TASK-001') == ['shared.txt']
    assert (one / 'shared.txt').read_text().split() == ['one', '2', '3', '4', '5', '6', 'seven']
    assert git(origin, 'log', '-1', '--format=%s', 'main') == 'TASK-002 x'


def test_a_worktree_goes_once_its_work_is_on_main_and_the_dependencies_stay(world):
    main, _, begin, enter = world
    where = begin('TASK-001')
    assert (where / '.venv/kept').is_file()
    finish(where, 'TASK-001', {'a.txt': 'a'})
    enter(main)
    with pytest.raises(ValueError, match='not on main'):
        parallel.remove('TASK-001')
    enter(where)
    parallel.integrate('TASK-001')
    enter(main)
    parallel.remove('TASK-001')
    assert not where.exists() and (main / '.venv/kept').read_text() == 'x' and parallel.claims() == {}


def test_a_refused_join_keeps_both_backlogs(tmp_path):
    paths = [tmp_path / n for n in ('base', 'ours', 'theirs')]
    for path, state in zip(paths, ('Open', 'In work', 'Blocked: x'), strict=True):
        path.write_text(backlog(row('TASK-001', state=state)), encoding='utf-8')
    assert task.main(['merge-backlog', *map(str, paths)]) == 1
    assert 'In work' in paths[1].read_text(encoding='utf-8') and 'Blocked: x' in paths[1].read_text(encoding='utf-8')


def test_removing_a_worktree_never_deletes_through_a_link_that_somebody_left_in_it(world, tmp_path):
    main, _, begin, enter = world
    where = begin('TASK-001')
    finish(where, 'TASK-001', {'a.txt': 'a'})
    parallel.integrate('TASK-001')
    precious = tmp_path / 'precious'
    precious.mkdir()
    (precious / 'kept').write_text('x')
    # In an ignored folder, deep down: git status does not show it.
    parallel.link(precious, where / '.work/a/b/deep')
    enter(main)
    parallel.remove('TASK-001')
    assert not where.exists() and (precious / 'kept').read_text() == 'x' and (main / '.venv/kept').read_text() == 'x'


def test_a_worktree_is_not_removed_while_it_is_the_only_home_of_a_file(world):
    _, _, begin, enter = world
    main = world[0]
    where = begin('TASK-001')
    finish(where, 'TASK-001', {'a.txt': 'a'})
    parallel.integrate('TASK-001')
    exclude = main / '.git/info/exclude'
    exclude.write_text('notes.db\n')
    (where / 'notes.db').write_text('mine')
    enter(main)
    with pytest.raises(ValueError, match='only in'):
        parallel.remove('TASK-001')
    assert (where / 'notes.db').is_file() and (where / '.venv/kept').is_file()


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows holds a folder that a program stands in')
def test_a_worktree_that_a_program_stands_in_is_left_whole(world):
    main, _, begin, enter = world
    where = begin('TASK-001')
    finish(where, 'TASK-001', {'a.txt': 'a'})
    parallel.integrate('TASK-001')
    enter(main)
    stands = subprocess.Popen([sys.executable, '-c', 'print(1, flush=True); input()'], cwd=where, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        stands.stdout.readline()
        with pytest.raises(ValueError, match='still uses'):
            parallel.remove('TASK-001')
        assert (where / '.git').is_file() and (where / 'a.txt').is_file() and (where / '.venv/kept').is_file()
    finally:
        stands.communicate(b'\n')
    parallel.remove('TASK-001')
    assert not where.exists()


def test_a_blocked_task_of_a_worktree_reaches_main(world):
    _, origin, begin, _ = world
    where = begin('TASK-001')
    assert task.main(['block', 'TASK-001', 'needs an account']) == 0
    assert parallel.claims()['TASK-001']['where'] == str(where)
    parallel.integrate('TASK-001')
    assert 'needs an account' in git(origin, 'show', 'main:docs/sdlc/BACKLOG.md') and parallel.claims() == {}


def test_nothing_committed_is_nothing_to_integrate(world):
    _, _, begin, _ = world
    begin('TASK-001')
    with pytest.raises(ValueError, match='nothing to integrate'):
        parallel.integrate('TASK-001')
    assert 'TASK-001' in parallel.claims()


def test_only_the_worktree_that_holds_a_task_blocks_it(world):
    main, _, begin, enter = world
    where = begin('TASK-001')
    enter(main)
    assert task.main(['block', 'TASK-001', 'x']) == 1
    with pytest.raises(ValueError, match='is held by'):
        parallel.release('TASK-001')
    assert parallel.claims()['TASK-001']['where'] == str(where)
    assert 'taken' in parallel.board() or 'in development' in parallel.board()


def test_a_broken_record_of_claims_is_never_taken_for_empty(shared, tmp_path):
    (shared / 'claims.json').write_text('')
    with pytest.raises(ValueError, match='cannot be read'):
        parallel.claim('TASK-001', [], str(tmp_path))
    assert (shared / 'claims.json').read_text() == ''


def test_only_an_id_of_a_task_gets_a_worktree(shared):
    for wrong in ('upkeep', '..', 'TASK-1'):
        with pytest.raises(ValueError, match='not the ID'):
            parallel.new(wrong)


@pytest.mark.parametrize('committed', [False, True])
def test_a_task_blocked_with_half_done_work_reaches_main_without_that_work(world, committed):
    _, origin, begin, _ = world
    where = begin('TASK-001')
    (where / 'half.txt').write_text('unfinished')
    if committed:
        git(where, 'add', '.')
        git(where, 'commit', '-qm', 'TASK-001 half')
    assert task.main(['block', 'TASK-001', 'three tries']) == 0
    parallel.integrate('TASK-001')
    assert 'Blocked: three tries' in git(origin, 'show', 'main:docs/sdlc/BACKLOG.md')
    assert 'half.txt' not in git(origin, 'ls-tree', '--name-only', 'main').split()
    # One line changes, and it keeps its line ending: text given to Git on Windows would turn every one into CRLF.
    assert git(origin, 'diff', '--numstat', 'main~1', 'main').split() == ['1', '1', 'docs/sdlc/BACKLOG.md']
    assert (where / 'half.txt').read_text() == 'unfinished' and parallel.claims() == {}


def bundle_in_work(begin, first='TASK-001', second='TASK-003'):
    where = begin(first)
    parallel.claim(first, ['scripts/a.py'])
    task.mark(first, 'In work')
    task.join(second, ['scripts/b.py'])
    return where


def bundle_done(where, first='TASK-001', second='TASK-003'):
    for name, text in {'scripts/a.py': 'a', 'scripts/b.py': 'b'}.items():
        (where / name).parent.mkdir(parents=True, exist_ok=True)
        (where / name).write_text(text, encoding='utf-8', newline='\n')
    key = task.key_of(first)
    seen = task.mark_of(key, task.files(first), task.on_disk)
    task.keep('checks', {'mark': seen, 'passed': True, 'blocked': [], 'on': task.base()})
    task.keep('done', seen)
    for ident, name in ((first, 'scripts/a.py'), (second, 'scripts/b.py')):
        task.mark(ident, '')
        git(where, 'add', *([name, 'docs/sdlc/BACKLOG.md'] if ident == first else ['-A']))
        git(where, 'commit', '-qm', f'{ident} x\n\nGate: {key} {seen}')


def test_a_bundle_goes_onto_main_as_a_whole_with_one_commit_for_each_task(world):
    _, origin, begin, _ = world
    where = bundle_in_work(begin)
    git(where, 'commit', '-qam', 'wip')
    with pytest.raises(ValueError, match='not done yet'):
        parallel.integrate('TASK-001')
    bundle_done(where)
    assert 'TASK-001, TASK-003 are on main' in parallel.integrate('TASK-003')
    assert git(origin, 'rev-list', '--count', 'main') == '4'
    assert parallel.claims() == {} and task.bundle() == {}
    assert sorted(e['task'] for e in parallel.events() if e['event'] == 'integrate') == ['TASK-001', 'TASK-003']


def test_one_check_after_main_moved_serves_the_whole_bundle(world):
    _, _, begin, _ = world
    where = bundle_in_work(begin)
    for name in ('a.txt', 'b.txt', 'break'):
        (where / name).write_text('x')
    bundle_done(where)
    task.keep('checks', {**task.kept('checks'), 'on': 'old'})
    with pytest.raises(ValueError, match='fail together'):
        parallel.integrate('TASK-001')
    assert [r[0] for r in task.rows() if r[5] == 'In work'] == ['TASK-001', 'TASK-003']


def test_a_bundle_with_a_blocked_member_does_not_go_onto_main(world):
    _, _, begin, _ = world
    where = bundle_in_work(begin)
    git(where, 'commit', '-qam', 'wip')
    task.mark('TASK-003', 'Blocked: half done')
    git(where, 'commit', '-qam', 'blocked')
    with pytest.raises(ValueError, match='not done yet'):
        parallel.integrate('TASK-001')
