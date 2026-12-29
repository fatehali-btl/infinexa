"""People, workspaces and roles. On one computer there is one owner without a password."""

import hashlib
import hmac
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Any

from infinexa.domain.roles import ALLOWED, May, Role
from infinexa.persistence.database import Database


class Space(str):
    """A workspace as one person sees it. Every question about apps, runs and chats carries it, so that a private project stays hidden without
    each caller thinking of it. A plain text means the program itself, which sees the whole workspace."""

    __slots__ = ('manages', 'user')
    user: str
    manages: bool

    def __new__(cls, ident: str, user: str, manages: bool) -> 'Space':
        made = super().__new__(cls, ident)
        made.user, made.manages = user, manages
        return made


def visible(workspace: str, column: str) -> tuple[str, tuple[str, ...]]:
    """The condition that a row without a project, or with one that this person may see, fulfils. For the end of a where.

    A removed project is gone for everybody, a manager included, so that a list never shows what cannot be opened.
    """
    if not isinstance(workspace, Space):
        return '', ()
    if workspace.manages:
        return f""" and ({column} is null or exists(select 1 from projects p where p.id={column} and p.removed is null))""", ()
    return (
        f""" and ({column} is null or exists(select 1 from projects p where p.id={column} and p.removed is null and (p.private=0
        or exists(select 1 from project_members pm where pm.project=p.id and pm.user=?))))""",
        (workspace.user,),
    )


@dataclass(frozen=True)
class Member:
    user: str
    name: str
    workspace: Space
    role: Role


def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=2**26).hex()


class People:
    def __init__(self, database: Database):
        self._database = database

    def member(self, user: str, workspace: str) -> Member:
        rows = self._database.read(
            'select u.id,u.name,m.workspace,m.role from members m join users u on u.id=m.user where u.id=? and m.workspace=? and u.disabled=0', user, workspace
        )
        if not rows:
            raise PermissionError('You are not a member of this workspace.')
        role = Role(rows[0][3])
        return Member(rows[0][0], rows[0][1], Space(rows[0][2], user, May.MANAGE in ALLOWED[role]), role)

    def workspaces(self, user: str) -> list[dict[str, str]]:
        rows = self._database.read('select w.id,w.name,m.role from workspaces w join members m on m.workspace=w.id where m.user=? order by w.created', user)
        return [dict(r) for r in rows]

    def members(self, workspace: str) -> list[dict[str, Any]]:
        rows = self._database.read(
            'select u.id,u.name,m.role,u.password is not null as password from members m join users u on u.id=m.user where m.workspace=? order by u.created',
            workspace,
        )
        return [dict(r) | {'password': bool(r['password'])} for r in rows]

    def add_workspace(self, name: str, owner: str) -> str:
        if not name.strip():
            raise ValueError('Enter a name.')
        ident = uuid.uuid4().hex
        with self._database.write() as c:
            c.execute('insert into workspaces values(?,?,?)', (ident, name.strip()[:80], time.time()))
            c.execute('insert into members values(?,?,?)', (ident, owner, Role.OWNER))
        return ident

    def add(self, name: str, password: str, workspace: str, role: Role) -> str:
        if not name.strip() or len(password) < 10:
            raise ValueError('Enter a name and a password with at least 10 characters.')
        if self._database.read('select 1 from users where name=? collate nocase', name.strip()):
            raise ValueError('This name is taken.')
        ident, salt = uuid.uuid4().hex, secrets.token_bytes(16)
        with self._database.write() as c:
            c.execute(
                'insert into users(id,name,password,created) values(?,?,?,?)', (ident, name.strip()[:80], f'{salt.hex()}${_hash(password, salt)}', time.time())
            )
            c.execute('insert into members values(?,?,?)', (workspace, ident, role))
        self._database.audit('Member added', f'{name.strip()} as {role}')
        return ident

    def set_password(self, user: str, password: str) -> None:
        """For somebody whose password is lost, or was not in a backup."""
        if len(password) < 10:
            raise ValueError('Enter a password with at least 10 characters.')
        salt = secrets.token_bytes(16)
        with self._database.write() as c:
            if not c.execute("update users set password=? where id=? and id<>'owner'", (f'{salt.hex()}${_hash(password, salt)}', user)).rowcount:
                raise ValueError('This person has no password here.')
            name = c.execute('select name from users where id=?', (user,)).fetchone()[0]
        self._database.audit('Password set', name)

    def set_role(self, workspace: str, user: str, role: Role | None) -> None:
        """None takes the person out of the workspace. The last owner stays."""
        with self._database.write() as c:
            owners = [r[0] for r in c.execute("select user from members where workspace=? and role='owner'", (workspace,))]
            if owners == [user] and role is not Role.OWNER:
                raise ValueError('A workspace needs an owner.')
            if role is None:
                c.execute('delete from members where workspace=? and user=?', (workspace, user))
                c.execute('delete from project_members where user=? and project in (select id from projects where workspace=?)', (user, workspace))
            else:
                c.execute('update members set role=? where workspace=? and user=?', (role, workspace, user))

    def check(self, name: str, password: str) -> str:
        """The id of the person, or ''. Takes the same time whether or not the name exists."""
        rows = self._database.read('select id,password from users where name=? collate nocase and disabled=0 and password is not null', name.strip())
        salt, _, expected = (rows[0][1] if rows else f'{"00" * 16}$').partition('$')
        good = hmac.compare_digest(_hash(password, bytes.fromhex(salt)), expected or 'x')
        return rows[0][0] if rows and good else ''
