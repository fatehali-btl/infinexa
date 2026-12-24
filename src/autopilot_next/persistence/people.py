"""People, workspaces and roles. On one computer there is one owner without a password."""

import hashlib
import hmac
import secrets
import time
import uuid
from dataclasses import dataclass

from autopilot_next.domain.roles import Role
from autopilot_next.persistence.database import Database


@dataclass(frozen=True)
class Member:
    user: str
    name: str
    workspace: str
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
        return Member(rows[0][0], rows[0][1], rows[0][2], Role(rows[0][3]))

    def workspaces(self, user: str) -> list[dict[str, str]]:
        rows = self._database.read('select w.id,w.name,m.role from workspaces w join members m on m.workspace=w.id where m.user=? order by w.created', user)
        return [dict(r) for r in rows]

    def members(self, workspace: str) -> list[dict[str, str]]:
        rows = self._database.read('select u.id,u.name,m.role from members m join users u on u.id=m.user where m.workspace=? order by u.created', workspace)
        return [dict(r) for r in rows]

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

    def set_role(self, workspace: str, user: str, role: Role | None) -> None:
        """None takes the person out of the workspace. The last owner stays."""
        with self._database.write() as c:
            owners = [r[0] for r in c.execute("select user from members where workspace=? and role='owner'", (workspace,))]
            if owners == [user] and role is not Role.OWNER:
                raise ValueError('A workspace needs an owner.')
            if role is None:
                c.execute('delete from members where workspace=? and user=?', (workspace, user))
            else:
                c.execute('update members set role=? where workspace=? and user=?', (role, workspace, user))

    def check(self, name: str, password: str) -> str:
        """The id of the person, or ''. Takes the same time whether or not the name exists."""
        rows = self._database.read('select id,password from users where name=? collate nocase and disabled=0 and password is not null', name.strip())
        salt, _, expected = (rows[0][1] if rows else f'{"00" * 16}$').partition('$')
        good = hmac.compare_digest(_hash(password, bytes.fromhex(salt)), expected or 'x')
        return rows[0][0] if rows and good else ''
