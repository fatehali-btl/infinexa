"""Read-only queries for the interface. No executor, operational credentials or run ledger."""

import re
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from infinexa.agent.bindings import head as head
from infinexa.agent.bindings import of_workflow as of_workflow
from infinexa.agent.task import Cancelled, Task
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.workflow import Step
from infinexa.kernel.status import Status

# Settings of a repository that make Git start a program, and values that are usual and harmless: Git LFS, and a helper that is installed with Git.
_STARTS = re.compile(
    r'core\.(?:sshcommand|gitproxy|askpass|alternaterefscommand)|credential\.(?:.*\.)?helper|filter\..*\.(?:clean|smudge|process)'
    r'|diff\.(?:external|.*\.(?:command|textconv))|remote\..*\.(?:uploadpack|vcs)|gpg\.(?:.*\.)?program',
    re.IGNORECASE | re.DOTALL,
)
_USUAL = {
    'filter': re.compile(r'git-lfs (?:clean|smudge|filter-process)(?: --skip)?(?: -- %f)?|"?git-crypt"? (?:clean|smudge)'),
    'credential': re.compile(r'[a-z][a-z-]*|cache --timeout=\d+|!gh auth git-credential'),
    # Another key for this repository. Nothing that could name a program for the connection.
    'core': re.compile(r'ssh(?: -i "?[\w./~:\\-]+"?| -o IdentitiesOnly=yes)*'),
}


def branches(folder: str, stop: threading.Event | None = None, seconds: float = 10) -> dict[str, Any]:
    task = Task(folder, stop or threading.Event(), seconds, lambda text: None)
    task.looks = True
    # A folder that only looks like a repository is not answered for by the one around it.
    task.env = {'GIT_CEILING_DIRECTORIES': str(Path(folder).parent)}
    try:
        local = task.git('for-each-ref', '--format=%(refname:short)', '--sort=-committerdate', 'refs/heads').splitlines()
        remote = task.git('for-each-ref', '--format=%(refname:lstrip=3)', 'refs/remotes').splitlines()
        current = task.git('branch', '--show-current')
    except (RuntimeError, OSError, ValueError, Cancelled):
        return {'current': '', 'branches': [], 'remote': []}
    return {'current': current, 'branches': local[:200], 'remote': sorted({r for r in remote if r and r != 'HEAD'})[:200]}


def preview(step: Step, report: Callable[[object], None], stop: threading.Event | None = None) -> Status:
    """What a step would do, without doing it."""
    if step.over:
        report(f'It runs for each row, file or record that is found or starts it, {step.most} at most. They are known only when the automation runs.')
        return Status.PREVIEW
    if not CATALOGUE[step.capability].dry_run:
        report('This step cannot be tried without its effect. Its settings were checked.')
        return Status.PREVIEW
    action = parameters(step)
    task = Task(action['folder'], stop or threading.Event(), 60, report)
    if step.files_from:
        report('The files are known only when the automation runs.')
        return Status.PREVIEW
    from infinexa.agent.operations import operation

    if step.capability.startswith('git.'):
        task.looks = True
        _no_programs(task)
    return Status(operation(step.capability)(task, action, True) or Status.PREVIEW)


def _no_programs(task: Task) -> None:
    """Refuses a look into a repository whose own settings name programs that Git would start. They were approved by nobody."""
    told = task.git('config', '--show-scope', '-z', '--list').split('\0')
    for scope, one in zip(told[::2], told[1::2], strict=False):
        key, _, value = one.partition('\n')
        usual = _USUAL.get(key.split('.')[0].lower())
        if scope.strip() in ('local', 'worktree') and _STARTS.fullmatch(key) and value and not (usual and usual.fullmatch(value)):
            raise ValueError(f'The settings of this repository name a program of their own ({key}), and a preview starts none. Look at .git/config first.')


def parameters(step: Step) -> dict[str, Any]:
    action = {**CATALOGUE[step.capability].defaults(), **step.params}
    action.setdefault('folder', str(Path.home()))
    return action
