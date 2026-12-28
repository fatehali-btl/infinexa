"""Starting points that people made from their own apps. One that came from an app in a project stays in that project."""

import json
import time
import uuid
from dataclasses import dataclass

from infinexa.domain.apps import App
from infinexa.kernel.encoding import encode
from infinexa.persistence.database import Database
from infinexa.persistence.people import visible


@dataclass(frozen=True)
class OwnTemplate:
    id: str
    app: App
    author: str
    project: str
    created: float


class Templates:
    def __init__(self, database: Database):
        self._database = database

    def _find(self, workspace: str, more: str, *values: object) -> list[OwnTemplate]:
        seen, who = visible(workspace, 't.project')
        rows = self._database.read(f'select t.* from templates t where t.workspace=?{seen}{more}', workspace, *who, *values)
        return [OwnTemplate(r['id'], App.model_validate(json.loads(r['body'])), r['author'], r['project'] or '', r['created']) for r in rows]

    def all(self, workspace: str) -> list[OwnTemplate]:
        return self._find(workspace, ' order by t.name collate nocase')

    def get(self, workspace: str, ident: str) -> OwnTemplate:
        found = self._find(workspace, ' and t.id=?', ident)
        if not found:
            raise ValueError('This template no longer exists.')
        return found[0]

    def keep(self, workspace: str, app: App, author: str, project: str) -> str:
        ident = uuid.uuid4().hex
        with self._database.write() as c:
            c.execute(
                'insert into templates(id,workspace,project,name,body,author,created) values(?,?,?,?,?,?,?)',
                (ident, workspace, project or None, app.name, encode(app.model_dump(mode='json')), author, time.time()),
            )
        return ident

    def remove(self, workspace: str, ident: str) -> None:
        self.get(workspace, ident)
        with self._database.write() as c:
            c.execute('delete from templates where id=?', (ident,))
