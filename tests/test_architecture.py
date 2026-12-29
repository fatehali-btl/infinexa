"""The borders between the parts. A wrong import would work today and hurt later."""

import ast
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / 'src/infinexa'
NOT_BELOW = {
    'server': 'PySide6 ui agent engine',
    'app': 'PySide6 ui server agent engine',
    'persistence': 'PySide6 ui server app agent engine ai scheduling',
    'scheduling': 'PySide6 ui server app agent ai engine',
    'extensions': 'PySide6 ui app ai agent engine server',
    'domain': 'PySide6 sqlite3 httpx ui app ai agent engine persistence server extensions scheduling',
    'kernel': 'PySide6 ui app ai agent engine domain persistence scheduling extensions server',
    'agent': 'PySide6 ui app ai',
    'engine': 'PySide6 ui app ai',
    'ai': 'PySide6 ui agent engine',
    'ui/toolkit': 'app ai agent engine persistence domain scheduling',
    'ui': 'agent engine',
}
# Only named functions cross into review. The worker owns all execution.
ALLOWED = {
    'server/main.py': {'infinexa.ui.main.main'},
    # Pure calendar parsing and display, with no scheduler or storage.
    'domain/apps.py': {'infinexa.scheduling.calendar'},
    'domain/validation.py': {'infinexa.scheduling.calendar'},
    'server/computer.py': {'infinexa.agent.review.branches'},
    'app/services.py': {'infinexa.agent.review.branches', 'infinexa.agent.review.head', 'infinexa.agent.review.of_workflow', 'infinexa.agent.review.preview'},
    'scheduling/scheduler.py': {'infinexa.engine.port.Engine'},
}
OUTSIDE = {'PySide6', 'sqlite3', 'httpx'}
FORBIDDEN = {part: tuple(n if n in OUTSIDE else f'infinexa.{n}' for n in names.split()) for part, names in NOT_BELOW.items()}


def violations(part: str, path: str, code: str) -> set[str]:
    package = 'infinexa.' + path.rsplit('/', 1)[0].replace('/', '.')
    wrong = set()
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = importlib.util.resolve_name('.' * node.level + (node.module or ''), package)
            names = [f'{base}.{a.name}' for a in node.names]
        else:
            continue
        for name in names:
            if name in ALLOWED.get(path, set()):
                continue
            if any(name == prefix or name.startswith(prefix + '.') for prefix in FORBIDDEN[part]):
                wrong.add(name)
    return wrong


def test_every_top_level_package_has_a_policy():
    assert {p.name for p in SOURCE.iterdir() if (p / '__init__.py').is_file()} == {p for p in FORBIDDEN if '/' not in p}


@pytest.mark.parametrize(
    'code',
    [
        'from infinexa import agent as a',
        'from ..agent import executor',
        'import infinexa.agent.executor as ex',
        'from infinexa.agent.review import Task',
        'from infinexa.agent.review import *',
    ],
)
def test_the_app_can_only_import_named_review_queries(code):
    assert violations('app', 'app/services.py', code)


@pytest.mark.parametrize('part', FORBIDDEN)
def test_a_part_knows_only_what_it_may(part):
    wrong = {}
    for file in (SOURCE / part).rglob('*.py'):
        path = file.relative_to(SOURCE).as_posix()
        if found := violations(part, path, file.read_text(encoding='utf-8')):
            wrong[path] = found
    assert not wrong


# Everything that starts another program, and why no console or window of it can surprise anybody.
STARTS = {
    'agent/operations/apps.py': 'opens the application that the user chose',
    'kernel/desktop.py': 'QUIET',
    'kernel/programs.py': 'CREATE_NO_WINDOW',
    'self_check.py': 'the built program itself, which has no console',
    'server/main.py': 'QUIET',
}


def test_no_program_is_started_from_an_unknown_place():
    """The built program has no console, so each console program that it starts carelessly would flash one on the desktop."""
    found = {}
    for file in SOURCE.rglob('*.py'):
        text = file.read_text(encoding='utf-8')
        if re.search(r'subprocess\.(Popen|run|call|check_\w+)\(|os\.(startfile|system|popen)|ShellExecute|webbrowser\.open', text):
            found[file.relative_to(SOURCE).as_posix()] = text
    assert sorted(found) == sorted(STARTS)
    assert not [name for name, why in STARTS.items() if why.isupper() and why not in found[name]]


def test_browser_tests_start_nothing_visible():
    folder = SOURCE.parents[1] / 'web'
    assert 'headless: true' in (folder / 'playwright.config.ts').read_text(encoding='utf-8')
    for file in (folder / 'e2e').glob('*.ts'):
        text = file.read_text(encoding='utf-8')
        assert len(re.findall(r'\b(?:spawn|execFileSync)\(', text)) == text.count('windowsHide: true'), file.name


def test_quiet_means_that_nothing_opens(tmp_path, monkeypatch):
    from infinexa.kernel import desktop
    from infinexa.server import main

    def never(*a, **k):
        raise AssertionError(f'This would have opened {a}')

    monkeypatch.setattr(subprocess, 'Popen', never)
    monkeypatch.setattr('webbrowser.open', never)
    desktop.show_folder(tmp_path)
    for how in ('window', 'browser', 'none'):
        main.show('http://127.0.0.1:1/', how, tmp_path)


def test_the_window_starts_without_heavy_libraries():
    code = """
import sys, infinexa.ui.main, infinexa.ui.window
print([m for m in ("httpx", "langgraph", "anthropic", "langchain_core") if m in sys.modules])
"""
    env = {**os.environ, 'PYTHONPATH': str(SOURCE.parent)}
    done = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == '[]'
