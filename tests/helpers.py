"""Repositories, folders and approved workflows for tests. Everything lives in the temporary folder of the test."""

import subprocess
import time
from pathlib import Path

from infinexa.agent import bindings
from infinexa.domain.workflow import Step, Workflow
from infinexa.persistence.workflows import Saved


def git(folder: Path, *args: str) -> str:
    env = ['-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false', '-c', 'core.autocrlf=false']
    done = subprocess.run(['git', *env, *args], cwd=folder, capture_output=True, text=True, encoding='utf-8', check=False)
    assert done.returncode == 0, f'git {args}: {done.stderr}'
    return done.stdout.strip()


def commit(folder: Path, name: str, text: str, message: str = 'change') -> str:
    (folder / name).write_text(text, encoding='utf-8')
    git(folder, 'add', '.')
    git(folder, 'commit', '-q', '-m', message)
    return git(folder, 'rev-parse', 'HEAD')


def repository(root: Path, name: str, *, ahead: bool = True, conflict: bool = False, dirty: bool = False) -> Path:
    """A clone on the branch feature, whose remote branch main may have moved on."""
    remote, work, other = root / f'{name}.git', root / name, root / f'{name}-other'
    root.mkdir(parents=True, exist_ok=True)
    git(root, 'init', '-q', '--bare', '-b', 'main', str(remote))
    git(root, 'clone', '-q', str(remote), str(other))
    git(other, 'checkout', '-q', '-B', 'main')
    commit(other, 'file.txt', 'one\n', 'first')
    git(other, 'push', '-q', 'origin', 'main')
    git(root, 'clone', '-q', str(remote), str(work))
    git(work, 'config', 'user.name', 'Test')
    git(work, 'config', 'user.email', 'test@example.invalid')
    git(work, 'checkout', '-q', '-b', 'feature')
    commit(work, 'feature.txt', 'mine\n', 'my work')
    if conflict:
        commit(work, 'file.txt', 'mine\n', 'my line')
    if ahead or conflict:
        commit(other, 'file.txt', 'theirs\n', 'their line')
        git(other, 'push', '-q', 'origin', 'main')
    if dirty:
        (work / 'feature.txt').write_text('not committed\n', encoding='utf-8')
    return work


def merge_step(ident: str, folder: Path, **more) -> Step:
    return Step(id=ident, capability='git.reverse_merge', params={'folder': str(folder), 'source': 'main', 'target': 'feature'}, **more)


def approved(executor, workflow: Workflow, ident: str = '') -> Saved:
    saved = executor.workflows.save(workflow, ident)
    executor.workflows.approve(saved.id, saved.version, workflow.behaviour(), bindings.of_workflow(workflow, executor.workflows), [])
    return executor.workflows.get(saved.id)


def wait_for(condition, seconds: float = 20, what: str = 'condition'):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if value := condition():
            return value
        time.sleep(0.03)
    raise AssertionError(f'Waited {seconds} s for {what}')


def finished(executor, run: str, seconds: float = 40):
    return wait_for(lambda: (r := executor.runs.get(run)).finished and r, seconds, 'the end of the run')
