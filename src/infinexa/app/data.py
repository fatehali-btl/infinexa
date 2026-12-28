"""Working with the records of an application: who may see and change what, rules, approvals, balances and reports.

Every change is checked here, whatever screen or file it comes from. The interface only hides what would be refused.
"""

import csv
import datetime as dt
import hashlib
import io
import sqlite3
import zipfile
from collections.abc import Callable, Iterator, Mapping
from dataclasses import replace
from typing import Any

from infinexa.domain import data, formula
from infinexa.domain.apps import App
from infinexa.domain.data import DataModel, Entity, Field, Figure, Move, Tally
from infinexa.domain.roles import ALLOWED, May
from infinexa.domain.validation import ROW
from infinexa.persistence.apps import SavedApp
from infinexa.persistence.database import Database
from infinexa.persistence.people import Member, People
from infinexa.persistence.records import Record, Records
from infinexa.persistence.runs import TAKEN_OVER, RunRow, RunStep

MOST_SHOWN = 500
MOST_IMPORTED = 2000
LARGEST_IMPORT = 2_000_000
MOST_BALANCES = 2000
ACTS = ('view', 'create', 'edit', 'delete')
# How much of a date names the period of a balance.
_SPAN = {'all': 0, 'year': 4, 'month': 7}


class Snapshot:
    """The records of one app at one moment, with their links followed and calculated fields worked out."""

    def __init__(self, model: DataModel, records: list[Record]):
        self.model = model
        self.records = {r.id: r for r in records if model.entity(r.entity)}

    def of(self, entity: str) -> list[Record]:
        return [r for r in self.records.values() if r.entity == entity]

    def view(self, record: Record) -> 'Row':
        return Row(self, record)

    def linked(self, field: Field, value: Any) -> Record | None:
        found = self.records.get(value) if isinstance(value, str) else None
        return found if found and found.entity == field.to else None

    def title(self, record: Record | None) -> str:
        if record is None:
            return ''
        entity = self.model.entity(record.entity)
        assert entity  # noqa: S101 - only records of known entities are kept
        field = entity.field(entity.title)
        value = self.view(record).get(entity.title)
        if field and field.kind == 'link':
            value = self.title(self.linked(field, record.data.get(field.name)))
        return str(value) if value not in (None, '') else '(no name)'


class Row(Mapping):
    """A record as formulas see it: a link is the linked record."""

    def __init__(self, snapshot: Snapshot, record: Record):
        self._snapshot, self._record = snapshot, record
        self._entity = snapshot.model.entity(record.entity)

    def __getitem__(self, name: str) -> Any:
        if name == 'status' and self._entity and self._entity.flow:
            return self._record.status
        field = self._entity.field(name) if self._entity else None
        if field is None:
            raise KeyError(name)
        if field.formula:
            return formula.value(field.formula, self)
        value = self._record.data.get(name)
        if field.kind == 'link':
            found = self._snapshot.linked(field, value)
            return self._snapshot.view(found) if found else None
        if field.kind == 'flag':
            return bool(value)
        return value

    def __iter__(self) -> Iterator[str]:
        return iter([f.name for f in self._entity.fields] if self._entity else [])

    def __len__(self) -> int:
        return len(self._entity.fields) if self._entity else 0


class Who:
    """What one person may do in one app."""

    def __init__(self, member: Member, roles: list[str], snapshot: Snapshot):
        self.user, self.roles, self.snapshot = member.user, set(roles), snapshot
        # Who may change the app itself may also work with everything in it.
        self.manages = May.EDIT in ALLOWED[member.role]

    def owner_of(self, entity: Entity, values: Mapping[str, Any]) -> str:
        field = entity.field(entity.owner) if entity.owner else None
        if field is None:
            return ''
        if field.kind == 'person':
            return values.get(field.name) or ''
        other = self.snapshot.linked(field, values.get(field.name))
        target = self.snapshot.model.entity(field.to)
        return (other.data.get(target.owner) or '') if other and target else ''

    def is_own(self, record: Record) -> bool:
        entity = self.snapshot.model.entity(record.entity)
        if entity is None:
            return False
        return self.owner_of(entity, record.data) == self.user if entity.owner else record.author == self.user

    def _grants(self, entity: Entity, act: str) -> list[data.Access]:
        return [a for a in entity.access if a.role in self.roles and act in a.may]

    def ever(self, entity: Entity, act: str) -> bool:
        return self.manages or bool(self._grants(entity, act))

    def may(self, record: Record, act: str) -> bool:
        entity = self.snapshot.model.entity(record.entity)
        if entity is None:
            return False
        return self.manages or any(not a.own or self.is_own(record) for a in self._grants(entity, act))

    def only_own(self, entity: Entity, act: str) -> bool:
        grants = self._grants(entity, act)
        return not self.manages and bool(grants) and all(a.own for a in grants)

    def moves(self, record: Record) -> list[Move]:
        entity = self.snapshot.model.entity(record.entity)
        if entity is None or entity.flow is None or not self.may(record, 'view'):
            return []
        return [
            m for m in entity.flow.moves if record.status in m.start and (self.manages or self.roles & set(m.roles)) and not (m.not_own and self.is_own(record))
        ]

    def open(self, record: Record) -> bool:
        """Whether the fields can still be changed."""
        entity = self.snapshot.model.entity(record.entity)
        flow = entity.flow if entity else None
        return flow is None or record.status in (flow.open or (flow.first,))


class DataApps:
    def __init__(self, database: Database, people: People, runs: Any = None, flows: Any = None):
        self.store = Records(database)
        self.database, self.people, self.runs, self.flows = database, people, runs, flows

    def _open(self, saved: SavedApp, member: Member, connection: sqlite3.Connection | None = None) -> tuple[DataModel, Snapshot, Who]:
        model = saved.app.data
        if model is None:
            raise ValueError('This app keeps no records.')
        snapshot = Snapshot(model, self.store.all(saved.id, connection))
        return model, snapshot, Who(member, self.store.roles(saved.id).get(member.user, []), snapshot)

    @staticmethod
    def _entity(model: DataModel, name: str) -> Entity:
        entity = model.entity(name)
        if entity is None:
            raise ValueError('This part of the app no longer exists.')
        return entity

    def names(self, workspace: str) -> dict[str, str]:
        return {m['id']: m['name'] for m in self.people.members(workspace)}

    # What the interface needs to draw the app.

    def describe(self, saved: SavedApp, member: Member) -> dict[str, Any]:
        self.collect(saved)
        model, snapshot, who = self._open(saved, member)
        entities = []
        for entity in model.entities:
            if not who.ever(entity, 'view'):
                continue
            entities.append(
                entity.model_dump(mode='json', include={'name', 'label', 'plural', 'title', 'owner', 'flow'})
                | {
                    'fields': [f.model_dump(mode='json', exclude={'was', 'formula'}) | {'calculated': bool(f.formula)} for f in entity.fields],
                    'can': {act: who.ever(entity, act) for act in ACTS},
                    'count': sum(who.may(r, 'view') for r in snapshot.of(entity.name)),
                }
            )
        figures = [{'label': f.label, 'value': self._figure(snapshot, who, f)} for f in model.figures if who.ever(self._entity(model, f.entity), 'view')]
        return {
            'entities': entities,
            'roles': [r.model_dump() for r in model.roles],
            'mine': sorted(who.roles),
            'manages': who.manages,
            'figures': figures,
            'tallies': [{'name': t.name, 'label': t.label} for t in model.tallies if who.ever(self._entity(model, t.source), 'view')],
            'reports': [{'name': r.name, 'label': r.label} for r in model.reports if who.ever(self._entity(model, r.entity), 'view')],
            'people': [{'id': i, 'name': n} for i, n in self.names(member.workspace).items()],
        }

    def rows(
        self,
        saved: SavedApp,
        member: Member,
        entity_name: str,
        search: str = '',
        sort: str = '',
        descending: bool = False,
        filters: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        self.collect(saved)
        model, snapshot, who = self._open(saved, member)
        entity = self._entity(model, entity_name)
        if not who.ever(entity, 'view'):
            raise PermissionError(f'You have no role in this app that may see {entity.plural.lower()}. Ask who manages it.')
        people = self.names(member.workspace)
        found = [self._shown(snapshot, who, entity, r, people) for r in snapshot.of(entity.name) if who.may(r, 'view')]
        for name, wanted in (filters or {}).items():
            found = [r for r in found if str(r['status'] if name == 'status' else r['values'].get(name)) == wanted]
        if search.strip():
            word = search.strip().casefold()
            found = [r for r in found if any(word in str(t).casefold() for t in (*r['texts'].values(), r['state']))]
        field = entity.field(sort)
        if sort == 'status':
            found.sort(key=lambda r: r['state'].casefold(), reverse=descending)
        elif field:

            def key(row: dict[str, Any]) -> tuple[int, Any]:
                raw = row['values'].get(sort)
                if isinstance(raw, int | float) and not isinstance(raw, bool):
                    return (0, raw)
                return (1, str(row['texts'].get(sort, '')).casefold())

            found.sort(key=key, reverse=descending)
        else:
            found.reverse()  # The newest first.
        options = {
            f.name: [{'id': r.id, 'title': snapshot.title(r)} for r in snapshot.of(f.to) if who.may(r, 'view')] for f in entity.fields if f.kind == 'link'
        }
        return {'rows': found[:MOST_SHOWN], 'total': len(found), 'options': options}

    def _text(self, snapshot: Snapshot, field: Field, value: Any, record: Record, people: dict[str, str]) -> str:
        if value in (None, ''):
            return ''
        if field.kind == 'link':
            return snapshot.title(snapshot.linked(field, record.data.get(field.name)))
        if field.kind == 'person':
            return people.get(value, 'Somebody who has left')
        if isinstance(value, bool):
            return 'Yes' if value else 'No'
        if isinstance(value, float):
            return f'{value:.2f}'.rstrip('0').rstrip('.')
        return str(value)

    def _shown(self, snapshot: Snapshot, who: Who, entity: Entity, record: Record, people: dict[str, str]) -> dict[str, Any]:
        view = snapshot.view(record)
        values = {f.name: record.data.get(f.name) if f.kind == 'link' else view.get(f.name) for f in entity.fields}
        state = next((s.label for s in entity.flow.states if s.name == record.status), '') if entity.flow else ''
        return {
            'id': record.id, 'revision': record.revision, 'status': record.status, 'state': state, 'values': values,
            'texts': {f.name: self._text(snapshot, f, values[f.name], record, people) for f in entity.fields},
            'moves': [{'name': m.name, 'label': m.label} for m in who.moves(record)],
            'edit': who.may(record, 'edit') and who.open(record),
            'delete': who.may(record, 'delete') and (who.manages or who.open(record)),
        }  # fmt: skip

    def history(self, saved: SavedApp, member: Member, ident: str) -> list[dict[str, Any]]:
        _, snapshot, who = self._open(saved, member)
        record = snapshot.records.get(ident)
        if record is None or not who.may(record, 'view'):
            raise ValueError('This record no longer exists.')
        people = self.names(member.workspace)
        return [h | {'by': people.get(h['user'], 'An automation' if h['user'] == 'automation' else 'Somebody')} for h in self.store.history(saved.id, ident)]

    # Changing.

    def save(self, saved: SavedApp, member: Member, entity_name: str, given: dict[str, Any], ident: str = '', revision: int = 0) -> str:
        with self.store.write() as c:
            model, snapshot, who = self._open(saved, member, c)
            return self._save(c, saved, member, model, snapshot, who, entity_name, given, ident, revision)

    def _current(self, snapshot: Snapshot, who: Who, entity: str, ident: str, revision: int) -> Record:
        record = snapshot.records.get(ident)
        if record is None or record.entity != entity or not who.may(record, 'view'):
            raise ValueError('This record no longer exists.')
        if record.revision != revision:
            raise ValueError('Somebody changed this record in the meantime. Look at it again.')
        return record

    def _save(
        self, c: sqlite3.Connection, saved: SavedApp, member: Member, model: DataModel, snapshot: Snapshot, who: Who,
        entity_name: str, given: dict[str, Any], ident: str, revision: int,
    ) -> str:  # fmt: skip
        entity = self._entity(model, entity_name)
        old = self._current(snapshot, who, entity.name, ident, revision) if ident else None
        act = 'edit' if old else 'create'
        if not (who.may(old, act) if old else who.ever(entity, act)):
            raise PermissionError(f'You may not {"change this" if old else "add " + entity.plural.lower()}.')
        if old and not who.open(old):
            state = next((s.label for s in entity.flow.states if s.name == old.status), old.status) if entity.flow else ''
            raise ValueError(f'This record is “{state}” and can no longer be changed.')
        unknown = [n for n in given if not (f := entity.field(n)) or f.formula]
        if unknown:
            raise ValueError(f'These fields cannot be entered: {", ".join(unknown)}.')
        # What earlier versions of the app stored stays in the record.
        values: dict[str, Any] = dict(old.data) if old else {f.name: f.default for f in entity.fields if f.default is not None and not f.formula}
        people = self.names(member.workspace)
        for field in entity.fields:
            if field.formula or field.name not in given:
                continue
            value = data.convert(field, given[field.name])
            if value is not None and field.kind == 'link':
                target = snapshot.linked(field, value)
                unchanged = old is not None and old.data.get(field.name) == value
                if target is None or not (unchanged or who.may(target, 'view')):
                    raise ValueError(f'“{field.label}”: choose one from the list.')
            if value is not None and field.kind == 'person' and value not in people:
                raise ValueError(f'“{field.label}”: this person is not a member of the workspace.')
            values[field.name] = value
        if who.only_own(entity, act) and entity.owner:
            self._claim(snapshot, who, entity, values)
        status = old.status if old else (entity.flow.first if entity.flow else '')
        candidate = Record(ident or 'new', entity.name, values, status, old.author if old else member.user, 0, 0, revision)
        self._check(snapshot, entity, candidate)
        self._balances(snapshot, candidate, assume=True)
        if old:
            self.store.change(c, saved.id, old, values, status, member.user, 'changed')
            return old.id
        if len(snapshot.records) >= data.MOST_RECORDS:
            raise ValueError(f'An app can keep {data.MOST_RECORDS} records. Delete old ones first.')
        return self.store.add(c, saved.id, entity.name, values, status, member.user)

    @staticmethod
    def _claim(snapshot: Snapshot, who: Who, entity: Entity, values: dict[str, Any]) -> None:
        """Somebody who works with their own records only cannot write one in the name of another."""
        field = entity.field(entity.owner)
        assert field  # noqa: S101 - checked with the definition
        if not values.get(field.name):
            if field.kind == 'person':
                values[field.name] = who.user
            else:
                target = snapshot.model.entity(field.to)
                mine = [r.id for r in snapshot.of(field.to) if target and r.data.get(target.owner) == who.user]
                if not mine:
                    raise ValueError(f'You have no entry under “{field.label}” yet. Ask who manages the app to add you.')
                values[field.name] = mine[0]
        if who.owner_of(entity, values) != who.user:
            raise PermissionError(f'“{field.label}”: you may only enter your own.')

    def _check(self, snapshot: Snapshot, entity: Entity, record: Record) -> None:
        view = snapshot.view(record)
        for field in entity.fields:
            if field.formula:
                continue
            value = record.data.get(field.name)
            if field.required and data.blank(value):
                raise ValueError(f'Fill in “{field.label}”.')
            if field.unique and not data.blank(value):
                same = str(value).casefold()
                if any(r.id != record.id and str(r.data.get(field.name)).casefold() == same for r in snapshot.of(entity.name)):
                    raise ValueError(f'“{field.label}” is taken: {value}.')
        for rule in entity.rules:
            if not formula.value(rule.check, view):
                raise ValueError(rule.message)

    # Balances.

    @staticmethod
    def _counts(snapshot: Snapshot, tally: Tally, record: Record, assume: bool = False) -> tuple[tuple[str, ...], float, str] | None:
        """The balance that a record belongs to, by how much and in which period, or None when it does not count."""
        key = tuple(record.data.get(b) or '' for b in tally.by)
        if not all(key):
            return None
        view = snapshot.view(record)
        if not assume and tally.counts and not formula.value(tally.counts, view):
            return None
        period = str(record.data.get(tally.date) or '')[: _SPAN[tally.period]]
        amount = formula.value(tally.amount, view)
        return (key, float(amount), period) if isinstance(amount, int | float) else None

    def _start(self, snapshot: Snapshot, tally: Tally, key: tuple[str, ...]) -> float:
        source = snapshot.model.entity(tally.source)
        assert source  # noqa: S101
        linked: dict[str, Any] = {}
        for name, ident in zip(tally.by, key, strict=True):
            field = source.field(name)
            found = snapshot.linked(field, ident) if field else None
            linked[name] = snapshot.view(found) if found else None
        value = formula.value(tally.start, linked)
        return float(value) if isinstance(value, int | float) else 0.0

    def _left(self, snapshot: Snapshot, tally: Tally, key: tuple[str, ...], period: str, without: str = '') -> float:
        used = 0.0
        for record in snapshot.of(tally.source):
            found = self._counts(snapshot, tally, record) if record.id != without else None
            if found and (found[0], found[2]) == (key, period):
                used += found[1]
        return self._start(snapshot, tally, key) + (-used if tally.direction == 'subtract' else used)

    def _balances(self, snapshot: Snapshot, candidate: Record, assume: bool = False, gone: bool = False) -> None:
        """A change must not take a balance below zero. assume counts a record that is only being asked for."""
        for tally in snapshot.model.tallies:
            if not tally.never_below_zero or tally.source != candidate.entity:
                continue
            old = snapshot.records.get(candidate.id)
            after = Snapshot(snapshot.model, list((snapshot.records | {candidate.id: candidate}).values()))
            new = None if gone else self._counts(after, tally, candidate, assume)
            before = self._counts(snapshot, tally, old, assume=True) if old else None
            # Each year or month has a balance of its own, so a request for January is checked against January.
            for key, period in {(f[0], f[2]) for f in (new, before) if f}:
                left = self._left(after, tally, key, period, without=candidate.id)
                if new and (new[0], new[2]) == (key, period):
                    left += -new[1] if tally.direction == 'subtract' else new[1]
                was = self._left(snapshot, tally, key, period)
                if left < -1e-9 and left < was - 1e-9:
                    free = self._left(snapshot, tally, key, period, without=candidate.id)
                    raise ValueError(f'This is more than there is. {tally.label}: {free:g} left.')

    def remove(self, saved: SavedApp, member: Member, entity_name: str, ident: str, revision: int) -> None:
        with self.store.write() as c:
            model, snapshot, who = self._open(saved, member, c)
            entity = self._entity(model, entity_name)
            record = self._current(snapshot, who, entity.name, ident, revision)
            if not who.may(record, 'delete') or not (who.manages or who.open(record)):
                raise PermissionError('You may not delete this.')
            for other in model.entities:
                links = [f for f in other.fields if f.kind == 'link' and f.to == entity.name]
                used = sum(any(r.data.get(f.name) == ident for f in links) for r in snapshot.of(other.name))
                if used:
                    raise ValueError(f'This is used by {used} {(other.label if used == 1 else other.plural).lower()}. Delete or change those first.')
            self._balances(snapshot, record, gone=True)
            self.store.remove(c, saved.id, ident, member.user)

    def move(self, saved: SavedApp, member: Member, entity_name: str, ident: str, move_name: str, revision: int) -> None:
        """Approve, reject or another step of the flow."""
        with self.store.write() as c:
            model, snapshot, who = self._open(saved, member, c)
            entity = self._entity(model, entity_name)
            record = self._current(snapshot, who, entity.name, ident, revision)
            move = next((m for m in who.moves(record) if m.name == move_name), None)
            if move is None:
                raise PermissionError('You may not do this with this record.')
            moved = replace(record, status=move.end)
            after = Snapshot(model, list((snapshot.records | {ident: moved}).values()))
            self._check(after, entity, moved)
            self._balances(snapshot, moved)
            self.store.change(c, saved.id, record, record.data, move.end, member.user, move.label)
            done = f'{move.label}: {entity.label} in {saved.app.name}'
        self.database.audit('Record decided', done)

    # Who has which role.

    def members(self, saved: SavedApp, workspace: str) -> list[dict[str, Any]]:
        roles = self.store.roles(saved.id)
        return [m | {'app_roles': roles.get(m['id'], [])} for m in self.people.members(workspace)]

    def set_roles(self, saved: SavedApp, workspace: str, user: str, roles: list[str]) -> None:
        known = {r.name for r in saved.app.data.roles} if saved.app.data else set()
        if user not in self.names(workspace):
            raise ValueError('This person is not a member of the workspace.')
        if set(roles) - known:
            raise ValueError('This role does not exist in the app.')
        self.store.set_roles(saved.id, user, roles)
        self.database.audit('App roles changed', f'{saved.app.name}: {", ".join(roles) or "none"}')

    # Balances and reports as tables.

    def _figure(self, snapshot: Snapshot, who: Who, figure: Figure) -> float:
        if not figure.balance:
            return self._measure(snapshot, [r for r in snapshot.of(figure.entity) if who.may(r, 'view')], figure.measure, figure.of, figure.where)
        tally = next(t for t in snapshot.model.tallies if t.name == figure.balance)
        return float(sum(bool(low) for *_, low in self._balance_rows(snapshot, who, tally)))

    def _balance_rows(self, snapshot: Snapshot, who: Who, tally: Tally) -> list[tuple[tuple[str, ...], float, float, bool | None]]:
        """Each balance that the person may see: its key, what it started with, what is left, and whether it is low (None without a level)."""
        source = self._entity(snapshot.model, tally.source)
        keys: list[tuple[str, ...]] = [()]
        for field in (f for b in tally.by if (f := source.field(b))):
            visible = [r.id for r in snapshot.of(field.to) if who.may(r, 'view')]
            keys = [(*k, i) for k in keys for i in visible][:MOST_BALANCES]
        now = dt.date.today().isoformat()[: _SPAN[tally.period]]
        rows = []
        for key in keys:
            left, start = self._left(snapshot, tally, key, now), self._start(snapshot, tally, key)
            linked = snapshot.records.get(key[0]) if len(key) == 1 else None
            level = formula.value(tally.low, snapshot.view(linked)) if tally.low and linked else None
            low = None if level is None else left <= float(level) + 1e-9
            rows.append((key, start, left, low))
        return rows

    def balances(self, saved: SavedApp, member: Member, name: str) -> dict[str, Any]:
        model, snapshot, who = self._open(saved, member)
        tally = next((t for t in model.tallies if t.name == name), None)
        if tally is None:
            raise ValueError('This balance no longer exists.')
        source = self._entity(model, tally.source)
        fields = [f for b in tally.by if (f := source.field(b))]
        rows = []
        for key, start, left, low in self._balance_rows(snapshot, who, tally):
            row = {
                'keys': [snapshot.title(snapshot.records.get(i)) for i in key],
                'start': round(start, 4),
                'used': round(start - left if tally.direction == 'subtract' else left - start, 4),
                'left': round(left, 4),
            }
            rows.append(row | ({'low': low} if low is not None else {}))
        return {'columns': [f.label for f in fields], 'direction': tally.direction, 'rows': sorted(rows, key=lambda r: r['keys'])}

    @staticmethod
    def _measure(snapshot: Snapshot, records: list[Record], measure: str, of: str, where: str) -> float:
        if where:
            records = [r for r in records if formula.value(where, snapshot.view(r))]
        if measure == 'count':
            return len(records)
        numbers = [v for r in records if isinstance(v := snapshot.view(r).get(of), int | float)]
        if not numbers:
            return 0
        return round(sum(numbers) / (len(numbers) if measure == 'average' else 1), 2)

    def _group(self, snapshot: Snapshot, record: Record, path: str, people: dict[str, str]) -> str:
        name, _, part = path.partition(':')
        head, _, tail = name.partition('.')
        entity = snapshot.model.entity(record.entity)
        assert entity  # noqa: S101
        if head == 'status' and entity.flow:
            return next((s.label for s in entity.flow.states if s.name == record.status), record.status)
        field = entity.field(head)
        if field is None:
            return ''
        if tail:
            other = snapshot.linked(field, record.data.get(head))
            return self._group(snapshot, other, f'{tail}:{part}' if part else tail, people) if other else '(none)'
        value = record.data.get(head) if field.kind == 'link' else snapshot.view(record).get(head)
        if part:
            return str(value or '')[: 7 if part == 'month' else 4] or '(none)'
        return self._text(snapshot, field, value, record, people) or '(none)'

    def report(self, saved: SavedApp, member: Member, name: str) -> dict[str, Any]:
        self.collect(saved)
        model, snapshot, who = self._open(saved, member)
        report = next((r for r in model.reports if r.name == name), None)
        if report is None:
            raise ValueError('This report no longer exists.')
        entity = self._entity(model, report.entity)
        people = self.names(member.workspace)
        groups: dict[tuple[str, ...], list[Record]] = {}
        for record in snapshot.of(entity.name):
            if who.may(record, 'view') and (not report.where or formula.value(report.where, snapshot.view(record))):
                groups.setdefault(tuple(self._group(snapshot, record, g, people) for g in report.group), []).append(record)
        rows = [{'keys': list(k), 'value': self._measure(snapshot, records, report.measure, report.of, '')} for k, records in sorted(groups.items())]
        return {'columns': [_heading(model, entity, g) for g in report.group], 'measure': _measured(entity, report.measure, report.of), 'rows': rows}

    # Files.

    def export(self, saved: SavedApp, member: Member, entity_name: str, kind: str) -> tuple[bytes, str]:
        entity = self._entity(saved.app.data, entity_name) if saved.app.data else None
        if entity is None:
            raise ValueError('This app keeps no records.')
        found = self.rows(saved, member, entity.name)['rows']
        head = [f.label for f in entity.fields] + (['Status'] if entity.flow else [])
        lines = []
        for row in reversed(found):
            line = [row['values'][f.name] if f.kind in ('number', 'flag') else row['texts'][f.name] for f in entity.fields]
            lines.append(line + ([row['state']] if entity.flow else []))
        if kind == 'xlsx':
            from openpyxl import Workbook

            book = Workbook()
            sheet = book.active
            assert sheet  # noqa: S101
            sheet.title = entity.plural[:31].translate(str.maketrans('[]:*?/\\', '-------'))
            for n, line in enumerate((head, *lines), 1):
                for m, value in enumerate(line, 1):
                    cell = sheet.cell(n, m, value)
                    # Text stays text. A spreadsheet would run what starts with = as a formula.
                    if isinstance(value, str):
                        cell.data_type = 's'
            out = io.BytesIO()
            book.save(out)
            return out.getvalue(), f'{entity.plural}.xlsx'
        text = io.StringIO()
        writer = csv.writer(text)
        for line in (head, *lines):
            writer.writerow([f"'{v}" if isinstance(v, str) and v[:1] in ('=', '+', '-', '@', '\t') else v for v in line])
        return ('\ufeff' + text.getvalue()).encode('utf-8'), f'{entity.plural}.csv'

    def read_file(self, saved: SavedApp, member: Member, entity_name: str, content: bytes, only_check: bool = False) -> dict[str, Any]:
        """Add the rows of a CSV or Excel file. All of them, or none when one of them is wrong."""
        if len(content) > LARGEST_IMPORT:
            raise ValueError('This file is larger than 2 MB. Split it.')
        table = _table(content)
        if len(table) < 2:
            raise ValueError('The file needs a first row with the names of the columns, and at least one row below it.')
        if len(table) - 1 > MOST_IMPORTED:
            raise ValueError(f'At most {MOST_IMPORTED} rows at a time.')
        added, wrong = 0, list[str]()
        try:
            with self.store.write() as c:
                model, snapshot, who = self._open(saved, member, c)
                entity = self._entity(model, entity_name)
                if not who.ever(entity, 'create'):
                    raise PermissionError(f'You may not add {entity.plural.lower()}.')
                by_name = {n.casefold(): f for f in entity.fields if not f.formula for n in (f.name, f.label)}
                columns = [by_name.get(str(h).strip().casefold()) for h in table[0]]
                if not any(columns):
                    raise ValueError(f'No column is named like a field. Expected: {", ".join(f.label for f in entity.fields if not f.formula)}.')
                people = {n.casefold(): i for i, n in self.names(member.workspace).items()}
                for number, line in enumerate(table[1:], 2):
                    if all(data.blank(v) for v in line):
                        continue
                    try:
                        given = {}
                        for field, value in zip(columns, line, strict=False):
                            if field and not data.blank(value):
                                given[field.name] = _import_value(snapshot, field, value, people)
                        ident = self._save(c, saved, member, model, snapshot, who, entity.name, given, '', 0)
                        # The next rows see this one, for unique values and balances.
                        snapshot.records[ident] = next(r for r in self.store.all(saved.id, c) if r.id == ident)
                        added += 1
                    except (ValueError, PermissionError) as error:
                        wrong.append(f'Row {number}: {error}')
                        if len(wrong) >= 20:
                            break
                if wrong or only_check:
                    raise _Undo
        except _Undo:
            pass
        return {'added': 0 if wrong or only_check else added, 'ready': 0 if wrong else added, 'problems': wrong}

    # Runs of the automation behind an app.

    def collect(self, saved: SavedApp) -> None:
        """Add a record for each finished step that a feed names. Each result is added once, whoever reads first."""
        model = saved.app.data
        if not model or not model.feeds or not saved.workflow or self.runs is None:
            return
        known = self.store.known(saved.id)
        new: list[tuple[str, str, dict[str, Any], str]] = []
        for run in reversed(self.runs.recent(100, saved.workflow)):
            if run.finished is None:
                continue
            flow = rows = None
            for step in self.runs.steps(run.id):
                for feed in model.feeds:
                    if step.step != feed.step and not (step.step.startswith(feed.step + '_') and step.step[len(feed.step) + 1 :].isdigit()):
                        continue
                    entity = model.entity(feed.entity)
                    if entity is None or str(step.state) == 'skipped':
                        continue
                    flow = flow or self.flows.version(run.workflow, run.version)
                    params = flow.step(step.step).params
                    rows = rows if rows is not None else self.runs.rows(run.id)
                    for result in rows.get(step.step) or [step]:
                        # The run that did it has added it.
                        if result.detail.startswith(TAKEN_OVER) or (isinstance(result, RunRow) and result.started is None):
                            continue
                        place = f'{step.step}.{result.n}' if isinstance(result, RunRow) else step.step
                        ident = hashlib.sha256(f'{run.id}/{place}/{feed.entity}'.encode()).hexdigest()[:32]
                        if ident not in known:
                            values = self._fed(feed.values, entity, result, params, result.finished or run.finished)
                            new.append((ident, entity.name, values, entity.flow.first if entity.flow else ''))
        if new:
            with self.store.write() as c:
                for ident, entity_name, values, status in new:
                    if not c.execute('select 1 from records where id=?', (ident,)).fetchone():
                        self.store.add(c, saved.id, entity_name, values, status, 'automation', ident)

    @staticmethod
    def _fed(wanted: dict[str, str], entity: Entity, result: RunStep | RunRow, params: dict[str, Any], at: float) -> dict[str, Any]:
        """The fields of a record from one result."""
        own = result.value['values'] if isinstance(result, RunRow) else {}
        values: dict[str, Any] = {}
        for name, source in wanted.items():
            field = entity.field(name)
            if not field or field.formula:
                continue
            kind, _, key = source.partition('.')
            match kind:
                case 'output':
                    raw = result.data.get(key, own.get(key))
                case 'param':
                    raw = params.get(key)
                    raw = ROW.sub(lambda m: own.get(m[1], ''), raw) if own and isinstance(raw, str) else raw
                case 'status':
                    raw = str(result.state)
                case _:
                    raw = dt.datetime.fromtimestamp(at).astimezone().isoformat()
            try:
                values[name] = data.convert(field, raw)
            except ValueError:
                values[name] = None
        return values

    # Changing the definition.

    def adapt(self, old: SavedApp, app: App, user: str) -> Callable[[sqlite3.Connection, str], None] | None:
        """What the save of a new definition does with the records, in the same transaction."""
        if old.app.data is None or app.data is None or old.app.data == app.data:
            return None
        self.plan(old, app)
        before, after = old.app.data, app.data

        def apply(c: sqlite3.Connection, ident: str) -> None:
            changed, change = data.migrate(before, after, self._plain(old.id, c))
            if change.refused:
                raise ValueError(' '.join(change.refused))
            self.store.rewrite(c, ident, changed, user)

        return apply

    def _plain(self, app: str, c: sqlite3.Connection | None = None) -> list[dict[str, Any]]:
        return [{'id': r.id, 'entity': r.entity, 'status': r.status, 'data': r.data} for r in self.store.all(app, c)]

    def plan(self, old: SavedApp, app: App) -> data.Change:
        """What a new definition would do, before anything is changed. Raises when it cannot be done."""
        if old.app.data is None or app.data is None:
            return data.Change()
        _, change = data.migrate(old.app.data, app.data, self._plain(old.id))
        if change.refused:
            raise ValueError(' '.join(change.refused))
        return change


class _Undo(Exception):
    """Takes back an import that was only checked or that had mistakes."""


def _table(content: bytes) -> list[list[Any]]:
    if content[:2] == b'PK':
        from openpyxl import load_workbook

        try:
            book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            sheet = book.worksheets[0]
            rows = [list(r) for _, r in zip(range(MOST_IMPORTED + 2), sheet.iter_rows(values_only=True), strict=False)]
            book.close()
        except (OSError, KeyError, ValueError, IndexError, zipfile.BadZipFile) as error:
            raise ValueError('This Excel file cannot be read.') from error
        return rows
    try:
        text = content.decode('utf-8-sig')
        first = text.split('\n', 1)[0]
        separator = max((',', ';', '\t'), key=first.count)
        return [list(r) for r in csv.reader(io.StringIO(text), delimiter=separator)]
    except (UnicodeDecodeError, csv.Error) as error:
        raise ValueError('This file is neither an Excel file nor a CSV file with UTF-8 text.') from error


def _import_value(snapshot: Snapshot, field: Field, value: Any, people: dict[str, str]) -> Any:
    if isinstance(value, dt.datetime | dt.date):
        return value.isoformat()
    text = str(value).strip()
    if field.kind == 'link':
        found = [r.id for r in snapshot.of(field.to) if snapshot.title(r).casefold() == text.casefold()]
        if len(found) != 1:
            raise ValueError(f'“{field.label}”: {"no" if not found else "more than one"} entry is called “{text}”.')
        return found[0]
    if field.kind == 'person':
        if text.casefold() not in people:
            raise ValueError(f'“{field.label}”: nobody in the workspace is called “{text}”.')
        return people[text.casefold()]
    if isinstance(value, str) and text[:1] == "'" and text[1:2] in ('=', '+', '-', '@'):
        return text[1:]
    return value


def _heading(model: DataModel, entity: Entity, path: str) -> str:
    name, _, part = path.partition(':')
    head, _, tail = name.partition('.')
    if head == 'status':
        return 'Status'
    field = entity.field(head)
    label = field.label if field else head
    if tail and field and (other := model.entity(field.to)):
        label = _heading(model, other, tail)
    return f'{label} ({part})' if part else label


def _measured(entity: Entity, measure: str, of: str) -> str:
    if measure == 'count':
        return 'Number'
    field = entity.field(of)
    label = field.label if field else of
    return f'Total {label.lower()}' if measure == 'sum' else f'Average {label.lower()}'
