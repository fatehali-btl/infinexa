"""The records of an application: what it keeps, how it is checked, calculated, approved and reported.

A definition is data that a person, a model or a file may write. Nothing in it names a use case and nothing in it is
executed. Rules and calculations are formulas (domain/formula.py).
"""

import datetime as dt
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from pydantic import Field as Entry

from autopilot_next.domain import formula

NAME = r'[a-z][a-z0-9_]{0,39}'
# Words that mean something in every record, so no field may be called like them.
RESERVED = frozenset({'id', 'status', 'created', 'updated', 'author', 'revision'})
MOST_RECORDS = 20_000

type Kind = Literal['text', 'long_text', 'number', 'date', 'flag', 'choice', 'link', 'person']
type Act = Literal['view', 'create', 'edit', 'delete']


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)


class Field(_Strict):
    name: str = Entry(pattern=NAME)
    label: str = Entry(min_length=1, max_length=80)
    kind: Kind = 'text'
    help: str = Entry(default='', max_length=300)
    default: str | int | float | bool | None = None
    required: bool = False
    unique: bool = False
    options: tuple[str, ...] = Entry(default=(), max_length=100)
    low: float | None = None
    high: float | None = None
    # The entity that a link points to.
    to: str = ''
    # A calculated field is never typed and never stored.
    formula: str = Entry(default='', max_length=formula.LONGEST)
    # The earlier name, so that renaming keeps what was entered.
    was: str = ''


class Rule(_Strict):
    """Must be true for a record, or it is not saved."""

    check: str = Entry(min_length=1, max_length=formula.LONGEST)
    message: str = Entry(min_length=1, max_length=200)


class State(_Strict):
    name: str = Entry(pattern=NAME)
    label: str = Entry(min_length=1, max_length=40)


class Move(_Strict):
    """A change of state that somebody makes, such as approving."""

    name: str = Entry(pattern=NAME)
    label: str = Entry(min_length=1, max_length=40)
    start: tuple[str, ...] = Entry(min_length=1)
    end: str
    # Roles of the app that may do it. Who manages the app always may.
    roles: tuple[str, ...] = ()
    # Nobody decides about their own record.
    not_own: bool = False


class Flow(_Strict):
    states: tuple[State, ...] = Entry(min_length=2, max_length=12)
    moves: tuple[Move, ...] = Entry(min_length=1, max_length=20)
    # States in which the fields can still be changed. Empty for the first one only.
    open: tuple[str, ...] = ()

    @property
    def first(self) -> str:
        return self.states[0].name


class Access(_Strict):
    role: str
    may: tuple[Act, ...] = ('view',)
    # Only the records that belong to the person.
    own: bool = False


class Entity(_Strict):
    name: str = Entry(pattern=NAME)
    label: str = Entry(min_length=1, max_length=60)
    plural: str = Entry(min_length=1, max_length=60)
    fields: tuple[Field, ...] = Entry(min_length=1, max_length=40)
    # The field that stands for a record in lists and links.
    title: str
    # The field that says whose record it is: a person, or a link to an entity that has such a field.
    owner: str = ''
    rules: tuple[Rule, ...] = Entry(default=(), max_length=20)
    flow: Flow | None = None
    access: tuple[Access, ...] = Entry(default=(), max_length=10)
    was: str = ''

    def field(self, name: str) -> Field | None:
        return next((f for f in self.fields if f.name == name), None)


class AppRole(_Strict):
    name: str = Entry(pattern=NAME)
    label: str = Entry(min_length=1, max_length=40)


class Tally(_Strict):
    """A running balance, such as leave that is left or stock on hand: a start amount, plus or minus the records that count."""

    name: str = Entry(pattern=NAME)
    label: str = Entry(min_length=1, max_length=60)
    source: str
    # One or two links of the source. There is one balance for each combination of the records they point to.
    by: tuple[str, ...] = Entry(min_length=1, max_length=2)
    amount: str = Entry(min_length=1, max_length=formula.LONGEST)
    start: str = Entry(default='0', max_length=formula.LONGEST)
    direction: Literal['subtract', 'add'] = 'subtract'
    # Which records count. Empty for all of them.
    counts: str = Entry(default='', max_length=formula.LONGEST)
    # A formula of the fields of the linked record, such as "minimum_level": the balance is low when what is left is at or below it.
    # Needs one link in “by”. Empty when a balance has no low level.
    low: str = Entry(default='', max_length=formula.LONGEST)
    # Only the records whose date is in the current year or month.
    period: Literal['all', 'year', 'month'] = 'all'
    date: str = ''
    never_below_zero: bool = False


class Report(_Strict):
    name: str = Entry(pattern=NAME)
    label: str = Entry(min_length=1, max_length=80)
    entity: str
    # A field, link.field, or a date field followed by :month or :year.
    group: tuple[str, ...] = Entry(min_length=1, max_length=2)
    measure: Literal['count', 'sum', 'average'] = 'count'
    of: str = ''
    where: str = Entry(default='', max_length=formula.LONGEST)


class Figure(_Strict):
    """A number on the first page. With balance, it counts the balances of that running balance that are low."""

    label: str = Entry(min_length=1, max_length=60)
    balance: str = Entry(default='', max_length=40)
    entity: str
    measure: Literal['count', 'sum', 'average'] = 'count'
    of: str = ''
    where: str = Entry(default='', max_length=formula.LONGEST)


class Feed(_Strict):
    """Each finished run of a step adds a record. Values are output.name, param.name, status or time."""

    step: str
    entity: str
    values: dict[str, str] = Entry(min_length=1, max_length=20)


class DataModel(_Strict):
    entities: tuple[Entity, ...] = Entry(min_length=1, max_length=12)
    roles: tuple[AppRole, ...] = Entry(default=(), max_length=8)
    tallies: tuple[Tally, ...] = Entry(default=(), max_length=8)
    reports: tuple[Report, ...] = Entry(default=(), max_length=20)
    figures: tuple[Figure, ...] = Entry(default=(), max_length=8)
    feeds: tuple[Feed, ...] = Entry(default=(), max_length=8)

    def entity(self, name: str) -> Entity | None:
        return next((e for e in self.entities if e.name == name), None)


def readable(model: DataModel, entity: Entity) -> set[str]:
    """What a formula of this entity may read."""
    found = {f.name for f in entity.fields} | ({'status'} if entity.flow else set())
    for link in entity.fields:
        other = model.entity(link.to) if link.kind == 'link' else None
        if other:
            found |= {f'{link.name}.{f.name}' for f in other.fields} | ({f'{link.name}.status'} if other.flow else set())
    return found


def _formula(wrong: list[str], text: str, allowed: set[str], where: str) -> None:
    try:
        unknown = formula.names(text) - allowed
    except formula.FormulaError as error:
        wrong.append(f'{where}: {error}')
        return
    if unknown:
        wrong.append(f'{where} reads {", ".join(sorted(unknown))}, which does not exist')


def _twice(names: list[str], what: str) -> list[str]:
    return [f'two {what} are called {n}' for n in sorted({n for n in names if names.count(n) > 1})]


def problems(model: DataModel) -> list[str]:
    """What does not fit together, in words that a model can use to correct it."""
    wrong = _twice([e.name for e in model.entities], 'entities') + _twice([r.name for r in model.roles], 'roles')
    wrong += _twice([t.name for t in model.tallies], 'balances') + _twice([r.name for r in model.reports], 'reports')
    roles = {r.name for r in model.roles}
    for entity in model.entities:
        wrong += _entity(model, entity, roles)
    if wrong:
        return wrong
    wrong += _cycles(model)
    for tally in model.tallies:
        wrong += _tally(model, tally)
    for report in model.reports:
        entity = model.entity(report.entity)
        if entity is None:
            wrong.append(f'report {report.name} is about {report.entity}, which is not an entity')
            continue
        wrong += _measure(model, entity, report.measure, report.of, report.where, f'report {report.name}')
        known = readable(model, entity)
        for group in report.group:
            path, _, part = group.partition(':')
            if path not in known or part not in ('', 'month', 'year'):
                wrong.append(f'report {report.name} groups by {group}, which does not exist')
    for figure in model.figures:
        entity = model.entity(figure.entity)
        if figure.balance:
            tally = next((t for t in model.tallies if t.name == figure.balance), None)
            if tally is None or tally.source != figure.entity:
                wrong.append(f'the number “{figure.label}” counts a balance of {figure.entity} that does not exist')
            elif not tally.low:
                wrong.append(f'the number “{figure.label}” counts low balances, but {tally.label} has no low level')
        elif entity is None:
            wrong.append(f'the number “{figure.label}” is about {figure.entity}, which is not an entity')
        else:
            wrong += _measure(model, entity, figure.measure, figure.of, figure.where, f'the number “{figure.label}”')
    return wrong


def _entity(model: DataModel, entity: Entity, roles: set[str]) -> list[str]:
    at = entity.name
    wrong = _twice([f.name for f in entity.fields], f'fields of {at}')
    for f in entity.fields:
        if f.name in RESERVED:
            wrong.append(f'{at}.{f.name}: this name is reserved, choose another')
        if f.kind == 'link' and model.entity(f.to) is None:
            wrong.append(f'{at}.{f.name} links to {f.to or "nothing"}, which is not an entity')
        if f.kind == 'choice' and not f.options:
            wrong.append(f'{at}.{f.name} has no options')
        if f.formula and (f.kind in ('link', 'person') or f.required or f.unique):
            wrong.append(f'{at}.{f.name} is calculated, so it cannot be a link, a person, required or unique')
    if entity.field(entity.title) is None:
        wrong.append(f'the title of {at} is {entity.title}, which is not one of its fields')
    if entity.owner:
        owner = entity.field(entity.owner)
        other = model.entity(owner.to) if owner and owner.kind == 'link' else None
        linked = other.field(other.owner) if other else None
        if owner is None or not (owner.kind == 'person' or (linked and linked.kind == 'person')):
            wrong.append(f'the owner of {at} must be a person field, or a link to an entity whose owner is a person field')
    for access in entity.access:
        if access.role not in roles:
            wrong.append(f'{at} gives access to the role {access.role}, which does not exist')
    if wrong:
        return wrong
    known = readable(model, entity)
    for f in entity.fields:
        if f.formula:
            _formula(wrong, f.formula, known, f'{at}.{f.name}')
    for rule in entity.rules:
        _formula(wrong, rule.check, known, f'a rule of {at}')
    if flow := entity.flow:
        states = {s.name for s in flow.states}
        wrong += _twice([s.name for s in flow.states], f'states of {at}') + _twice([m.name for m in flow.moves], f'moves of {at}')
        wrong += [f'{at} can be changed in the state {s}, which does not exist' for s in flow.open if s not in states]
        for move in flow.moves:
            wrong += [f'the move {move.name} of {at} uses the state {s}, which does not exist' for s in (*move.start, move.end) if s not in states]
            wrong += [f'the move {move.name} of {at} names the role {r}, which does not exist' for r in move.roles if r not in roles]
    return wrong


def _cycles(model: DataModel) -> list[str]:
    """Calculated fields that need each other would never end."""
    seen: dict[tuple[str, str], bool] = {}

    def circles(entity: Entity, field: Field) -> bool:
        key = (entity.name, field.name)
        if key in seen:
            return seen[key]
        seen[key] = True
        for name in formula.names(field.formula):
            head, _, tail = name.partition('.')
            other, part = entity, head
            if tail:
                link = entity.field(head)
                target = model.entity(link.to) if link else None
                if target is None:
                    continue
                other, part = target, tail
            used = other.field(part)
            if used and used.formula and circles(other, used):
                return True
        seen[key] = False
        return False

    return [f'the calculation of {e.name}.{f.name} needs itself' for e in model.entities for f in e.fields if f.formula and circles(e, f)]


def _measure(model: DataModel, entity: Entity, measure: str, of: str, where: str, at: str) -> list[str]:
    wrong: list[str] = []
    if measure != 'count':
        field = entity.field(of)
        if field is None or (field.kind != 'number' and not field.formula):
            wrong.append(f'{at} needs “of” to name a number field of {entity.name}')
    if where:
        _formula(wrong, where, readable(model, entity), at)
    return wrong


def _tally(model: DataModel, tally: Tally) -> list[str]:
    at, source = f'balance {tally.name}', model.entity(tally.source)
    if source is None:
        return [f'{at} counts {tally.source}, which is not an entity']
    wrong: list[str] = []
    links = [source.field(b) for b in tally.by]
    if any(f is None or f.kind != 'link' for f in links):
        return [f'{at}: “by” must name link fields of {source.name}']
    known = readable(model, source)
    _formula(wrong, tally.amount, known, at)
    # The start amount is read from the linked records, which exist before anything was counted.
    _formula(wrong, tally.start, {n for n in known if n.split('.')[0] in tally.by and '.' in n}, f'the start of {at}')
    if tally.counts:
        _formula(wrong, tally.counts, known, at)
    if tally.low:
        target = model.entity(links[0].to) if len(links) == 1 and links[0] else None
        if target is None:
            wrong.append(f'{at}: “low” needs exactly one link in “by”')
        else:
            _formula(wrong, tally.low, {f.name for f in target.fields}, f'the low level of {at}')
    if tally.period != 'all':
        field = source.field(tally.date)
        if field is None or field.kind != 'date':
            wrong.append(f'{at} needs “date” to name a date field of {source.name}')
    return wrong


# One value.


def blank(value: Any) -> bool:
    return value is None or value == ''


def convert(field: Field, value: Any) -> Any:
    """The value as it is stored. Raises with a sentence for people. Links and persons are checked by who knows them."""
    if blank(value):
        return None
    match field.kind:
        case 'number':
            if isinstance(value, bool):
                raise ValueError(f'“{field.label}” needs a number.')
            try:
                number = float(_plain_number(value))
            except ValueError:
                raise ValueError(f'“{field.label}” needs a number.') from None
            if number != number or number in (float('inf'), float('-inf')):
                raise ValueError(f'“{field.label}” needs a number.')
            if field.low is not None and number < field.low:
                raise ValueError(f'“{field.label}” must be at least {field.low:g}.')
            if field.high is not None and number > field.high:
                raise ValueError(f'“{field.label}” must be at most {field.high:g}.')
            return int(number) if number.is_integer() else number
        case 'date':
            text = str(value).strip()
            try:
                return dt.date.fromisoformat(text[:10]).isoformat()
            except ValueError:
                raise ValueError(f'“{field.label}” needs a date such as 2026-03-31.') from None
        case 'flag':
            if isinstance(value, bool):
                return value
            word = str(value).strip().casefold()
            if word in ('true', 'yes', '1', 'false', 'no', '0'):
                return word in ('true', 'yes', '1')
            raise ValueError(f'“{field.label}” needs yes or no.')
        case 'choice':
            if str(value) not in field.options:
                raise ValueError(f'“{field.label}” must be one of: {", ".join(field.options)}.')
            return str(value)
        case _:
            text = str(value)
            longest = 4000 if field.kind == 'long_text' else 300
            if len(text) > longest:
                raise ValueError(f'“{field.label}” is too long.')
            return text.strip() or None


def _plain_number(value: Any) -> str:
    """“1,250.50” has a comma for thousands, and “2,5” from a European file has one for the fraction."""
    text = str(value).strip()
    if re.fullmatch(r'-?\d{1,3}(,\d{3})+(\.\d+)?', text):
        return text.replace(',', '')
    return text.replace(',', '.') if re.fullmatch(r'-?\d+,\d+', text) else text


# Changing the definition while there are records.


class Change(_Strict):
    """What a new definition does with what was entered."""

    lines: tuple[str, ...] = ()
    # Why it cannot be done. Nothing is changed while there is one.
    refused: tuple[str, ...] = ()


def _renamed[T: (Entity, Field)](new: T, old: dict[str, T]) -> T | None:
    """The earlier form of a part: by its name, by the name it had, or by a later name that is now taken back."""
    if new.name in old:
        return old[new.name]
    if new.was and new.was in old:
        return old[new.was]
    return next((o for o in old.values() if o.was == new.name), None)


def migrate(old: DataModel | None, new: DataModel, records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], Change]:
    """The records as the new definition reads them. A record is {id, entity, status, data}. Nothing entered is thrown away."""
    if old is None:
        return [], Change()
    lines: list[str] = []
    refused: list[str] = []
    changed: dict[str, dict[str, Any]] = {}
    before = {e.name: e for e in old.entities}
    used: set[str] = set()
    for entity in new.entities:
        earlier = _renamed(entity, before)
        if earlier is None:
            lines.append(f'New: {entity.plural}.')
            continue
        used.add(earlier.name)
        mine = [dict(r, data=dict(r['data'])) for r in records if r['entity'] == earlier.name]
        count = len(mine)
        if earlier.name != entity.name:
            lines.append(f'“{earlier.plural}” is now called “{entity.plural}”. Its {count} records move with it.')
            for record in mine:
                record['entity'] = entity.name
                changed[record['id']] = record
        fields = {f.name: f for f in earlier.fields}
        kept: set[str] = set()
        for field in entity.fields:
            was = _renamed(field, fields)
            kept |= {was.name} if was else set()
            if field.formula:
                if was is None or was.formula != field.formula:
                    lines.append(f'{entity.label}: “{field.label}” is calculated.')
                continue
            if was is None:
                lines.append(f'{entity.label}: new field “{field.label}”.')
            elif was.name != field.name:
                lines.append(f'{entity.label}: “{was.label}” is now “{field.label}”. What was entered stays.')
            bad, empty = 0, 0
            for record in mine:
                data = record['data']
                if was and was.name != field.name and was.name in data:
                    data[field.name] = data.pop(was.name)
                    changed[record['id']] = record
                value = data.get(field.name)
                if blank(value) and field.default is not None and (was is None or (field.required and not was.required)):
                    data[field.name] = value = field.default
                    changed[record['id']] = record
                if blank(value):
                    empty += 1
                    continue
                if field.kind not in ('link', 'person'):
                    try:
                        fitted = convert(field, value)
                    except ValueError:
                        bad += 1
                        continue
                    if fitted != value:
                        data[field.name] = fitted
                        changed[record['id']] = record
                elif was and (was.kind, was.to) != (field.kind, field.to):
                    bad += 1
            if bad:
                refused.append(f'{entity.label}: {bad} records have a value in “{field.label}” that does not fit the new kind or choices.')
            if empty and field.required and (was is None or not was.required):
                refused.append(f'{entity.label}: “{field.label}” is required, but {empty} records have nothing there. Give it a default.')
            if field.unique and not (was and was.unique):
                values = [str(r['data'].get(field.name)).casefold() for r in mine if not blank(r['data'].get(field.name))]
                if len(values) != len(set(values)):
                    refused.append(f'{entity.label}: “{field.label}” cannot be unique, because some records have the same value.')
        for name, was in fields.items():
            if name not in kept and not was.formula:
                lines.append(f'{entity.label}: “{was.label}” is no longer shown. What was entered is kept.')
        states = {s.name for s in entity.flow.states} if entity.flow else set()
        lost = sum(1 for r in mine if entity.flow and r['status'] and r['status'] not in states)
        if lost:
            refused.append(f'{entity.label}: {lost} records are in a state that the new definition does not have.')
        if entity.flow and (waiting := [r for r in mine if not r['status']]):
            lines.append(f'{entity.label}: {len(waiting)} records start as “{entity.flow.states[0].label}”.')
            for record in waiting:
                record['status'] = entity.flow.first
                changed[record['id']] = record
    lines += [f'“{e.plural}” is no longer shown. Its records are kept.' for e in old.entities if e.name not in used]
    lines += _parts(old, new)
    return ([] if refused else list(changed.values())), Change(lines=tuple(lines), refused=tuple(refused))


def _parts(old: DataModel, new: DataModel) -> list[str]:
    lines: list[str] = []
    for title, before, after in (
        ('Report', {r.name: r for r in old.reports}, {r.name: r for r in new.reports}),
        ('Balance', {t.name: t for t in old.tallies}, {t.name: t for t in new.tallies}),
        ('Role', {r.name: r for r in old.roles}, {r.name: r for r in new.roles}),
    ):
        lines += [f'{title} added: {after[n].label}.' for n in after if n not in before]
        lines += [f'{title} removed: {before[n].label}.' for n in before if n not in after]
        lines += [f'{title} changed: {after[n].label}.' for n in after if n in before and after[n] != before[n]]
    for entity in new.entities:
        earlier = old.entity(entity.name)
        if earlier is None:
            continue
        for what, a, b in (
            ('rules', earlier.rules, entity.rules),
            ('approval steps', earlier.flow, entity.flow),
            ('permissions', earlier.access, entity.access),
        ):
            if a != b:
                lines.append(f'{entity.label}: {what} changed.')
    return lines


def summary(model: DataModel) -> list[str]:
    """What an application with this definition keeps, for people."""
    lines = []
    for entity in model.entities:
        extra = ''
        if entity.flow:
            extra = f' With {", ".join(m.label.lower() for m in entity.flow.moves)}.'
        lines.append(f'**{entity.plural}**: {", ".join(f.label.lower() for f in entity.fields)}.{extra}')
    if model.tallies:
        lines.append(f'Kept up to date: {", ".join(t.label.lower() for t in model.tallies)}.')
    if model.reports:
        lines.append(f'Reports: {", ".join(r.label for r in model.reports)}.')
    if model.roles:
        lines.append(f'Roles: {", ".join(r.label for r in model.roles)}.')
    return lines


def slug(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '_', text.casefold()).strip('_')[:40] or 'item'
