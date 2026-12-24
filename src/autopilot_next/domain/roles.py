"""Who may do what in a workspace."""

from enum import StrEnum


class Role(StrEnum):
    OWNER = 'owner'
    ADMINISTRATOR = 'administrator'
    DEVELOPER = 'developer'
    REVIEWER = 'reviewer'
    OPERATOR = 'operator'
    VIEWER = 'viewer'


class May(StrEnum):
    VIEW = 'view'
    RUN = 'run'
    EDIT = 'edit'
    APPROVE = 'approve'
    # Extensions, connections, people and defaults of the workspace.
    MANAGE = 'manage'
    # What reaches the computer itself, such as looking through folders.
    COMPUTER = 'computer'


ALLOWED: dict[Role, frozenset[May]] = {
    Role.OWNER: frozenset(May),
    Role.ADMINISTRATOR: frozenset(May),
    Role.DEVELOPER: frozenset({May.VIEW, May.RUN, May.EDIT, May.COMPUTER}),
    Role.REVIEWER: frozenset({May.VIEW, May.APPROVE}),
    Role.OPERATOR: frozenset({May.VIEW, May.RUN}),
    Role.VIEWER: frozenset({May.VIEW}),
}
