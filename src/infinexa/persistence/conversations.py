"""Conversations with the assistant, their messages and the automation that is being drafted in them."""

import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from infinexa.kernel.redaction import clean
from infinexa.persistence.database import Database
from infinexa.persistence.people import visible


@dataclass(frozen=True)
class Message:
    id: int
    role: str
    text: str
    extra: dict[str, Any] = field(default_factory=dict)
    at: float = 0


@dataclass(frozen=True)
class Conversation:
    id: str
    title: str
    updated: float
    pinned: bool = False
    archived: bool = False
    project: str = ''


class Conversations:
    def __init__(self, database: Database):
        self._database = database

    def create(self, title: str = 'New chat', owner: str = 'owner', project: str = '') -> str:
        ident, now = uuid.uuid4().hex, time.time()
        with self._database.write() as c:
            c.execute('insert into conversations(id,title,created,updated,owner,project) values(?,?,?,?,?,?)', (ident, title, now, now, owner, project or None))
        return ident

    def owner(self, ident: str) -> str:
        rows = self._database.read('select owner from conversations where id=?', ident)
        return rows[0][0] if rows else ''

    def project(self, ident: str) -> str:
        rows = self._database.read('select project from conversations where id=?', ident)
        return rows[0][0] or '' if rows else ''

    def place(self, ident: str, project: str) -> None:
        with self._database.write() as c:
            c.execute('update conversations set project=? where id=?', (project or None, ident))

    def all(self, search: str = '', owner: str = 'owner', workspace: str = '') -> list[Conversation]:
        """With a workspace: its projects as far as the person sees them, and what belongs to no project. Without one: only the latter."""
        like = '%' + search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        seen, who = visible(workspace, 'c.project')
        rows = self._database.read(
            f"""select id,title,updated,pinned,archived,project from conversations c where owner=?
            and (c.project is null or c.project in (select id from projects where workspace=?)){seen} and (?='' or title like ? escape '\\' or exists(
            select 1 from messages m where m.conversation=c.id and m.text like ? escape '\\')) order by pinned desc, updated desc limit 500""",
            owner,
            workspace,
            *who,
            search,
            like,
            like,
        )
        return [Conversation(r[0], r[1], r[2], bool(r[3]), bool(r[4]), r[5] or '') for r in rows]

    def title(self, ident: str) -> str:
        rows = self._database.read('select title from conversations where id=?', ident)
        return rows[0][0] if rows else ''

    def rename(self, ident: str, title: str) -> None:
        if not title.strip():
            raise ValueError('Enter a name.')
        with self._database.write() as c:
            c.execute('update conversations set title=? where id=?', (title.strip()[:80], ident))

    def mark(self, ident: str, *, pinned: bool | None = None, archived: bool | None = None) -> None:
        with self._database.write() as c:
            c.execute(
                'update conversations set pinned=coalesce(?,pinned),archived=coalesce(?,archived) where id=?',
                (pinned, archived, ident),
            )

    def delete(self, ident: str) -> None:
        with self._database.write() as c:
            c.execute('delete from messages where conversation=?', (ident,))
            c.execute("delete from memories where scope='chat' and place=?", (ident,))
            c.execute('delete from conversations where id=?', (ident,))

    def add(self, ident: str, role: str, text: str, extra: dict[str, Any] | None = None) -> int:
        """Keep a message. What looks like a password or key is taken out first."""
        with self._database.write() as c:
            now = time.time()
            row = c.execute(
                'insert into messages(conversation,role,text,extra,created) values(?,?,?,?,?)',
                (ident, role, clean(text), json.dumps(extra or {}, ensure_ascii=False), now),
            )
            c.execute('update conversations set updated=? where id=?', (now, ident))
            if role == 'user':
                title = ' '.join(clean(text).split())
                title = title if len(title) <= 60 else title[:60].rsplit(' ', 1)[0].rstrip(' ,;:') + '…'
                c.execute("update conversations set title=? where id=? and title='New chat'", (title or 'New chat', ident))
            return row.lastrowid or 0

    def asked(self, idents: list[str]) -> dict[str, list[str]]:
        """What each chat was asked, in order, for matching chats with each other. Nothing is shown from it."""
        found: dict[str, list[str]] = {ident: [] for ident in idents}
        if idents:
            rows = self._database.read(
                f"select conversation,text from messages where role='user' and conversation in ({','.join('?' * len(idents))}) order by id", *idents
            )
            for conversation, text in rows:
                found[conversation].append(text)
        return found

    def messages(self, ident: str) -> list[Message]:
        rows = self._database.read('select id,role,text,extra,created from messages where conversation=? order by id', ident)
        return [Message(r[0], r[1], r[2], json.loads(r[3]), r[4]) for r in rows]

    def pin(self, ident: str, message: int, on: bool) -> None:
        """Keep what a person said in mind for the whole chat, or no longer."""
        # A number that the database cannot hold is the number of no message.
        message = message if 0 < message < 2**62 else 0
        with self._database.write() as c:
            row = c.execute("select extra from messages where conversation=? and id=? and role='user'", (ident, message)).fetchone()
            if row is None:
                raise ValueError('This message is not there any more.')
            extra = {k: v for k, v in json.loads(row[0]).items() if k != 'pinned'} | ({'pinned': True} if on else {})
            c.execute('update messages set extra=? where id=?', (json.dumps(extra, ensure_ascii=False), message))

    def cut(self, ident: str, message: int) -> None:
        """Forget a message and all after it, to ask again or differently."""
        with self._database.write() as c:
            c.execute('delete from messages where conversation=? and id>=?', (ident, message))

    def draft(self, ident: str) -> dict[str, Any] | None:
        rows = self._database.read('select draft from conversations where id=?', ident)
        return json.loads(rows[0][0]) if rows and rows[0][0] else None

    def set_draft(self, ident: str, draft: dict[str, Any] | None) -> None:
        with self._database.write() as c:
            c.execute('update conversations set draft=? where id=?', (json.dumps(draft, ensure_ascii=False) if draft else None, ident))
