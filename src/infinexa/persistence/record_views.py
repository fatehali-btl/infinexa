"""The records of one app as people and formulas see them: links followed, calculated fields worked out."""

from collections.abc import Iterator, Mapping
from typing import Any

from infinexa.domain import formula
from infinexa.domain.data import DataModel, Field
from infinexa.persistence.records import Record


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


def shown(snapshot: Snapshot, field: Field, value: Any, record: Record, people: dict[str, str]) -> str:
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
