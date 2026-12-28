"""The executor and the local engine with real folders and repositories."""

import json
import threading
import time
from pathlib import Path

import pytest

from helpers import approved, commit, finished, git, merge_step, repository, wait_for
from infinexa.agent.executor import Executor, NotAllowed
from infinexa.agent.operations.backup import MARKER, complete_copies
from infinexa.domain.validation import problems
from infinexa.domain.workflow import FileTrigger, Owner, Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.kernel.status import Status
from infinexa.persistence.runs import AlreadyStarted, RunState


@pytest.fixture
def engine(executor):
    return LocalEngine(executor)


def states(executor, run):
    return {s.step: s.state for s in executor.runs.steps(run)}


def test_five_repositories_of_every_kind(executor, engine, tmp_path):
    repos = tmp_path / 'repos'
    clean, current = repository(repos, 'clean'), repository(repos, 'current', ahead=False)
    dirty, conflict = repository(repos, 'dirty', dirty=True), repository(repos, 'conflict', conflict=True)
    gone = repository(repos, 'gone')
    before = {p: git(p, 'rev-parse', 'feature') for p in (clean, current, dirty, conflict)}
    folders = dict(clean=clean, current=current, dirty=dirty, conflict=conflict, gone=gone)
    plan = Workflow(name='Morning', steps=tuple(merge_step(n, p) for n, p in folders.items()), on_failure='continue', parallel=3)
    saved = approved(executor, plan)
    # The remote of one repository disappears after approval.
    (repos / 'gone.git').rename(repos / 'moved.git')
    run = engine.start(saved, 'test', 'k1', [])
    assert finished(executor, run).state is RunState.ATTENTION
    assert states(executor, run) == {
        'clean': Status.COMPLETED, 'current': Status.UP_TO_DATE, 'dirty': Status.SKIPPED, 'conflict': Status.CONFLICT, 'gone': Status.FAILED,
    }  # fmt: skip
    assert (clean / 'file.txt').read_text() == 'theirs\n'
    for repo in (current, dirty, conflict):
        assert git(repo, 'rev-parse', 'feature') == before[repo]
    assert (dirty / 'feature.txt').read_text() == 'not committed\n'
    assert not git(conflict, 'status', '--porcelain')
    assert 'file.txt' in executor.runs.step(run, 'conflict').detail


def test_backups_keep_only_the_newest_complete_copies(executor, engine, tmp_path):
    source, copies = tmp_path / 'Dokumente ä 文', tmp_path / 'copies'
    source.mkdir()
    copies.mkdir()
    (source / 'लेख.txt').write_text('नमस्ते', encoding='utf-8')
    # Neither a folder of the user nor a copy that was cut off may be removed.
    (copies / 'mine').mkdir()
    (copies / 'cut off').mkdir()
    step = Step(id='backup', capability='files.backup', params={'folder': str(source), 'destination': str(copies), 'keep': 2})
    saved = approved(executor, Workflow(name='Backup', steps=(step,)))
    for n in range(4):
        assert finished(executor, engine.start(saved, 'test', f'k{n}', [])).state is RunState.COMPLETED
    kept = complete_copies(copies, str(source.resolve()))
    assert len(kept) == 2
    assert (kept[0] / 'लेख.txt').read_text(encoding='utf-8') == 'नमस्ते'
    assert json.loads((kept[0] / MARKER).read_text(encoding='utf-8'))['source'] == str(source.resolve())
    assert (copies / 'mine').is_dir() and (copies / 'cut off').is_dir()


def test_files_are_checked_and_moved(executor, engine, tmp_path):
    inbox, done = tmp_path / 'in', tmp_path / 'done'
    inbox.mkdir()
    done.mkdir()
    good, bad = inbox / 'good.csv', inbox / 'bad.csv'
    good.write_text('Name,Amount\na,1\n')
    bad.write_text('Other\n1\n')
    steps = (
        Step(id='check', capability='files.check_table', params={'columns': 'name, amount'}, files_from='trigger'),
        Step(id='move', capability='files.move', params={'folder': str(done)}, after=('check',), files_from='check', when='always'),
    )
    saved = approved(executor, Workflow(name='Arrivals', trigger=FileTrigger(folder=str(inbox), pattern='*.csv'), steps=steps))
    run = engine.start(saved, 'files', 'k', [str(good), str(bad)])
    assert finished(executor, run).state is RunState.ATTENTION
    assert states(executor, run) == {'check': Status.FAILED, 'move': Status.COMPLETED}
    # Only the valid file went on.
    assert (done / 'good.csv').exists() and bad.exists() and not (done / 'bad.csv').exists()


def test_a_step_can_depend_on_whether_files_were_found(executor, engine, tmp_path):
    folder = tmp_path / 'look'
    folder.mkdir()
    steps = (
        Step(id='find', capability='files.find', params={'folder': str(folder), 'scope': 'This folder only', 'minimumMB': 0}),
        script(tmp_path, 'open("some","w")', 'some', after=('find',), when='found'),
        script(tmp_path, 'open("none","w")', 'none', after=('find',), when='empty'),
    )
    saved = approved(executor, Workflow(name='Look', steps=steps))
    first = engine.start(saved, 'test', 'k1', [])
    assert finished(executor, first).state is RunState.COMPLETED
    assert states(executor, first)['some'] is Status.NOT_APPLICABLE and (tmp_path / 'none').exists() and not (tmp_path / 'some').exists()
    (tmp_path / 'none').unlink()
    (folder / 'a.txt').write_text('a')
    second = engine.start(saved, 'test', 'k2', [])
    assert finished(executor, second).state is RunState.COMPLETED
    assert states(executor, second)['none'] is Status.NOT_APPLICABLE and (tmp_path / 'some').exists() and not (tmp_path / 'none').exists()
    # A step that hands on no files cannot be asked, and n8n does not know the question.
    wrong = Workflow(name='W', steps=(Step(id='a', capability='notify.show', params={'text': 'x'}), script(tmp_path, 'pass', 'b', after=('a',), when='found')))
    assert any('finds or makes files' in p.text for p in problems(wrong))
    assert any('workflow of n8n' in p.text for p in problems(saved.workflow.model_copy(update={'owner': Owner.N8N})))


def script(tmp_path, text, ident='go', **more):
    import sys

    return Step(id=ident, capability='script.run', params={'folder': str(tmp_path), 'language': 'Python', 'program': sys.executable, 'script': text}, **more)


def test_a_start_key_works_only_once_even_after_a_restart(executor, engine, tmp_path):
    saved = approved(executor, Workflow(name='S', steps=(script(tmp_path, 'open("n.txt","a").write("x")'),)))
    finished(executor, engine.start(saved, 'test', 'same', []))
    again = Executor(executor._database)
    with pytest.raises(AlreadyStarted):
        LocalEngine(again).start(saved, 'test', 'same', [])
    assert (tmp_path / 'n.txt').read_text() == 'x'


def test_a_repeated_step_request_gives_the_recorded_result(executor, tmp_path):
    saved = approved(executor, Workflow(name='S', steps=(script(tmp_path, 'open("n.txt","a").write("x")'),)))
    run = executor.runs.begin(saved.id, 1, saved.workflow, 'test', 'k')
    results = [executor.run_step(run, 'go') for _ in range(3)]
    assert [r.repeated for r in results] == [False, True, True]
    assert (tmp_path / 'n.txt').read_text() == 'x'


def test_two_requests_at_once_have_one_effect(executor, tmp_path):
    saved = approved(executor, Workflow(name='S', steps=(script(tmp_path, 'open("n.txt","a").write("x")'),)))
    run = executor.runs.begin(saved.id, 1, saved.workflow, 'test', 'k')
    refused = []

    def ask():
        try:
            executor.run_step(run, 'go')
        except NotAllowed as error:
            refused.append(error)

    threads = [threading.Thread(target=ask) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert (tmp_path / 'n.txt').read_text() == 'x'


def test_cancel_stops_a_script_and_all_it_started(executor, engine, tmp_path):
    text = (
        'import subprocess,sys,time\nsubprocess.Popen([sys.executable,"-c","import time;time.sleep(4);open(\'late.txt\',\'w\')"])\n'
        'open("ready.txt","w").close()\ntime.sleep(60)'
    )
    saved = approved(executor, Workflow(name='S', steps=(script(tmp_path, text), script(tmp_path, 'open("second.txt","w")', 'second', after=('go',)))))
    run = engine.start(saved, 'test', 'k', [])
    wait_for((tmp_path / 'ready.txt').exists)
    engine.cancel(run)
    assert finished(executor, run).state is RunState.CANCELLED
    time.sleep(4.5)
    assert not (tmp_path / 'late.txt').exists() and not (tmp_path / 'second.txt').exists()


def test_a_crash_leaves_an_unknown_result_that_is_not_repeated(executor, engine, tmp_path):
    saved = approved(executor, Workflow(name='S', steps=(script(tmp_path, 'open("n.txt","a").write("x")'),)))
    run = executor.runs.begin(saved.id, 1, saved.workflow, 'test', 'k')
    assert executor.runs.claim(run, 'go')
    # A new process finds the open run.
    fresh = Executor(executor._database)
    LocalEngine(fresh).reconcile()
    assert fresh.runs.get(run).state is RunState.UNKNOWN
    assert fresh.run_step(run, 'go').state is Status.UNKNOWN
    assert not (tmp_path / 'n.txt').exists()


def test_nothing_runs_without_a_valid_approval(executor, engine, tmp_path):
    first = Workflow(name='S', steps=(script(tmp_path, 'open("a.txt","w")'),))
    saved = executor.workflows.save(first)
    with pytest.raises(NotAllowed):
        engine.start(saved, 'test', 'k1', [])
    saved = approved(executor, first, saved.id)
    changed = executor.workflows.save(Workflow(name='S', steps=(script(tmp_path, 'open("b.txt","w")'),)), saved.id)
    assert not changed.approved and not changed.active
    with pytest.raises(NotAllowed):
        engine.start(changed, 'test', 'k2', [])
    assert not list(tmp_path.glob('*.txt'))


def test_a_new_name_keeps_the_approval(executor, tmp_path):
    saved = approved(executor, Workflow(name='S', steps=(script(tmp_path, 'pass'),)))
    renamed = executor.workflows.save(saved.workflow.model_copy(update={'name': 'Better'}), saved.id)
    assert renamed.version == 2 and renamed.approved and renamed.active


def test_a_changed_git_address_needs_a_new_approval(executor, engine, tmp_path):
    repo = repository(tmp_path / 'r', 'one')
    saved = approved(executor, Workflow(name='S', steps=(merge_step('m', repo),)))
    git(repo, 'remote', 'set-url', 'origin', str(tmp_path / 'elsewhere.git'))
    with pytest.raises(NotAllowed, match='changed since you approved'):
        engine.start(saved, 'test', 'k', [])


def test_the_answer_to_a_failure_runs_and_the_rest_stops(executor, engine, tmp_path):
    steps = (
        script(tmp_path, 'raise SystemExit(3)', 'bad'),
        script(tmp_path, 'open("next.txt","w")', 'next', after=('bad',)),
        script(tmp_path, 'open("rescue.txt","w")', 'rescue', after=('bad',), when='failure'),
    )
    saved = approved(executor, Workflow(name='S', steps=steps))
    run = engine.start(saved, 'test', 'k', [])
    assert finished(executor, run).state is RunState.ATTENTION
    assert states(executor, run) == {'bad': Status.FAILED, 'next': Status.CANCELLED, 'rescue': Status.COMPLETED}
    assert (tmp_path / 'rescue.txt').exists() and not (tmp_path / 'next.txt').exists()


def test_script_output_with_any_letters_is_kept(executor, engine, tmp_path):
    saved = approved(executor, Workflow(name='S', steps=(script(tmp_path, 'import sys\nsys.stdout.buffer.write("नमस्ते ✓ 文".encode())'),)))
    run = engine.start(saved, 'test', 'k', [])
    finished(executor, run)
    assert 'नमस्ते ✓ 文' in executor.runs.step(run, 'go').detail


def test_two_runs_do_not_work_in_one_folder(executor, engine, tmp_path):
    slow = approved(executor, Workflow(name='Slow', steps=(script(tmp_path, 'import time\nopen("on.txt","w").close()\ntime.sleep(2)'),)))
    other = approved(executor, Workflow(name='Other', steps=(script(tmp_path, 'open("other.txt","w")'),)))
    one = engine.start(slow, 'test', 'k1', [])
    wait_for((tmp_path / 'on.txt').exists)
    two = engine.start(other, 'test', 'k2', [])
    assert finished(executor, two).state is RunState.ATTENTION
    assert states(executor, two)['go'] is Status.SKIPPED
    assert finished(executor, one).state is RunState.COMPLETED


def test_review_reads_git_without_creating_an_executor(root, tmp_path, monkeypatch):
    from infinexa.app.services import Services
    from infinexa.kernel.vault import MemoryVault
    from infinexa.server.computer import branches

    def forbid(*args):
        raise AssertionError('Preview must work without a live executor')

    monkeypatch.setattr(Executor, '__init__', forbid)
    services = Services(root, MemoryVault())
    repo, copies = tmp_path / 'preview', tmp_path / 'copies'
    repo.mkdir()
    copies.mkdir()
    git(repo, 'init', '-q', '-b', 'feature')
    commit(repo, 'note.txt', 'only local', 'initial')
    step = Step(id='m', capability='files.backup', params={'folder': str(repo), 'destination': str(copies), 'keep': 2})
    before = git(repo, 'rev-parse', 'feature')
    assert 'feature' in branches(str(repo))['branches']
    lines = []
    assert services.preview(Workflow(name='Check', steps=(step,)), lambda step, text: lines.append((step, text)))
    assert lines and all(step == 'm' for step, _ in lines)
    assert git(repo, 'rev-parse', 'feature') == before
    assert not any(copies.iterdir())
    assert not services.runs.recent()


def test_a_preview_changes_nothing(executor, tmp_path):
    repo = repository(tmp_path / 'r', 'one')
    head, lines = git(repo, 'rev-parse', 'feature'), []
    assert executor.preview(merge_step('m', repo), lines.append) is Status.PREVIEW
    assert git(repo, 'rev-parse', 'feature') == head and lines
    commit(repo, 'x.txt', 'x')


def test_secrets_are_taken_out_of_results(executor, engine, tmp_path):
    saved = approved(executor, Workflow(name='S', steps=(script(tmp_path, 'print("api_" + "key: abc123" + "secret")'),)))
    run = engine.start(saved, 'test', 'k', [])
    finished(executor, run)
    assert 'abc123secret' not in executor.runs.step(run, 'go').detail
    assert b'abc123secret' not in b''.join(p.read_bytes() for p in Path(executor._database.path.parent).glob('infinexa.sqlite*'))
