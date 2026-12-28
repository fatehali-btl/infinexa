"""What the setup file does with what it is given. Whether it really asks and opens is tried by scripts/check_window.py."""

import runpy
from pathlib import Path

import pytest

SETUP = Path(__file__).parents[1] / 'packaging/setup.py'


@pytest.mark.skipif('sys.platform != "win32"', reason='The setup file is for Windows')
def test_it_offers_to_open_only_what_it_installed(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    installed = runpy.run_path(str(SETUP))['installed']
    assert installed([], 'Thing') is None, 'nothing is there'
    usual, own = tmp_path / 'Programs/Thing/Thing.exe', tmp_path / 'Own ü/Thing.exe'
    for program in (usual, own):
        program.parent.mkdir(parents=True)
        program.touch()
    assert installed([], 'Thing') == usual
    assert installed(['-target', str(own.parent)], 'Thing') == own
    assert installed(['-Uninstall'], 'Thing') is None
    assert installed(['-Rollback', '-Target', str(own.parent)], 'Thing') is None
