"""The way back to a build that cannot open converted data."""

import sqlite3
from contextlib import closing

import pytest

from infinexa.kernel.single import Lock
from infinexa.persistence import database
from infinexa.persistence.copies import go_back
from infinexa.persistence.database import COPIES, FILE, Database, copy_of
from infinexa.persistence.older import WEB_LOCK

BEFORE = len(database.MIGRATIONS) - 1


@pytest.fixture
def earlier(tmp_path, monkeypatch):
    """Data that an earlier build made and used. Afterwards the build is the present one again."""
    with monkeypatch.context() as m:
        m.setattr(database, 'MIGRATIONS', database.MIGRATIONS[:BEFORE])
        with Database(tmp_path / FILE).write() as c:
            c.execute("insert into conversations(id,title,created,updated) values('c','Old chat',1,1)")
    return tmp_path


def titles(root):
    with closing(sqlite3.connect(root / FILE)) as c:
        return [r[0] for r in c.execute('select title from conversations order by title')], c.execute('pragma user_version').fetchone()[0]


def test_the_data_from_before_come_back_and_the_newer_ones_are_kept(earlier, monkeypatch):
    with Database(earlier / FILE).write() as c:
        c.execute("insert into conversations(id,title,created,updated) values('n','New chat',2,2)")
    assert titles(earlier) == (['New chat', 'Old chat'], BEFORE + 1)
    aside = go_back(earlier, BEFORE)
    assert titles(earlier) == (['Old chat'], BEFORE)
    with closing(sqlite3.connect(aside)) as c:
        assert c.execute('select count(*) from conversations').fetchone()[0] == 2
    assert go_back(earlier, BEFORE) is None, 'a second time changes nothing'
    with monkeypatch.context() as m:
        m.setattr(database, 'MIGRATIONS', database.MIGRATIONS[:BEFORE])
        assert Database(earlier / FILE).read("select value from settings where name='paused'")[0][0] == 'true'
    Database(earlier / FILE)
    assert titles(earlier) == (['Old chat'], BEFORE + 1), 'and it can be updated again'


def test_a_build_that_can_open_the_data_changes_nothing(earlier):
    Database(earlier / FILE)
    assert go_back(earlier, BEFORE + 1) is None
    assert titles(earlier)[1] == BEFORE + 1
    assert go_back(earlier / 'nothing here', BEFORE) is None


def test_without_a_copy_or_while_it_runs_nothing_is_changed(earlier):
    Database(earlier / FILE)
    lock = Lock(earlier / WEB_LOCK)
    assert lock.take()
    with pytest.raises(ValueError, match='still running'):
        go_back(earlier, BEFORE)
    lock.release()
    copy_of(earlier, BEFORE).unlink()
    with pytest.raises(ValueError, match='no copy'):
        go_back(earlier, BEFORE)
    assert titles(earlier) == (['Old chat'], BEFORE + 1)


def test_nothing_is_converted_when_the_copy_cannot_be_made(earlier):
    (earlier / COPIES).write_text('in the way')
    with pytest.raises(OSError):
        Database(earlier / FILE)
    assert titles(earlier) == (['Old chat'], BEFORE)
