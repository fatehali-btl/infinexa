"""The borders between the parts. A wrong import would work today and hurt later."""

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / 'src/autopilot_next'
NOT_BELOW = {
    'server': 'PySide6 ui engine',
    'extensions': 'PySide6 ui app ai agent engine server',
    'domain': 'PySide6 sqlite3 httpx ui app ai agent engine persistence',
    'kernel': 'PySide6 ui app ai agent engine domain persistence scheduling',
    'agent': 'PySide6 ui app ai',
    'engine': 'PySide6 ui app ai',
    'ai': 'PySide6 ui agent engine',
    'ui/toolkit': 'app ai agent engine persistence domain scheduling',
    'ui': 'agent engine',
}
# The start of the program may open the earlier window when somebody asks for it with --classic.
ALLOWED = {'main.py: autopilot_next.ui.main'}
OUTSIDE = {'PySide6', 'sqlite3', 'httpx'}
FORBIDDEN = {part: tuple(n if n in OUTSIDE else f'autopilot_next.{n}' for n in names.split()) for part, names in NOT_BELOW.items()}


@pytest.mark.parametrize('part', FORBIDDEN)
def test_a_part_knows_only_what_it_may(part):
    wrong = []
    for file in (SOURCE / part).rglob('*.py'):
        for node in ast.walk(ast.parse(file.read_text(encoding='utf-8'))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ''] if isinstance(node, ast.ImportFrom) else []
            wrong += [f'{file.name}: {n}' for n in names if n.startswith(FORBIDDEN[part])]
    assert not set(wrong) - (ALLOWED if part == 'server' else set())


# Everything that starts another program, and why no console or window of it can surprise anybody.
STARTS = {
    'agent/operations/apps.py': 'opens the application that the user chose',
    'app/agent_client.py': 'CREATE_NO_WINDOW',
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
    from autopilot_next.kernel import desktop
    from autopilot_next.server import main

    def never(*a, **k):
        raise AssertionError(f'This would have opened {a}')

    monkeypatch.setattr(subprocess, 'Popen', never)
    monkeypatch.setattr('webbrowser.open', never)
    desktop.show_folder(tmp_path)
    for how in ('window', 'browser', 'none'):
        main.show('http://127.0.0.1:1/', how, tmp_path)


def test_the_window_starts_without_heavy_libraries():
    code = """
import sys, autopilot_next.ui.main, autopilot_next.ui.window
print([m for m in ("httpx", "langgraph", "anthropic", "langchain_core") if m in sys.modules])
"""
    env = {**os.environ, 'PYTHONPATH': str(SOURCE.parent)}
    done = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == '[]'
