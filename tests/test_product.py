"""What a user relies on across starts, updates and bad input."""

import gc
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from autopilot_next.ai.providers import Stop
from autopilot_next.app.agent_client import command
from autopilot_next.app.services import Services
from autopilot_next.domain.capabilities import CATALOGUE
from autopilot_next.kernel import desktop, places
from autopilot_next.kernel.link import LOCK, NOTE
from autopilot_next.kernel.single import Lock
from autopilot_next.kernel.vault import MemoryVault, Vault
from autopilot_next.persistence import database
from autopilot_next.persistence.database import Database
from autopilot_next.ui.forms import ParamForm
from autopilot_next.ui.toolkit.renderer import Surface
from helpers import wait_for


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def test_a_conversation_and_settings_survive_a_restart(root):
    first = Services(root, MemoryVault())
    talk = first.conversations.create()
    first.assistant.say(talk, 'Find large files', [])
    first.assistant.answer(talk, lambda _: None, Stop())
    first.settings.set('theme', 'Dark')
    draft = first.assistant.draft(talk)
    second = Services(root, MemoryVault())
    assert second.settings.get('theme') == 'Dark'
    assert [m.role for m in second.conversations.messages(talk)] == ['user', 'assistant']
    assert second.assistant.draft(talk) == draft is not None
    second.assistant.say(talk, 'every day at 7 PM', [])
    second.assistant.answer(talk, lambda _: None, Stop())
    assert second.assistant.draft(talk).trigger.cron == '0 19 * * *'


def test_migrations_keep_data_and_run_as_a_whole(root, monkeypatch):
    path = root / 'studio-next.sqlite'
    Services(root, MemoryVault()).settings.set('theme', 'Dark')
    monkeypatch.setattr(database, 'MIGRATIONS', (*database.MIGRATIONS, ('create table extra(x)', 'not sql')))
    with pytest.raises(sqlite3.Error):
        Database(path)
    with closing(sqlite3.connect(path)) as c:
        assert c.execute('pragma user_version').fetchone()[0] == len(database.MIGRATIONS) - 1
        assert not c.execute("select 1 from sqlite_master where name='extra'").fetchall(), 'half a migration is undone'
    monkeypatch.setattr(database, 'MIGRATIONS', (*database.MIGRATIONS[:-1], ('create table extra(x)',)))
    assert Database(path).read('select value from settings')[0][0] == '"Dark"'
    monkeypatch.undo()
    with pytest.raises(ValueError, match='newer version'):
        Database(path)


@pytest.fixture
def form(app):
    # In a window like in the application, and gone before Python tidies up.
    window = QWidget()
    made = ParamForm(list(CATALOGUE['files.backup'].params), {}, lambda *_: None)
    made.setParent(window)
    yield made
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    del made, window
    gc.collect()


def _change(message, path, value):
    message = json.loads(json.dumps(message))
    target = message['createSurface']
    for key in path[:-1]:
        target = target[key]
    if value is None:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return message


@pytest.mark.parametrize(('path', 'value'), [
    (('catalogId',), 'https://example.com/other.json'), (('components', 0, 'component'), 'WebView'), (('components', 0, 'onClick'), 'run()'),
    (('components', 0, 'id'), '__import__("os")'), (('components', 0, 'value'), {'@path': '/other'}), (('components', 0, 'value'), {'call': 'exec'}),
    (('dataModel', 'folder'), None), (('dataModel', 'folder'), 7), (('components', -1, 'children'), ['root']), (('components',), []),
    (('surfaceId',), ''), (('extra',), 1),
])  # fmt: skip
def test_invalid_a2ui_messages_are_refused(form, path, value):
    message = form.message
    with pytest.raises(ValueError):
        Surface(_change(message, path, value))


def test_an_a2ui_surface_can_be_updated_and_deleted_but_not_extended(form):
    surface = form.surface
    ident = surface.id
    surface.receive({'version': '1.0', 'updateDataModel': {'surfaceId': ident, 'path': '/folder', 'value': 'C:\\Work'}})
    assert surface.inputs['folder'].text() == 'C:\\Work'
    button = {'id': 'x', 'component': 'Button', 'child': 'y', 'variant': 'primary', 'action': {'event': {'name': 'approve', 'context': {}}}}
    for bad in (
        {'version': '0.9', 'updateDataModel': {'surfaceId': ident, 'path': '/folder', 'value': 'x'}},
        {'version': '1.0', 'updateDataModel': {'surfaceId': 'other', 'path': '/folder', 'value': 'x'}},
        {'version': '1.0', 'updateDataModel': {'surfaceId': ident, 'path': '/new', 'value': 'x'}},
        {'version': '1.0', 'updateComponents': {'surfaceId': ident, 'components': [button]}},
        {'version': '1.0', 'callFunction': {'surfaceId': ident}},
    ):
        with pytest.raises(ValueError):
            surface.receive(bad)
    assert surface.inputs['folder'].text() == 'C:\\Work'
    surface.receive({'version': '1.0', 'deleteSurface': {'surfaceId': ident}})
    assert surface.closed


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows Credential Manager')
def test_secrets_of_two_profiles_are_apart_in_the_real_store():
    one, two = Vault('test-a-' + os.urandom(4).hex()), Vault('test-b-' + os.urandom(4).hex())
    try:
        one.set('key', 'välue-ß')
        assert one.get('key') == 'välue-ß'
        assert not two.get('key')
    finally:
        one.remove('key')
    assert not one.get('key')


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows registry')
def test_open_at_sign_in_reads_what_windows_has(monkeypatch):
    import winreg

    place = r'Software\AutoPilotStudioNext-Test'
    monkeypatch.setattr(desktop, '_RUN', place)
    try:
        assert not desktop.opens_at_sign_in()
        desktop.open_at_sign_in(True, ['C:\\Program Files\\x.exe', '--background'])
        assert desktop.opens_at_sign_in()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, place) as key:
            assert winreg.QueryValueEx(key, 'AutoPilotStudioNext')[0] == '"C:\\Program Files\\x.exe" --background'
        desktop.open_at_sign_in(False, [])
        desktop.open_at_sign_in(False, [])
        assert not desktop.opens_at_sign_in()
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, place)


def test_a_work_folder_that_cannot_be_used_falls_back(root, monkeypatch):
    before = tempfile.tempdir
    try:
        (root / 'work').write_text('a file is in the way')
        places.use_work_folder(root)
        assert tempfile.tempdir == before
        (root / 'work').unlink()
        places.use_work_folder(root)
        assert tempfile.tempdir == str(root / 'work')
        (root / 'work' / 'studio-left').mkdir()
        (root / 'work' / 'other').mkdir()
        places.clear_work_folder(root)
        assert [p.name for p in (root / 'work').iterdir()] == ['other']
    finally:
        tempfile.tempdir = before


def test_the_icon_and_identity_are_our_own(app):
    from autopilot_next.ui.toolkit.icons import app_icon

    assert all(not app_icon().pixmap(size, size).isNull() for size in (16, 24, 32, 48, 256))
    assert 'Next' in desktop.TASKBAR_ID
    assert places.NAME == 'AutoPilotStudioNext'


def test_the_first_interface_starts_once_and_ends_on_request(root, monkeypatch):
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    window, agent = Lock(root / 'window.lock'), Lock(root / LOCK)
    first = subprocess.Popen(command('--classic'))
    try:
        wait_for((root / NOTE).exists, 40, 'the background process')
        wait_for(lambda: 'ready' in (root / 'logs/window.log').read_text(encoding='utf-8'), 20, 'the window')
        assert subprocess.run(command('--classic'), timeout=40, check=False).returncode == 0, 'a second start only shows the first'
        assert first.poll() is None
    finally:
        ended = subprocess.run(command('--classic', '--quit'), timeout=60, check=False).returncode
    assert ended == 0
    assert first.wait(20) == 0
    assert not window.held_elsewhere()
    assert not agent.held_elsewhere()
    assert 'Traceback' not in (root / 'logs/window.log').read_text(encoding='utf-8')


def test_a_read_only_a2ui_surface_grows_while_it_streams(app):
    surface = Surface.stream('stream', {'text': 'One'})
    window = QWidget()
    surface.root.setParent(window)
    grow = {
        'version': '1.0',
        'updateComponents': {
            'surfaceId': 'stream',
            'components': [{'id': 'root', 'component': 'Column', 'children': ['line']}, {'id': 'line', 'component': 'Text', 'text': {'@path': '/text'}}],
        },
    }
    surface.receive(grow)
    assert [x.text() for x in window.findChildren(QLabel)] == ['One']
    surface.receive({'version': '1.0', 'updateDataModel': {'surfaceId': 'stream', 'path': '/text', 'value': 'Two'}})
    assert [x.text() for x in window.findChildren(QLabel)] == ['Two']
    bad = json.loads(json.dumps(grow))
    bad['updateComponents']['components'][1]['component'] = 'Button'
    with pytest.raises(ValueError):
        surface.receive(bad)
    assert [x.text() for x in window.findChildren(QLabel)] == ['Two'], 'a refused message changes nothing'
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
