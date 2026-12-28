"""The work this computer can do, by capability. Nothing else can be asked of the desktop agent."""

from collections.abc import Callable
from functools import partial
from typing import Any

from infinexa.agent.operations import apps, backup, control, declared, files, git, monitoring, other_app, programs, tables
from infinexa.agent.task import Task
from infinexa.domain.capabilities import CATALOGUE, OTHER_APP
from infinexa.kernel.status import Status

type Operation = Callable[[Task, dict[str, Any], bool], Status | None]

OPERATIONS: dict[str, Operation] = {
    'files.backup': backup.backup,
    'files.organise': files.organise,
    'files.find': files.find_files,
    'files.copy': files.copy_files,
    'files.move': files.move_files,
    'files.check_table': tables.check_tables,
    'files.read_rows': tables.read_rows,
    'files.folder_sizes': files.folder_sizes,
    'system.disk_space': monitoring.disk_space,
    'git.status': git.git_status,
    'git.reverse_merge': git.merge,
    'apps.open': apps.open_app,
    'script.run': programs.script,
    'web.check': monitoring.web_check,
    'notify.show': control.notify,
    'mail.read': control.read_mail,
    'history.first_time': control.first_time,
    'control.check': control.check,
    'person.approve': control.ask,
    OTHER_APP: other_app.run_app,
}


def operation(ident: str) -> Operation:
    """What carries out a capability. Actions of extensions are data that declared.py interprets, never their own code."""
    if ident in OPERATIONS:
        return OPERATIONS[ident]
    capability = CATALOGUE.get(ident)
    if capability is None or capability.action is None:
        raise ValueError(f'“{ident}” is not available.')
    return partial(declared.run, capability)
