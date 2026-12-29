"""Read-only queries for the interface. No executor, operational credentials or run ledger."""

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from infinexa.agent.bindings import head as head
from infinexa.agent.bindings import of_workflow as of_workflow
from infinexa.agent.task import Task
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.workflow import Step
from infinexa.kernel.status import Status


def branches(folder: str) -> dict[str, Any]:
    task = Task(folder, threading.Event(), 10, lambda text: None)
    try:
        local = task.git('for-each-ref', '--format=%(refname:short)', '--sort=-committerdate', 'refs/heads').splitlines()
        remote = task.git('for-each-ref', '--format=%(refname:lstrip=3)', 'refs/remotes').splitlines()
        current = task.git('branch', '--show-current')
    except (RuntimeError, OSError, ValueError):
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

    return Status(operation(step.capability)(task, action, True) or Status.PREVIEW)


def parameters(step: Step) -> dict[str, Any]:
    action = {**CATALOGUE[step.capability].defaults(), **step.params}
    action.setdefault('folder', str(Path.home()))
    return action
