"""Running balances, such as stock on hand: what counts, what it started with and what is left."""

import datetime as dt
from typing import Any

from infinexa.domain import formula
from infinexa.domain.data import Tally
from infinexa.persistence.record_views import Snapshot
from infinexa.persistence.records import Record

# How much of a date names the period.
SPAN = {'all': 0, 'year': 4, 'month': 7}


def period(tally: Tally) -> str:
    """The one of today."""
    return dt.date.today().isoformat()[: SPAN[tally.period]]


def counts(snapshot: Snapshot, tally: Tally, record: Record, assume: bool = False) -> tuple[tuple[str, ...], float, str] | None:
    """The balance that a record belongs to, by how much and in which period, or None when it does not count."""
    key = tuple(record.data.get(b) or '' for b in tally.by)
    if not all(key):
        return None
    view = snapshot.view(record)
    if not assume and tally.counts and not formula.value(tally.counts, view):
        return None
    span = str(record.data.get(tally.date) or '')[: SPAN[tally.period]]
    amount = formula.value(tally.amount, view)
    return (key, float(amount), span) if isinstance(amount, int | float) else None


def start(snapshot: Snapshot, tally: Tally, key: tuple[str, ...]) -> float:
    source = snapshot.model.entity(tally.source)
    assert source  # noqa: S101
    linked: dict[str, Any] = {}
    for name, ident in zip(tally.by, key, strict=True):
        field = source.field(name)
        found = snapshot.linked(field, ident) if field else None
        linked[name] = snapshot.view(found) if found else None
    value = formula.value(tally.start, linked)
    return float(value) if isinstance(value, int | float) else 0.0


def used(snapshot: Snapshot, tally: Tally, span: str, without: str = '') -> dict[tuple[str, ...], float]:
    """What counts for each balance in one period."""
    found: dict[tuple[str, ...], float] = {}
    for record in snapshot.of(tally.source):
        if record.id != without and (one := counts(snapshot, tally, record)) and one[2] == span:
            found[one[0]] = found.get(one[0], 0.0) + one[1]
    return found


def remains(snapshot: Snapshot, tally: Tally, key: tuple[str, ...], amount: float) -> float:
    return start(snapshot, tally, key) + (-amount if tally.direction == 'subtract' else amount)


def left(snapshot: Snapshot, tally: Tally, key: tuple[str, ...], span: str, without: str = '') -> float:
    return remains(snapshot, tally, key, used(snapshot, tally, span, without).get(key, 0.0))


def is_low(snapshot: Snapshot, tally: Tally, key: tuple[str, ...], rest: float) -> bool | None:
    """None when the balance has no low level."""
    linked = snapshot.records.get(key[0]) if tally.low and len(key) == 1 else None
    level = formula.value(tally.low, snapshot.view(linked)) if linked else None
    return None if level is None else rest <= float(level) + 1e-9


def low(snapshot: Snapshot, tally: Tally) -> set[str]:
    """The records whose balance is low today."""
    source = snapshot.model.entity(tally.source)
    field = source.field(tally.by[0]) if source else None
    amounts = used(snapshot, tally, period(tally))
    return {
        r.id for r in snapshot.of(field.to if field else '') if is_low(snapshot, tally, (r.id,), remains(snapshot, tally, (r.id,), amounts.get((r.id,), 0.0)))
    }
