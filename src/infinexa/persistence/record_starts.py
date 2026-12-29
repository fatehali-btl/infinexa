"""Records that start an app: one that is added, changed or deleted, reaches a state, or begins to meet a condition.

The history of the records is the queue. Each entry has a number that only grows, so nothing is missed while the program is closed,
and the number is part of the key of the run, so nothing starts twice.

A condition and a low balance have no entry of their own, because other records can cause them. They are worked out after each change
of the app. Who meets them is remembered, and who begins to meet them waits in line, both written at once.
"""

import datetime as dt
import json
import re
from dataclasses import dataclass, replace
from typing import Any

from infinexa.domain import formula
from infinexa.domain.apps import App
from infinexa.domain.data import DataModel, Entity, Tally, readable
from infinexa.domain.validation import ROW
from infinexa.domain.workflow import FROM_TRIGGER, RecordTrigger, Workflow
from infinexa.persistence import balances
from infinexa.persistence.database import Database
from infinexa.persistence.feeds import Feeds
from infinexa.persistence.record_views import Snapshot, shown
from infinexa.persistence.records import Record, Records

# How many entries of the history are read at once.
MOST = 200
# Values that every record has. No field can have the name of the state.
NAME, STATUS, CHANGES, BALANCE, BEFORE = 'record', 'status', 'changes', 'balance', 'before_'
# These have a value before and after.
COMPARED = ('changed', 'field', 'state')
# These are found by looking at all records.
FOUND = ('condition', 'low')

_WORDS = {'==': 'is', '!=': 'is not', '<=': 'is at most', '>=': 'is at least', '<': 'is below', '>': 'is above'}


@dataclass(frozen=True)
class Event:
    number: int
    title: str
    values: dict[str, str]


@dataclass(frozen=True)
class Source:
    """The app and the part of it that a start is about."""

    name: str
    version: int
    model: DataModel
    entity: Entity

    def happens(self, trigger: RecordTrigger) -> str:
        what, condition = self.entity.label, said(trigger.condition, self.entity)
        match trigger.event:
            case 'state':
                text = f'{what} is “{self.state(trigger.state)}”'
            case 'field':
                field = self.entity.field(trigger.field)
                text = f'{what}: “{field.label if field else trigger.field}” changed'
            case 'condition':
                return f'{what} begins to meet this in {self.name}: {condition}'
            case 'low':
                text = f'{what}: “{self.tally(trigger).label}” is low'
            case 'changed' | 'deleted':
                text = f'{what} was {trigger.event}'
            case _:
                text = f'New {what.lower()}'
        return f'{text} in {self.name}' + (f', only if {condition}' if condition else '')

    def state(self, name: str) -> str:
        return next((s.label for s in self.entity.flow.states if s.name == name), '') if self.entity.flow else ''

    def tally(self, trigger: RecordTrigger) -> Tally:
        return next(t for t in self.model.tallies if t.name == trigger.field)


def low_balances(model: DataModel, entity: str) -> list[Tally]:
    """The balances that can be low for a record of this kind."""
    found = []
    for tally in model.tallies:
        source = model.entity(tally.source)
        field = source.field(tally.by[0]) if source and tally.low and len(tally.by) == 1 else None
        if field and field.to == entity:
            found.append(tally)
    return found


def said(text: str, entity: Entity) -> str:
    """A condition with the names that people see."""
    names = {f.name: f'“{f.label}”' for f in entity.fields} | {STATUS: '“Status”'}
    parts = re.split(r"""('[^']*'|"[^"]*")""", text)
    for n in range(0, len(parts), 2):
        words = re.sub(r'==|!=|<=|>=|<|>', lambda m: _WORDS[m[0]], parts[n])
        parts[n] = re.sub(r'\b(?<!\.)[a-z][a-z0-9_]*\b(?!\s*\()', lambda m: names.get(m[0], m[0]), words)
    states = {s.name: s.label for s in entity.flow.states} if entity.flow else {}
    for n in range(1, len(parts), 2):
        if re.search(r'“Status” is( not)? $', parts[n - 1]):
            parts[n] = f'“{states.get(parts[n][1:-1], parts[n][1:-1])}”'
    return ''.join(parts)


def values_of(entity: Entity, event: str = 'added') -> list[dict[str, str]]:
    """What a step can use of the record that started it."""
    fields = ({STATUS: 'Status'} if entity.flow else {}) | {f.name: f.label for f in entity.fields}
    more = {CHANGES: 'What changed'} | {BEFORE + n: f'{label}, before' for n, label in fields.items()} if event in COMPARED else {}
    more |= {BALANCE: 'What is left'} if event == 'low' else {}
    return [{'name': n, 'label': label} for n, label in ({NAME: 'Its name'} | fields | more).items()]


class RecordStarts:
    def __init__(self, database: Database):
        self._database, self._records, self._feeds = database, Records(database), Feeds(database)
        self._people: dict[str, str] = {}

    def newest(self, app: str) -> int:
        """The entry after which everything is new."""
        return self._database.read('select coalesce(max(id),0) from record_events where app=?', app)[0][0]

    def collect(self, app: str) -> None:
        """Results that become records are records also when nobody opens the app."""
        self._feeds.collect(app)

    def begin(self, trigger: RecordTrigger) -> dict[str, Any]:
        """What is no event, because it is there already."""
        done: dict[str, Any] = {'entry': self.newest(trigger.app)}
        if trigger.event in FOUND:
            source = self.source(trigger)
            done |= {'true': sorted(self._meeting(trigger, source, self._snapshot(trigger, source))), 'waiting': [], **_now(source)}
        return done

    def source(self, trigger: RecordTrigger) -> Source:
        """Raises in words when something that the start needs is gone."""
        rows = self._database.read(
            'select a.name,a.version,v.definition from apps a join app_versions v on v.app=a.id and v.version=a.version where a.id=? and a.removed is null',
            trigger.app,
        )
        if not rows:
            raise ValueError('The app whose records start this one no longer exists.')
        name, version, definition = rows[0]
        model = App.model_validate_json(definition).data
        entity = model.entity(trigger.entity) if model else None
        if model is None or entity is None:
            raise ValueError(f'“{name}” no longer keeps the records that start this app. Choose them again.')
        if trigger.event == 'state' and not (entity.flow and any(s.name == trigger.state for s in entity.flow.states)):
            raise ValueError(f'The state that starts this app no longer exists in “{name}”. Choose it again.')
        if trigger.event == 'field' and entity.field(trigger.field) is None:
            raise ValueError(f'The field that starts this app no longer exists in “{name}”. Choose it again.')
        if trigger.event == 'low' and trigger.field not in {t.name for t in low_balances(model, entity.name)}:
            raise ValueError(f'The balance that starts this app no longer exists in “{name}”. Choose it again.')
        if trigger.event == 'condition' and not trigger.condition:
            raise ValueError('Say which condition starts this app.')
        if trigger.condition and (unknown := sorted(formula.names(trigger.condition) - readable(model, entity))):
            raise ValueError(f'The condition reads “{unknown[0]}”, which {entity.label.lower()} in “{name}” does not have.')
        return Source(name, version, model, entity)

    def check(self, workflow: Workflow) -> Source | None:
        """Whether the records and the values that the steps use are there. None when something else starts it."""
        trigger = workflow.trigger
        if not isinstance(trigger, RecordTrigger):
            return None
        source = self.source(trigger)
        known = {v['name'] for v in values_of(source.entity, trigger.event)}
        texts = [v for s in workflow.steps if s.over == FROM_TRIGGER for v in s.params.values() if isinstance(v, str)]
        if unknown := sorted({n for text in texts for n in ROW.findall(text)} - known):
            raise ValueError(f'{source.entity.label} in “{source.name}” has no “{unknown[0]}”. It has: {", ".join(sorted(known))}.')
        return source

    # What the history says.

    def since(self, trigger: RecordTrigger, source: Source, number: int) -> list[tuple[int, Event | None]]:
        """Each entry after a number, oldest first, with what it starts. The values are those right after the entry, also when more followed.

        A record that was deleted before its turn starts nothing, unless that is what is waited for.
        """
        # The first entry of a record is the one that added it, whatever a later step is called.
        rows = self._database.read(
            """select id,record,changes,not exists(select 1 from record_events b where b.app=e.app and b.record=e.record and b.id<e.id) as added,
            not exists(select 1 from record_events b where b.app=e.app and b.record=e.record and b.id>e.id) as last
            from record_events e where app=? and id>? order by id limit ?""",
            trigger.app, number, MOST,
        )  # fmt: skip
        found: list[tuple[int, Event | None]] = []
        snapshot = None
        for row in rows:
            changes = json.loads(row['changes'])
            if not _fits(row['added'], row['last'], changes, trigger, source.entity):
                found.append((row['id'], None))
                continue
            snapshot = snapshot or self._snapshot(trigger, source)
            found.append((row['id'], self._event(trigger, source, snapshot, row['id'], row['record'], None if row['added'] else changes)))
        return found

    def _event(self, trigger: RecordTrigger, source: Source, snapshot: Snapshot, number: int, ident: str, changes: dict[str, Any] | None) -> Event | None:
        now = snapshot.records.get(ident)
        if trigger.event == 'deleted':
            now = None if now else self._records.deleted(trigger.app, ident)
        if now is None or now.entity != trigger.entity:
            return None
        later = self._database.read('select changes from record_events where app=? and record=? and id>? order by id desc', trigger.app, ident, number)
        for row in later:
            now = _undone(now, json.loads(row['changes']))
        values = self._values(source, snapshot, now)
        if trigger.condition and not formula.value(trigger.condition, snapshot.view(now)):
            return None
        if trigger.event in COMPARED:
            # Before it was added there was nothing.
            before = dict.fromkeys(values, '') if changes is None else self._values(source, snapshot, _undone(now, changes))
            if trigger.event == 'field' and before[trigger.field] == values[trigger.field]:
                return None
            labels = {STATUS: 'Status'} | {f.name: f.label for f in source.entity.fields}
            moved = [n for n in labels if n in values and before[n] != values[n]]
            different = [f'{labels[n]}: {before[n] or "nothing"} → {values[n] or "nothing"}' for n in moved]
            if not different:
                return None
            more = {BEFORE + n: v for n, v in before.items() if n in labels} | {CHANGES: ', '.join(different)}
            values = more | values
        return Event(number, snapshot.title(now), values)

    def _values(self, source: Source, snapshot: Snapshot, record: Record) -> dict[str, str]:
        view = snapshot.view(record)
        values = {NAME: snapshot.title(record)} | {f.name: shown(snapshot, f, view.get(f.name), record, self._people) for f in source.entity.fields}
        return values | ({STATUS: source.state(record.status)} if source.entity.flow else {})

    # What is found by looking at all records.

    def quiet(self, trigger: RecordTrigger, handled: dict[str, Any]) -> bool:
        """Whether nothing can have changed. Cheap, because it is asked every second."""
        rows = self._database.read('select version from apps where id=? and removed is null', trigger.app)
        same = rows and handled.get('version') == rows[0][0] and handled.get('day') == dt.date.today().isoformat()
        return bool(same and not handled['waiting'] and self.newest(trigger.app) <= handled['entry'])

    def look(self, trigger: RecordTrigger, source: Source, handled: dict[str, Any]) -> dict[str, Any]:
        """What was handled, with the records in line that began to meet the condition since then."""
        newest, now = self.newest(trigger.app), _now(source)
        if newest <= handled['entry'] and all(handled.get(k) == v for k, v in now.items()):
            return handled
        meeting = self._meeting(trigger, source, self._snapshot(trigger, source))
        # Another version of the app may work things out in another way. That is no event of a record.
        began = sorted(meeting - set(handled['true'])) if handled.get('version') == source.version else []
        waiting = [*handled['waiting'], *([ident, max(newest, handled['entry']), now['day']] for ident in began)]
        return {'entry': newest, 'true': sorted(meeting), 'waiting': waiting, **now}

    def waited(self, trigger: RecordTrigger, source: Source, ident: str, number: int) -> Event | None:
        """What a record in line starts, with its values of now."""
        snapshot = self._snapshot(trigger, source)
        record = snapshot.records.get(ident)
        if record is None or record.entity != trigger.entity:
            return None
        values = self._values(source, snapshot, record)
        if trigger.event == 'low':
            values[BALANCE] = f'{balances.left(snapshot, source.tally(trigger), (ident,), balances.period(source.tally(trigger))):g}'
        return Event(number, snapshot.title(record), values)

    def _meeting(self, trigger: RecordTrigger, source: Source, snapshot: Snapshot) -> set[str]:
        records = snapshot.of(trigger.entity)
        if trigger.condition:
            records = [r for r in records if formula.value(trigger.condition, snapshot.view(r))]
        if trigger.event == 'low':
            low = balances.low(snapshot, source.tally(trigger))
            return {r.id for r in records if r.id in low}
        return {r.id for r in records}

    def _snapshot(self, trigger: RecordTrigger, source: Source) -> Snapshot:
        self._people = {r[0]: r[1] for r in self._database.read('select id,name from users')}
        return Snapshot(source.model, self._records.all(trigger.app))


def _now(source: Source) -> dict[str, Any]:
    """What can change an answer besides the records."""
    return {'version': source.version, 'day': dt.date.today().isoformat()}


def _undone(record: Record, changes: dict[str, Any]) -> Record:
    """The record before an entry of its history. A record that was added is followed only up to there."""
    old = {k: v[0] for k, v in changes.items() if isinstance(v, list) and len(v) == 2}
    return replace(record, status=old.pop(STATUS, record.status), data=record.data | old)


def _fits(added: bool, last: bool, changes: dict[str, Any], trigger: RecordTrigger, entity: Entity) -> bool:
    if added:
        return trigger.event == 'added' or (trigger.event == 'state' and bool(entity.flow and entity.flow.first == trigger.state))
    if trigger.event == 'state':
        # A change of state is written as [before, after]. No field can have this name.
        moved = changes.get(STATUS)
        return isinstance(moved, list) and moved[-1] == trigger.state
    if trigger.event == 'deleted':
        return last and not changes
    return trigger.event in ('changed', 'field') and bool(changes)
