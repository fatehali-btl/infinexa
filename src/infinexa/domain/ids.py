"""The form of the ids that this program makes. Anything else comes from outside (a backup, an import) and goes into addresses and paths."""

from __future__ import annotations

# 32 small hexadecimal letters: what uuid4().hex gives.
IDENT_LENGTH = 32
_HEX = frozenset('0123456789abcdef')

# The two rows that every data folder starts with.
FIXED = {'users': 'owner', 'workspaces': 'personal'}

# Every table whose id can be put into an address, and the columns of other tables that hold such an id and can be empty.
OWN_IDS = ('apps', 'workflows', 'runs', 'conversations', 'projects', 'templates', 'users', 'workspaces', 'records', 'record_files')
HELD_IDS = (('apps', 'workflow'), ('apps', 'project'), ('conversations', 'project'), ('conversations', 'owner'), ('templates', 'project'), ('runs', 'workflow'))


def is_ident(value: object) -> bool:
    return isinstance(value, str) and len(value) == IDENT_LENGTH and _HEX.issuperset(value)


def is_id_of(table: str, value: object) -> bool:
    """Whether a value is as the program makes the id of this table."""
    return is_ident(value) or (isinstance(value, str) and value == FIXED.get(table))
