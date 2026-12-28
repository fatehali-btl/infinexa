"""Check that spreadsheets open and have the expected columns. Uses only the standard library."""

import csv
import datetime as dt
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from infinexa.agent.operations import workbooks
from infinexa.agent.operations.files import incoming
from infinexa.agent.task import Task
from infinexa.domain.workflow import MOST_FOUND

_MAIN = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
# Bytes of one part of a workbook that are read. A small file can unpack to a huge one.
_LARGEST = 50_000_000


def check_tables(task: Task, a: dict, dry: bool) -> None:
    if task.files is None:
        task.log('The files are known only when the workflow runs.')
        return
    wanted = [c.strip() for c in a['columns'].split(',') if c.strip()]
    wrong = []
    task.output = []
    for path in incoming(task):
        task.check()
        try:
            header = columns(path)
            missing = [c for c in wanted if c.casefold() not in {h.casefold() for h in header}]
            if missing:
                raise ValueError('missing ' + ', '.join(missing))
        except (ValueError, OSError, KeyError, zipfile.BadZipFile, ElementTree.ParseError, csv.Error) as error:
            wrong.append(f'{path.name}: {error}')
            continue
        task.output.append(path)
        task.log(f'{path.name} is valid, {len(header)} columns')
    task.file_count = len(task.output)
    if wrong:
        raise ValueError('Not valid. ' + '; '.join(wrong[:5]))


def read_rows(task: Task, a: dict, dry: bool) -> None:
    """Hand on the named columns of every row as texts. Too many rows or a long text is refused, never cut off."""
    wanted = list(dict.fromkeys(c.strip() for c in a['columns'].split(',') if c.strip()))
    if task.files is None:
        task.log('The files are known only when the workflow runs.')
        return
    found: list[dict[str, str]] = []
    for path in incoming(task):
        task.check()
        names, rows = workbooks.read(path)
        low = [n.casefold() for n in names]
        if missing := [c for c in wanted if c.casefold() not in low]:
            raise ValueError(f'{path.name} has no column {", ".join(missing)}. It has: {", ".join(n for n in names if n)}.')
        at = [low.index(c.casefold()) for c in wanted]
        texts = [{c: _text(row[i]) for c, i in zip(wanted, at, strict=True)} for row in rows]
        found += [row for row in texts if any(row.values())]
        if len(found) > MOST_FOUND:
            raise ValueError(f'There are more than {MOST_FOUND} rows. Split the file, or keep only the rows that matter.')
        if long := next((c for row in found for c, v in row.items() if len(v) > 4000), None):
            raise ValueError(f'{path.name} has a text of more than 4000 characters in “{long}”.')
        task.log(f'{path.name}: {len(texts)} rows')
    task.data.update(rows=found, count=len(found))


def _text(value: Any) -> str:
    """As a person would write it: no .0 behind a whole number and no midnight behind a date."""
    if isinstance(value, dt.datetime) and value.time() == dt.time():
        value = value.date()
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return '' if value is None else str(value).strip()


def columns(path: Path) -> list[str]:
    """The texts in the first row."""
    kind = path.suffix.lower()
    if kind == '.csv':
        with path.open(encoding='utf-8-sig', errors='strict', newline='') as file:
            row = next(csv.reader(file), [])
    elif kind in ('.xlsx', '.xlsm'):
        row = _workbook(path)
    else:
        raise ValueError('not an Excel or CSV file')
    found = [cell.strip() for cell in row if cell.strip()]
    if not found:
        raise ValueError('the first row is empty')
    return found


def _workbook(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as book:

        def part(name: str) -> ElementTree.Element:
            if book.getinfo(name).file_size > _LARGEST:
                raise ValueError('too large to check')
            data = book.read(name)
            if b'<!DOCTYPE' in data or b'<!ENTITY' in data:
                raise ValueError('contains definitions that a workbook does not need')
            return ElementTree.fromstring(data)  # noqa: S314  Definitions were refused above.

        shared = []
        if 'xl/sharedStrings.xml' in book.namelist():
            shared = [''.join(t.text or '' for t in s.iter(_MAIN + 't')) for s in part('xl/sharedStrings.xml')]
        sheets = [n for n in book.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', n)]
        if not sheets:
            raise ValueError('has no sheet')
        first = part(min(sheets, key=lambda n: int(re.findall(r'\d+', n)[0]))).find(f'.//{_MAIN}row')
        result = []
        for cell in first if first is not None else ():
            value = cell.findtext(_MAIN + 'v') or ''
            if cell.get('t') == 's':
                value = shared[int(value)]
            elif cell.get('t') == 'inlineStr':
                value = ''.join(t.text or '' for t in cell.iter(_MAIN + 't'))
            result.append(value)
        return result
