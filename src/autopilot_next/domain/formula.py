"""The small language of calculated fields and rules, such as ``workdays(start, end)`` or ``quantity * item.price``.

Python's parser reads the text and this module walks the tree itself. Nothing is compiled or evaluated by Python, and
anything outside the list below is refused when the app is saved.
"""

import ast
import datetime as dt
import operator
from collections.abc import Callable, Mapping
from functools import lru_cache
from typing import Any

LONGEST = 300
_DEEPEST = 20


class FormulaError(ValueError):
    pass


def _date(value: Any) -> dt.date | None:
    if value in (None, ''):
        return None
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        raise FormulaError(f'“{value}” is not a date.') from None


def _days(first: Any, last: Any) -> int | None:
    """From the first to the last day, both counted."""
    a, b = _date(first), _date(last)
    return None if a is None or b is None else (b - a).days + 1


def _workdays(first: Any, last: Any) -> int | None:
    """Monday to Friday, both ends counted. Holidays are not known here."""
    a, b = _date(first), _date(last)
    if a is None or b is None:
        return None
    if b < a:
        return 0
    weeks, rest = divmod((b - a).days + 1, 7)
    return weeks * 5 + sum((a.weekday() + i) % 7 < 5 for i in range(rest))


def _numbers(values: tuple[Any, ...]) -> list[float]:
    return [v for v in values if isinstance(v, int | float)]


FUNCTIONS: dict[str, tuple[int, int, Callable[..., Any]]] = {
    'days': (2, 2, _days),
    'workdays': (2, 2, _workdays),
    'today': (0, 0, lambda: dt.date.today().isoformat()),
    'year': (1, 1, lambda v: d.year if (d := _date(v)) else None),
    'month': (1, 1, lambda v: d.month if (d := _date(v)) else None),
    'blank': (1, 1, lambda v: v in (None, '')),
    'when': (3, 3, lambda test, yes, no: yes if test else no),
    'min': (2, 8, lambda *v: min(_numbers(v), default=None)),
    'max': (2, 8, lambda *v: max(_numbers(v), default=None)),
    'round': (1, 2, lambda v, digits=0: None if v is None else round(v, int(min(digits, 6)))),
    'abs': (1, 1, lambda v: None if v is None else abs(v)),
    'length': (1, 1, lambda v: len(str(v or ''))),
}

_MATHS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_COMPARE = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
}  # fmt: skip


@lru_cache(maxsize=512)
def parse(text: str) -> ast.expr:
    if len(text) > LONGEST:
        raise FormulaError('A formula may have at most 300 characters.')
    try:
        tree = ast.parse(text.strip(), mode='eval').body
    except (SyntaxError, ValueError, RecursionError):
        raise FormulaError(f'“{text}” is not a formula.') from None
    _check(tree, 0)
    return tree


def _check(node: ast.AST, depth: int) -> None:
    if depth > _DEEPEST:
        raise FormulaError('This formula is nested too deeply.')
    match node:
        case ast.Constant(value=value) if value is None or isinstance(value, str | int | float | bool):
            return
        case ast.Name():
            return
        case ast.Attribute(value=ast.Name(), attr=attr) if not attr.startswith('_'):
            return
        case ast.BoolOp(values=parts):
            found = parts
        case ast.UnaryOp(op=ast.Not() | ast.USub(), operand=part):
            found = [part]
        case ast.BinOp(left=a, op=op, right=b) if type(op) in _MATHS:
            found = [a, b]
        case ast.Compare(left=a, ops=ops, comparators=rest) if all(type(o) in _COMPARE for o in ops):
            found = [a, *rest]
        case ast.IfExp(test=a, body=b, orelse=c):
            found = [a, b, c]
        case ast.Tuple(elts=parts) | ast.List(elts=parts) if all(isinstance(p, ast.Constant) for p in parts):
            found = parts
        case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name in FUNCTIONS:
            low, high, _ = FUNCTIONS[name]
            if not low <= len(args) <= high:
                raise FormulaError(f'{name} needs {low} to {high} values.')
            found = args
        case _:
            raise FormulaError('A formula may only use fields, numbers, texts, + - * /, comparisons, and, or, not and the listed functions.')
    for part in found:
        _check(part, depth + 1)


def names(text: str) -> set[str]:
    """The fields that a formula reads, as ``name`` or ``link.name``."""
    tree = parse(text)
    attributes = {a.value.id: a for a in ast.walk(tree) if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name)}
    found = {f'{a.value.id}.{a.attr}' for a in ast.walk(tree) if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name)}
    # By node and not by name, because a field may be called like a function.
    calls = {id(c.func) for c in ast.walk(tree) if isinstance(c, ast.Call)}
    return found | {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and id(n) not in calls and n.id not in attributes}


type Lookup = Mapping[str, Any]


def value(text: str, record: Lookup) -> Any:
    """What the formula means for one record. ``record[link]`` is the linked record as another mapping, or None."""
    try:
        return _value(parse(text), record)
    except (TypeError, ZeroDivisionError, OverflowError):
        return None


def _value(node: ast.expr, record: Lookup) -> Any:
    match node:
        case ast.Constant(value=constant):
            return constant
        case ast.Name(id=name):
            return record.get(name)
        case ast.Attribute(value=ast.Name(id=link), attr=name):
            other = record.get(link)
            return other.get(name) if isinstance(other, Mapping) else None
        case ast.BoolOp(op=ast.And(), values=parts):
            return all(_value(p, record) for p in parts)
        case ast.BoolOp(values=parts):
            return any(_value(p, record) for p in parts)
        case ast.UnaryOp(op=ast.Not(), operand=part):
            return not _value(part, record)
        case ast.UnaryOp(operand=part):
            found = _value(part, record)
            return None if found is None else -found
        case ast.BinOp(left=left, op=op, right=right):
            a, b = _value(left, record), _value(right, record)
            if a is None or b is None:
                return None
            if isinstance(a, str) or isinstance(b, str):
                if not (isinstance(op, ast.Add) and isinstance(a, str) and isinstance(b, str)):
                    return None
                return (a + b)[:2000]
            found = _MATHS[type(op)](a, b)
            return round(found, 6) if isinstance(found, float) else found
        case ast.Compare(left=left, ops=ops, comparators=rest):
            a = _value(left, record)
            for op, other in zip(ops, rest, strict=True):
                b = _value(other, record)
                ordered = not isinstance(op, ast.Eq | ast.NotEq | ast.In | ast.NotIn)
                if ordered and (a is None or b is None):
                    return False
                if not _COMPARE[type(op)](a, b):
                    return False
                a = b
            return True
        case ast.IfExp(test=test, body=yes, orelse=no):
            return _value(yes if _value(test, record) else no, record)
        case ast.Tuple(elts=parts) | ast.List(elts=parts):
            return tuple(_value(p, record) for p in parts)
        case ast.Call(func=ast.Name(id=name), args=args):
            return FUNCTIONS[name][2](*(_value(a, record) for a in args))
    raise FormulaError('This formula cannot be used.')
