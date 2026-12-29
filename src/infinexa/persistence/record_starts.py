"""Records that start an app: a new one, or one that reaches a state.

The history of the records is the queue. Each entry has a number that only grows, so nothing is missed while the program is
closed, and the number is part of the key of the run, so nothing starts twice.
"""

import json
from dataclasses import dataclass

from infinexa.domain.apps import App
from infinexa.domain.data import DataModel, Entity
from infinexa.domain.validation import ROW
from infinexa.domain.workflow import FROM_TRIGGER, RecordTrigger, Workflow
from infinexa.persistence.database import Database
from infinexa.persistence.record_views import Snapshot, shown
from infinexa.persistence.records import Records

# How many entries of the history are read at once.
MOST = 200
# Values that every record has. A field of the same name takes the place of the first one.
NAME, STATUS = 'record', 'status'


@dataclass(frozen=True)
class Event:
    number: int
    title: str
    values: dict[str, str]


@dataclass(frozen=True)
class Source:
    """The app and the part of it that a start is about."""

    name: str
    workspace: str
    model: DataModel
    entity: Entity

    def happens(self, trigger: RecordTrigger) -> str:
        state = next((s.label for s in self.entity.flow.states if s.name == trigger.state), '') if self.entity.flow else ''
        return f'{self.entity.label} is “{state}” in {self.name}' if state else f'New {self.entity.label.lower()} in {self.name}'


def values_of(entity: Entity) -> list[dict[str, str]]:
    """What a step can use of the record that started it."""
    found = {NAME: 'Its name'} | ({STATUS: 'Status'} if entity.flow else {}) | {f.name: f.label for f in entity.fields}
    return [{'name': n, 'label': label} for n, label in found.items()]


class RecordStarts:
    def __init__(self, database: Database):
        self._database, self._records = database, Records(database)

    def newest(self) -> int:
        """The entry after which everything is new."""
        return self._database.read('select coalesce(max(id),0) from record_events')[0][0]

    def source(self, trigger: RecordTrigger) -> Source:
        rows = self._database.read(
            'select a.name,a.workspace,v.definition from apps a join app_versions v on v.app=a.id and v.version=a.version where a.id=? and a.removed is null',
            trigger.app,
        )
        if not rows:
            raise ValueError('The app whose records start this one no longer exists.')
        name, workspace, definition = rows[0]
        model = App.model_validate_json(definition).data
        entity = model.entity(trigger.entity) if model else None
        if model is None or entity is None:
            raise ValueError(f'“{name}” no longer keeps the records that start this app. Choose them again.')
        if trigger.state and not (entity.flow and any(s.name == trigger.state for s in entity.flow.states)):
            raise ValueError(f'The state that starts this app no longer exists in “{name}”. Choose it again.')
        return Source(name, workspace, model, entity)

    def check(self, workflow: Workflow) -> Source | None:
        """Whether the records and the values that the steps use are there. None when something else starts it."""
        trigger = workflow.trigger
        if not isinstance(trigger, RecordTrigger):
            return None
        source = self.source(trigger)
        known = {v['name'] for v in values_of(source.entity)}
        texts = [v for s in workflow.steps if s.over == FROM_TRIGGER for v in s.params.values() if isinstance(v, str)]
        if unknown := sorted({n for text in texts for n in ROW.findall(text)} - known):
            raise ValueError(f'{source.entity.label} in “{source.name}” has no “{unknown[0]}”. It has: {", ".join(sorted(known))}.')
        return source

    def since(self, trigger: RecordTrigger, source: Source, number: int) -> list[tuple[int, Event | None]]:
        """Each entry after a number, oldest first, with what it starts. The values are those of now. A record that was deleted starts nothing."""
        # The first entry of a record is the one that added it, whatever a later step is called.
        rows = self._database.read(
            """select id,record,changes,not exists(select 1 from record_events b where b.app=e.app and b.record=e.record and b.id<e.id) as added
            from record_events e where app=? and id>? order by id limit ?""",
            trigger.app, number, MOST,
        )  # fmt: skip
        found: list[tuple[int, Event | None]] = []
        snapshot = None
        people: dict[str, str] = {}
        for row in rows:
            if not _fits(row['added'], json.loads(row['changes']), trigger, source.entity):
                found.append((row['id'], None))
                continue
            if snapshot is None:
                snapshot = Snapshot(source.model, self._records.all(trigger.app))
                people = dict(tuple(r) for r in self._database.read('select id,name from users'))
            record = snapshot.records.get(row['record'])
            if record is None or record.entity != trigger.entity:
                found.append((row['id'], None))
                continue
            view, flow = snapshot.view(record), source.entity.flow
            title = snapshot.title(record)
            values = {NAME: title} | {f.name: shown(snapshot, f, view.get(f.name), record, people) for f in source.entity.fields}
            if flow:
                values[STATUS] = next((s.label for s in flow.states if s.name == record.status), '')
            found.append((row['id'], Event(row['id'], title, values)))
        return found


def _fits(added: bool, changes: dict, trigger: RecordTrigger, entity: Entity) -> bool:
    if added:
        return not trigger.state or bool(entity.flow and entity.flow.first == trigger.state)
    # A change of state is written as [before, after]. Only the program itself writes a field of this name.
    moved = changes.get(STATUS)
    return bool(trigger.state) and isinstance(moved, list) and moved[-1] == trigger.state
