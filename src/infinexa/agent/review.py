"""Read-only queries for the interface. No executor, operational credentials or run ledger."""

import re
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from infinexa.agent.bindings import head as head
from infinexa.agent.bindings import of_workflow as of_workflow
from infinexa.agent.task import Cancelled, Task
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.workflow import Step
from infinexa.kernel.status import Status

# Settings of a repository that make Git, or the Git LFS that it starts, start a program. And values that are usual and harmless: Git LFS itself, and
# a helper that is installed with Git.
_STARTS = re.compile(
    r'core\.(?:sshcommand|gitproxy|askpass|alternaterefscommand)|credential\.(?:.*\.)?helper|filter\..*\.(?:clean|smudge|process)'
    r'|lfs\.(?:extension|customtransfer)\..*|lfs\.(?:.*\.)?standalonetransferagent|merge\..*\.driver'
    r'|alias\.credential-.*'
    r'|diff\.(?:external|.*\.(?:command|textconv))|remote\..*\.(?:uploadpack|receivepack|vcs)|gpg\.(?:.*\.)?program',
    re.IGNORECASE | re.DOTALL,
)
_USUAL = {
    'filter': re.compile(r'git-lfs (?:clean|smudge|filter-process)(?: --skip)?(?: -- %f)?|"?git-crypt"? (?:clean|smudge)'),
    'credential': re.compile(r'manager(?:-core)?|wincred|store|cache(?: --timeout=\d+)?|osxkeychain|libsecret|!gh auth git-credential'),
    # Another key for this repository. Nothing that could name a program for the connection.
    'core': re.compile(r'ssh(?: -i "?[\w./~:\\-]+"?| -o IdentitiesOnly=yes)*'),
}


# How many repositories a preview follows from the one that was named.
_OTHERS = 20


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

    task.looks, task.before_git = True, _no_programs
    return Status(operation(step.capability)(task, action, True) or Status.PREVIEW)


def _no_programs(task: Task, seen: set[Path] | None = None) -> None:
    """Refuses a look into a repository whose own settings name programs that Git would start. They were approved by nobody.

    Git reads the settings of a submodule too, so each one is looked at in the same way."""
    seen = set() if seen is None else seen
    if task.folder.resolve() in seen:
        return
    seen.add(task.folder.resolve())
    if len(seen) > _OTHERS:
        raise ValueError('This repository leads to too many others to look into them all, so there is no preview.')
    told = task.git('config', '--show-scope', '-z', '--list').split('\0')
    for scope, one in zip(told[::2], told[1::2], strict=False):
        key, _, value = one.partition('\n')
        usual = _USUAL.get(key.split('.')[0].lower())
        if scope.strip() in ('local', 'worktree') and _STARTS.fullmatch(key) and value and not (usual and usual.fullmatch(value)):
            raise ValueError(
                f'The settings of this repository name a program of their own ({key}), and a preview starts none. Look at .git/config in {task.folder} first.'
            )
    for other in _others(task):
        beside = Task(other, task.stop, max(1, task.deadline - time.monotonic()), task.log)
        beside.looks, beside.env = True, {'GIT_CEILING_DIRECTORIES': str(other.parent)}
        _no_programs(beside, seen)


def _others(task: Task) -> list[Path]:
    """The submodules that are there. Remotes need no look: a preview does not ask one that is a folder, see Task.git."""
    found = [task.folder / line.split('\t', 1)[1] for line in task.git('ls-files', '--stage', '-z').split('\0') if line.startswith('160000 ')]
    return [f for f in found if f.is_dir() and (f / '.git').exists()]


def parameters(step: Step) -> dict[str, Any]:
    action = {**CATALOGUE[step.capability].defaults(), **step.params}
    action.setdefault('folder', str(Path.home()))
    return action
