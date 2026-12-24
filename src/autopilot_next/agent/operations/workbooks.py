"""Reads Excel and CSV tables, changes them and writes new files. The original is never changed."""

import csv
import re
import zipfile
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell

MOST_ROWS = 200_000
_LARGEST = 50_000_000


def read(path: Path) -> tuple[list[str], list[list[Any]]]:
    """The first sheet: names of the columns and the rows."""
    if path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as file:
            rows: list[list[Any]] = [list(r) for _, r in zip(range(MOST_ROWS + 2), csv.reader(file), strict=False)]
    elif path.suffix.lower() in ('.xlsx', '.xlsm'):
        # A small file can unpack to a huge one.
        with zipfile.ZipFile(path) as book:
            if sum(i.file_size for i in book.infolist()) > _LARGEST * 4:
                raise ValueError(f'{path.name} is too large.')
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = book.worksheets[0]
            rows = [list(r) for _, r in zip(range(MOST_ROWS + 2), sheet.iter_rows(values_only=True), strict=False)]
        finally:
            book.close()
    else:
        raise ValueError(f'{path.name} is not an Excel or CSV file.')
    if len(rows) > MOST_ROWS + 1:
        raise ValueError(f'{path.name} has more than {MOST_ROWS} rows.')
    if not rows or not any(c not in (None, '') for c in rows[0]):
        raise ValueError(f'{path.name}: the first row must hold the names of the columns.')
    names = [str(c or '').strip() for c in rows[0]]
    return names, [(r + [None] * len(names))[: len(names)] for r in rows[1:] if any(c not in (None, '') for c in r)]


def _column(names: list[str], wanted: str, file: str) -> int:
    low = [n.casefold() for n in names]
    if wanted.strip().casefold() not in low:
        raise ValueError(f'{file} has no column “{wanted}”. It has: {", ".join(n for n in names if n)}.')
    return low.index(wanted.strip().casefold())


def _same(value: Any) -> str:
    return str(value if value is not None else '').strip().casefold()


def _plain(sheet: Any, value: Any) -> Any:
    """Text that starts like a formula stays text, so a table from somewhere else cannot bring one in."""
    if isinstance(value, str) and value.startswith('='):
        cell = WriteOnlyCell(sheet, value)
        cell.data_type = 's'
        return cell
    return value


def _write(path: Path, names: list[str], rows: list[list[Any]]) -> None:
    """Appears under its name only when it is complete, and never replaces a file."""
    part = path.with_name(path.name + '.part')
    if path.suffix.lower() == '.csv':
        with part.open('w', encoding='utf-8-sig', newline='') as file:
            csv.writer(file).writerows([names, *rows])
    else:
        book = Workbook(write_only=True)
        sheet = book.create_sheet('Data')
        for row in [names, *rows]:
            sheet.append([_plain(sheet, cell) for cell in row])
        book.save(part)
    part.rename(path)


def _free(folder: Path, stem: str, ending: str) -> Path:
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', stem).strip(' .')[:120] or 'Empty'
    path, n = folder / f'{stem}{ending}', 2
    while path.exists():
        path, n = folder / f'{stem} ({n}){ending}', n + 1
    return path


def process(path: Path, steps: list[dict], target: Path, dry: bool = False) -> tuple[list[Path], dict[str, int]]:
    names, rows = read(path)
    before, groups = len(rows), {'': rows}
    for step in steps:
        match step['op']:
            case 'dedupe':
                keys = [_column(names, c, path.name) for c in str(step.get('by') or '').split(',') if c.strip()]
                for name, some in groups.items():
                    seen: set[tuple] = set()
                    kept = []
                    for row in some:
                        key = tuple(_same(row[i]) for i in keys) if keys else tuple(map(_same, row))
                        if key not in seen:
                            seen.add(key)
                            kept.append(row)
                    groups[name] = kept
            case 'split':
                at = _column(names, str(step['by']), path.name)
                apart: dict[str, list] = {}
                shown: dict[str, str] = {}
                for row in (r for some in groups.values() for r in some):
                    shown.setdefault(_same(row[at]), str(row[at] or 'Empty').strip() or 'Empty')
                    apart.setdefault(shown[_same(row[at])], []).append(row)
                groups = apart
            case 'filter':
                at, wanted = _column(names, str(step['by']), path.name), _same(step['equals'])
                groups = {n: [r for r in some if _same(r[at]) == wanted] for n, some in groups.items()}
            case 'sort':
                at = _column(names, str(step['by']), path.name)
                groups = {n: sorted(some, key=lambda r: (_same(r[at]) == '', _same(r[at]))) for n, some in groups.items()}
            case other:
                raise ValueError(f'Tables cannot be changed with “{other}”.')
    after = sum(len(some) for some in groups.values())
    made = []
    if not dry:
        ending = '.csv' if path.suffix.lower() == '.csv' else '.xlsx'
        for name, some in groups.items():
            place = _free(target, f'{path.stem} - {name}' if name else path.stem, ending)
            _write(place, names, some)
            made.append(place)
    return made, {'rows': after, 'removed': before - after, 'files': len(groups)}
