"""The SQLite file and its migrations.

A migration that was released is never edited. Each runs once, all missing ones in a single transaction.
"""

import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from infinexa import brand

WAIT = 15
# In the data folder.
FILE = f'{brand.IDENTIFIER}.sqlite'
COPIES = 'backups'

MIGRATIONS: tuple[tuple[str, ...], ...] = (
    (
        'create table settings(name text primary key, value text not null)',
        """create table workflows(id text primary key, name text not null, owner text not null, version integer not null,
            active integer not null default 0, created real not null, removed real)""",
        """create table versions(workflow text not null references workflows, version integer not null, body text not null,
            behaviour text not null, created real not null, origin text not null, primary key(workflow, version))""",
        """create table approvals(id integer primary key, workflow text not null, version integer not null,
            behaviour text not null, bindings text not null, risks text not null, approved real not null, revoked real)""",
        'create index approvals_of on approvals(workflow, version)',
        'create table watching(workflow text primary key, cursor real, handled text, problem text)',
        # start_key makes a start unique for good: the same schedule time or the same files cannot start twice.
        """create table runs(id text primary key, workflow text not null, version integer not null, owner text not null,
            reason text not null, start_key text not null unique, external text, state text not null,
            started real not null, finished real, files text not null default '[]', problem text not null default '',
            seen integer not null default 0)""",
        'create index runs_of on runs(workflow, started)',
        'create index open_runs on runs(id) where finished is null',
        """create table run_steps(run text not null references runs, step text not null, n integer not null,
            state text not null, detail text not null default '', files text not null default '[]', started real,
            finished real, primary key(run, step))""",
        """create table engine_links(workflow text primary key, version integer not null, external text not null,
            path text not null, active integer not null)""",
        """create table conversations(id text primary key, title text not null, created real not null,
            updated real not null, draft text)""",
        """create table messages(id integer primary key, conversation text not null references conversations,
            role text not null, text text not null, extra text not null default '{}', created real not null)""",
        'create index messages_of on messages(conversation, id)',
        'create table audit(id integer primary key, at real not null, event text not null, detail text not null)',
    ),
    # The version that somebody turned down. It asks for no approval until it changes.
    ('alter table workflows add column rejected integer',),
    # Applications with their own interface, extensions, notices, and people with roles.
    (
        "alter table run_steps add column data text not null default '{}'",
        'alter table conversations add column pinned integer not null default 0',
        'alter table conversations add column archived integer not null default 0',
        "alter table conversations add column owner text not null default 'owner'",
        'create table users(id text primary key, name text not null, password text, created real not null, disabled integer not null default 0)',
        'create table workspaces(id text primary key, name text not null, created real not null)',
        """create table members(workspace text not null references workspaces, user text not null references users, role text not null,
            primary key(workspace, user))""",
        "insert into users(id,name,created) values('owner','You',0)",
        "insert into workspaces values('personal','Personal',0)",
        "insert into members values('personal','owner','owner')",
        """create table apps(id text primary key, workspace text not null references workspaces, name text not null, version integer not null,
            workflow text, pinned integer not null default 0, archived real, removed real, created real not null, updated real not null)""",
        """create table app_versions(app text not null references apps, version integer not null, definition text not null, config text not null,
            workflow_version integer, author text not null, note text not null, created real not null, primary key(app, version))""",
        """create table extensions(id text primary key, version text not null, sha256 text not null, enabled integer not null,
            permissions text not null, previous text not null default '[]', installed real not null)""",
        'create table notices(id integer primary key, at real not null, run text, text text not null, seen integer not null default 0)',
        'create table decisions(run text not null, step text not null, text text not null, answer text, asked real not null, primary key(run, step))',
        'create table remembered(app text not null, key text not null, at real not null, primary key(app, key))',
    ),
    # Groups of applications, what a person wants the assistant to remember, and what became of suggestions.
    (
        "alter table apps add column category text not null default ''",
        'create table memories(id integer primary key, user text not null, name text not null, value text not null, created real not null)',
        'create unique index memory_of on memories(user, name collate nocase)',
        'create table suggestions(user text not null, key text not null, state text not null, until real, primary key(user, key))',
    ),
    # What the people of an application enter into it, who changed it, and who has which role in it.
    (
        """create table records(id text primary key, app text not null references apps, entity text not null, data text not null,
            status text not null default '', author text not null, created real not null, updated real not null,
            revision integer not null default 1, removed real)""",
        'create index records_of on records(app, entity) where removed is null',
        """create table record_events(id integer primary key, record text not null, app text not null references apps, at real not null,
            user text not null, action text not null, changes text not null default '{}')""",
        'create index events_of on record_events(app, record, id)',
        """create table app_members(app text not null references apps, user text not null references users, role text not null,
            primary key(app, user, role))""",
    ),
    # Projects inside a workspace, and memory that belongs to a person, workspace, project, app or chat. Apps and chats of before stay without a project.
    (
        """create table projects(id text primary key, workspace text not null references workspaces, name text not null, description text not null default '',
            icon text not null default 'folder', instructions text not null default '', private integer not null default 0,
            personal integer not null default 1, author text not null, created real not null, updated real not null, archived real, removed real)""",
        'create index projects_of on projects(workspace) where removed is null',
        """create table project_members(project text not null references projects, user text not null references users, role text not null,
            primary key(project, user))""",
        """create table project_items(id integer primary key, project text not null references projects, kind text not null, name text not null,
            value text not null, more text not null default '{}', created real not null)""",
        'create unique index project_item_of on project_items(project, kind, name collate nocase)',
        """create table project_events(id integer primary key, project text not null references projects, at real not null, user text not null,
            event text not null, detail text not null default '')""",
        'create index project_events_of on project_events(project, id)',
        'alter table apps add column project text references projects',
        'create index apps_of_project on apps(project) where project is not null',
        'alter table conversations add column project text references projects',
        "alter table memories add column scope text not null default 'personal'",
        "alter table memories add column place text not null default ''",
        'alter table memories add column enabled integer not null default 1',
        'alter table memories add column until real',
        'update memories set place=user',
        'drop index memory_of',
        'create unique index memory_of on memories(scope, place, name collate nocase)',
        """create table templates(id text primary key, workspace text not null references workspaces, project text references projects, name text not null,
            body text not null, author text not null, created real not null)""",
    ),
    # One result for each row or file that a step ran for, and which earlier run a run repeats.
    (
        """create table run_rows(run text not null references runs, step text not null, n integer not null, title text not null, value text not null,
            state text not null, detail text not null default '', files text not null default '[]', data text not null default '{}',
            started real, finished real, primary key(run, step, n))""",
        'alter table runs add column repeats text',
    ),
    # The record that started a run, as it was then.
    (
        'alter table runs add column given text',
        # Steps or rows for which a run that goes on must not use an earlier result.
        'alter table runs add column anew text',
        'create index events_in_order on record_events(app, id)',
    ),
    # Files of records. The content is the last column, so that a question about names and sizes does not read it.
    (
        """create table record_files(id text primary key, app text not null references apps, record text not null references records, name text not null,
            size integer not null, author text not null, added real not null, content blob not null)""",
        'create index files_of on record_files(app, record)',
    ),
)


def copy_of(root: Path, version: int) -> Path:
    """Where the data are kept as they were before they were converted from this version."""
    return root / COPIES / f'version-{version}.sqlite'


class Database:
    """Opens a connection for each use, so that any thread and both processes may call it."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            # Lets the window read while the agent writes. It is a property of the file.
            connection.execute('pragma journal_mode=wal')
        self._migrate()
        # Never used. While one connection is open, closing another does not make SQLite tidy up the file each time.
        self._open = sqlite3.connect(self.path, check_same_thread=False)
        self._open.execute('select 1 from settings').close()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=WAIT, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute('pragma foreign_keys=on')
        connection.execute('pragma synchronous=full')
        return connection

    def _migrate(self) -> None:
        with self.write() as c:
            version = c.execute('pragma user_version').fetchone()[0]
            if version > len(MIGRATIONS):
                raise ValueError(f'These data belong to a newer version. Update {brand.NAME} to open them.')
            if 0 < version < len(MIGRATIONS):
                self._keep(version)
            for statements in MIGRATIONS[version:]:
                for statement in statements:
                    c.execute(statement)
            c.execute(f'pragma user_version={len(MIGRATIONS):d}')

    def _keep(self, version: int) -> None:
        """A build of before cannot open what is converted now. The copy is its way back, see copies.py. Without it nothing is converted."""
        kept = copy_of(self.path.parent, version)
        kept.parent.mkdir(exist_ok=True)
        part = kept.with_suffix('.part')
        part.unlink(missing_ok=True)
        with closing(sqlite3.connect(self.path, timeout=WAIT)) as now, closing(sqlite3.connect(part)) as copy:
            now.backup(copy)
            copy.execute('pragma journal_mode=delete')
        part.replace(kept)

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """One transaction. All of it is kept, or nothing when an error leaves the block."""
        with closing(self._connect()) as c:
            c.execute('begin immediate')
            try:
                yield c
            except BaseException:
                c.execute('rollback')
                raise
            c.execute('commit')

    def read(self, sql: str, *values: object) -> list[sqlite3.Row]:
        with closing(sqlite3.connect(self.path, timeout=WAIT, isolation_level=None)) as c:
            c.row_factory = sqlite3.Row
            return c.execute(sql, values).fetchall()

    def audit(self, event: str, detail: str = '') -> None:
        from infinexa.kernel.redaction import clean

        with self.write() as c:
            c.execute('insert into audit(at,event,detail) values(?,?,?)', (time.time(), event, clean(detail)[:1000]))
