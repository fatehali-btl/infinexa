import os
import tempfile
from pathlib import Path

import pytest

# Beside the project, because the Temp folder of this computer is emptied by a scheduled task.
WORK = Path(__file__).resolve().parents[1] / '.work' / 'tests'
WORK.mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(WORK)
# Never on the desktop of the person who works here, whatever the shell says. See scripts/quiet.py.
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['INFINEXA_QUIET'] = '1'
# What a test starts without a folder of its own, or leaves behind by mistake, must never find the data of the person who works here.
os.environ['INFINEXA_HOME'] = str(WORK / 'nobody')
# The real fonts of Windows, because widths depend on them.
if Path('C:/Windows/Fonts').is_dir():
    os.environ.setdefault('QT_QPA_FONTDIR', 'C:/Windows/Fonts')


@pytest.fixture
def root(tmp_path, monkeypatch) -> Path:
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('INFINEXA_HOME', str(home))
    return home


@pytest.fixture
def executor(root):
    from infinexa.agent.executor import Executor
    from infinexa.persistence.database import FILE, Database

    return Executor(Database(root / FILE))
