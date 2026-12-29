"""Projects as people use them, and the one place that decides what a person may do in one."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from infinexa.app.studio import Studio, run_card
from infinexa.domain import preferences
from infinexa.domain import projects as rules
from infinexa.domain.roles import ALLOWED, May, Role
from infinexa.kernel.places import on_network
from infinexa.persistence.memories import Scope, secret
from infinexa.persistence.people import Member
from infinexa.persistence.projects import Project, Projects


class Workroom:
    def __init__(self, studio: Studio):
        self.studio, self.services = studio, studio.services
        self.store = Projects(studio.services.database)

    # Who may do what.

    def rights(self, who: Member, ident: str) -> frozenset[May]:
        """What this person may do in the project. Without a project what the workspace allows."""
        if not ident:
            return ALLOWED[who.role]
        project = self.store.get(who.workspace, ident)
        return rules.rights(who.role, project.private, project.archived, self.store.role(ident, who.user))

    def leads(self, who: Member, ident: str) -> bool:
        """Whether the person may archive or delete it and decide who takes part."""
        self.store.get(who.workspace, ident)
        return May.MANAGE in ALLOWED[who.role] or self.store.role(ident, who.user) in (Role.OWNER, Role.ADMINISTRATOR)

    def need(self, who: Member, ident: str, what: May) -> None:
        if what not in self.rights(who, ident):
            archived = bool(ident) and self.store.get(who.workspace, ident).archived
            raise PermissionError('This project is archived. Restore it first.' if archived else 'You may not do this in this project.')

    def need_lead(self, who: Member, ident: str) -> None:
        if not self.leads(who, ident):
            raise PermissionError('Only an owner or administrator of the project may do this.')

    # Looking.

    def card(self, who: Member, project: Project, apps: list | None = None) -> dict[str, Any]:
        mine = [a for a in (self.studio.store.all(who.workspace) if apps is None else apps) if a.project == project.id]
        return {
            'id': project.id, 'name': project.name, 'description': project.description, 'icon': project.icon, 'private': project.private,
            'archived': project.archived, 'updated': project.updated, 'apps': sum(not a.archived for a in mine),
            'may': sorted(self.rights(who, project.id)), 'leads': self.leads(who, project.id),
        }  # fmt: skip

    def all(self, who: Member) -> list[dict[str, Any]]:
        apps = self.studio.store.all(who.workspace)
        return [self.card(who, p, apps) for p in self.store.all(who.workspace)]

    def detail(self, who: Member, ident: str) -> dict[str, Any]:
        project = self.store.get(who.workspace, ident)
        return self.card(who, project) | {
            'instructions': project.instructions, 'personal': project.personal, 'items': self.store.items(ident), 'members': self.store.members(ident),
            'created': project.created, 'missing': self.missing(ident),
            'preferences': preferences.of_project(self.services.settings.get('preferences'), ident),
        }  # fmt: skip

    def missing(self, ident: str) -> dict[int, str]:
        """Entries that cannot be used as they are, by their number."""
        found, known = {}, {i.manifest.id for i in self.services.registry.installed()}

        def gone(path: Path, there: Callable[[], bool]) -> bool:
            # The network is asked only when somebody uses the entry. Else opening the page would wait for it, and sign in there.
            if on_network(path):
                return False
            try:
                return not there()
            except OSError:
                return True

        for one in self.store.items(ident):
            kind, value = one['kind'], one['value']
            path = Path(value)
            if kind == 'extension' and value not in known:
                found[one['id']] = 'This extension is not installed any more.'
            elif kind in ('folder', 'repository') and gone(path, path.is_dir):
                found[one['id']] = 'This folder is not there any more.'
            elif kind == 'repository' and gone(path / '.git', (path / '.git').exists):
                found[one['id']] = 'This folder is no repository any more.'
            elif kind == 'file' and gone(path, path.is_file):
                found[one['id']] = 'This file is not there any more.'
        return found

    def preferences(self, who: Member, ident: str) -> dict[str, Any]:
        self.store.get(who.workspace, ident)
        return preferences.of_project(self.services.settings.get('preferences'), ident)

    def prefer(self, who: Member, ident: str, key: str, value: Any) -> None:
        """None takes the choice of the project back."""
        self.need(who, ident, May.EDIT)
        known = preferences.BY_KEY.get(key)
        if known is None or 'project' not in known.scopes:
            raise ValueError('A project has no such setting.')
        checked = None if value is None else preferences.check(key, value)
        self.services.settings.change('preferences', lambda old: preferences.chosen(old, f'project:{ident}', key, checked))
        self.store.note(ident, who.user, 'Changed', known.label)

    def plan(self, who: Member, ident: str, days: int = 7) -> dict[str, Any]:
        """The automations of the project, and the next start of each that is known ahead."""
        self.store.get(who.workspace, ident)
        cards, starts = [], []
        for app in self.studio.store.all(who.workspace):
            if app.project != ident or app.archived or not app.app.steps:
                continue
            cards.append(self.studio.card(app))
            if app.workflow and (at := self.services.next_start(app.workflow, days)):
                starts.append({'at': at, 'app': app.id, 'name': app.app.name})
        return {'apps': cards, 'starts': sorted(starts, key=lambda s: s['at']), 'days': days, 'paused': bool(self.services.settings.get('paused'))}

    def history(self, who: Member, ident: str) -> list[dict[str, Any]]:
        """What people did in the project and what its apps did, the newest first."""
        self.store.get(who.workspace, ident)
        found = [e | {'kind': 'change', 'to': '', 'group': 'neutral'} for e in self.store.events(ident)]
        for app in self.studio.store.all(who.workspace):
            if app.project == ident and app.workflow:
                for run in self.services.runs.recent(20, app.workflow):
                    card = run_card(run)
                    found.append({'at': run.started, 'who': '', 'event': app.app.name, 'detail': f'{card["state"]}. {run.reason}', 'kind': 'run',
                                  'to': f'/activity/{run.id}', 'group': card['group']})  # fmt: skip
        return sorted(found, key=lambda e: e['at'], reverse=True)[:100]

    # Changing.

    def create(self, who: Member, name: str, **more: Any) -> str:
        if May.EDIT not in ALLOWED[who.role]:
            raise PermissionError('You may not make projects in this workspace.')
        return self.store.create(who.workspace, who.user, name, **more)

    def change(self, who: Member, ident: str, fields: dict[str, Any]) -> None:
        if 'private' in fields:
            self.need_lead(who, ident)
        self.need(who, ident, May.EDIT)
        self.store.change(who.workspace, ident, who.user, fields)

    def archive(self, who: Member, ident: str, archived: bool) -> None:
        """Its automations are switched off first, and stay off when it is restored."""
        self.need_lead(who, ident)
        if archived:
            for app in self.studio.store.all(who.workspace):
                if app.project == ident and app.workflow:
                    self.services.switch(app.workflow, False)
        self.store.archive(who.workspace, ident, who.user, archived)

    def duplicate(self, who: Member, ident: str, apps: bool) -> str:
        """The same instructions and entries, and if wanted copies of its apps. People, chats, memory, runs and approvals stay with the first one."""
        self.need(who, ident, May.VIEW)
        old = self.store.get(who.workspace, ident)
        made = self.create(who, f'{old.name[:70]} (copy)', description=old.description, icon=old.icon, instructions=old.instructions,
                           private=old.private, personal=old.personal)  # fmt: skip
        for one in self.store.items(ident):
            self.store.keep(made, who.user, one['kind'], one['name'], one['value'], one['more'])
        self.services.settings.change('preferences', lambda old: old | ({f'project:{made}': old[here]} if (here := f'project:{ident}') in old else {}))
        if apps:
            for app in self.studio.store.all(who.workspace):
                if app.project == ident and not app.archived:
                    self.studio.duplicate(who.workspace, app.id, who.name, made)
        return made

    def remove(self, who: Member, ident: str, name: str, apps: str) -> None:
        """name is typed by the person. apps says what becomes of the apps: “keep” puts them into no project, “delete” deletes them."""
        self.need_lead(who, ident)
        project = self.store.get(who.workspace, ident)
        if not project.archived:
            raise ValueError('Archive the project first.')
        if name.strip() != project.name:
            raise ValueError('The name does not fit, so nothing was deleted.')
        if apps not in ('keep', 'delete'):
            raise ValueError('Say what should become of its apps.')
        if apps == 'delete':
            for app in self.studio.store.all(who.workspace):
                if app.project == ident:
                    self.studio.remove(who.workspace, app.id)
        self.store.remove(who.workspace, ident, who.user)
        self.services.settings.change('preferences', lambda old: {k: v for k, v in old.items() if k != f'project:{ident}'})
        self.services.database.audit('Project deleted', project.name)

    def keep(self, who: Member, ident: str, body: dict[str, Any], number: int = 0) -> int:
        self.need(who, ident, May.EDIT)
        known = {i.manifest.id for i in self.services.registry.installed()}
        name, value, more = rules.item(body['kind'], body['name'], body['value'], body.get('more') or {}, secret, known)
        return self.store.keep(ident, who.user, body['kind'], name, value, more, number)

    def drop(self, who: Member, ident: str, number: int) -> None:
        self.need(who, ident, May.EDIT)
        self.store.drop(ident, who.user, number)

    def set_role(self, who: Member, ident: str, user: str, role: Role | None) -> None:
        self.need_lead(who, ident)
        self.store.set_role(who.workspace, ident, who.user, user, role)

    def move_app(self, who: Member, app: str, project: str) -> None:
        """Both sides have to allow it, because the app leaves one project and enters the other."""
        saved = self.studio.store.get(who.workspace, app)
        for one in {saved.project, project}:
            self.need(who, one, May.EDIT)
        if saved.project == project:
            return
        self.studio.store.place(who.workspace, app, project)
        for one, event in ((saved.project, 'App taken out'), (project, 'App added')):
            if one:
                self.store.note(one, who.user, event, saved.app.name)

    def move_chat(self, who: Member, chat: str, project: str) -> None:
        self.need(who, project, May.VIEW)
        self.services.conversations.place(chat, project)

    # Memory. Each scope belongs to a place, and the place says who may read and who may change it.

    def memory_place(self, who: Member, scope: str, place: str, change: bool, owns: Callable[[str], bool]) -> str:
        what = May.EDIT if change else May.VIEW
        match scope:
            case Scope.PERSONAL:
                return who.user
            case Scope.WORKSPACE:
                self.need(who, '', what)
                return str(who.workspace)
            case Scope.PROJECT:
                self.store.get(who.workspace, place)
                self.need(who, place, what)
                return place
            case Scope.APP:
                self.need(who, self.studio.store.get(who.workspace, place).project, what)
                return place
            case Scope.CHAT:
                if not owns(place):
                    raise ValueError('This chat no longer exists.')
                return place
        raise ValueError('There is no such memory.')
