"""The name of the product stands in one file, and everything that shows it agrees with that file."""

import json
import re
import struct
import subprocess
import tomllib
from pathlib import Path

import pytest

from infinexa import __version__, brand

ROOT = Path(__file__).resolve().parents[1]
# Where the earlier names have to stay, and why. Nothing else may contain them.
EARLIER = {
    'docs/': 'documents may tell what happened',
    '.claude/': 'made from the documents',
    '.cursor/': 'made from the documents',
    'README.md': 'says how to come from the earlier name',
    'AGENTS.md': 'names the other product, which must not be touched',
    'CHANGELOG.md': 'history',
    'src/infinexa/kernel/legacy.py': 'data, keys and requests of the earlier name',
    'src/infinexa/kernel/places.py': 'names the other product, whose folder is never used',
    'src/infinexa/persistence/older.py': 'takes the earlier data over',
    'src/infinexa/domain/apps.py': 'reads apps of the earlier format',
    'src/infinexa/app/studio.py': 'reads files of the earlier format',
    'src/infinexa/extensions/manifest.py': 'reads extensions of the earlier format',
    'src/infinexa/extensions/samples/': 'ids that saved apps contain',
    'packaging/install.ps1': 'updates an installation of the earlier name',
    'scripts/check_install.py': 'checks that update',
    'scripts/move_project.ps1': 'moves the folder of this project',
    'scripts/team.py': 'names the other product, which no agent may touch',
    'scripts/benchmark.py': 'measures the other product',
    'tests/': 'the compatibility is tested',
    'web/e2e/': 'the compatibility is tested',
}


def tracked() -> list[str]:
    done = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    return [f for f in done.stdout.splitlines() if (ROOT / f).is_file()]


def test_the_earlier_name_stands_only_where_it_is_needed():
    wrong = []
    for name in tracked():
        if name.startswith(tuple(EARLIER)):
            continue
        text = (ROOT / name).read_bytes().decode('utf-8', 'ignore') + name
        wrong += [f'{name}: {m}' for m in re.findall(r'(?i)auto.?pilot\w*|studio.?next\w*', text)]
    assert not wrong


def test_the_name_of_today_is_written_once():
    """Code asks brand.py or brand.ts for it, so that no second place can disagree."""
    wrong = []
    for name in tracked():
        if name.startswith(('src/', 'web/src/', 'packaging/')) and not name.endswith(('brand.json', '__init__.py', '.txt', '/extension.json')):
            text = (ROOT / name).read_bytes().decode('utf-8', 'ignore')
            # A header and the variables of the environment are contracts and no display of the name.
            wrong += [f'{name}: {line.strip()}' for line in text.splitlines() if re.search(r'(?<!X-)\bInfinexa\b', line)]
    assert not wrong


def test_the_packages_agree():
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']
    web = json.loads((ROOT / 'web/package.json').read_text(encoding='utf-8'))
    lock = json.loads((ROOT / 'web/package-lock.json').read_text(encoding='utf-8'))
    assert project['name'] == brand.IDENTIFIER
    assert web['name'] == lock['name'] == lock['packages']['']['name'] == f'{brand.IDENTIFIER}-web'
    assert web['version'] == lock['version'] == lock['packages']['']['version'] == __version__


def test_what_is_not_decided_is_shown_nowhere():
    assert (brand.PUBLISHER, brand.WEBSITE, brand.SUPPORT) == ('', '', '')
    with pytest.raises(ValueError, match='publisher'):
        brand._fact('publisher')


def test_the_icons_have_every_size_and_are_the_same_picture():
    data = (ROOT / 'packaging' / brand.ICON).read_bytes()
    sizes = {}
    for n in range(struct.unpack('<H', data[4:6])[0]):
        width, _, _, _, _, _, size, start = struct.unpack('<BBBBHHII', data[6 + 16 * n : 22 + 16 * n])
        sizes[width or 256] = data[start : start + size]
    assert {16, 24, 32, 48, 256} <= set(sizes)
    assert (ROOT / 'web/public/icon.png').read_bytes() == sizes[256]
    assert (ROOT / 'web/public' / brand.LOGO).read_bytes() == (ROOT / 'src/infinexa/ui/toolkit/assets' / brand.LOGO).read_bytes()
