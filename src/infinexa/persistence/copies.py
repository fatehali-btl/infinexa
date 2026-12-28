"""The way back for the data. A build cannot open data that a newer one has converted, so a copy from before is kept (`Database`) and can be put back.

What was done since the update is not lost: it is set aside in the same folder. Automations are paused afterwards, because the older data do not know what
already ran in the meantime.
"""

import logging
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from infinexa import brand
from infinexa.kernel.link import LOCK as AGENT_LOCK
from infinexa.kernel.single import Lock
from infinexa.persistence.database import COPIES, FILE, copy_of
from infinexa.persistence.older import WEB_LOCK, WINDOW_LOCK

log = logging.getLogger(__name__)


def go_back(root: Path, version: int) -> Path | None:
    """Make the data fit a build that knows this version of them. Where the newer data are now, or None when nothing had to be done."""
    if not (root / FILE).exists():
        return None
    if any(Lock(root / name).held_elsewhere() for name in (WEB_LOCK, AGENT_LOCK, WINDOW_LOCK)):
        raise ValueError(f'{brand.NAME} is still running. Quit it first.')
    with closing(sqlite3.connect(root / FILE)) as now:
        if now.execute('pragma user_version').fetchone()[0] <= version:
            return None
        found = [n for n in range(version, 0, -1) if copy_of(root, n).exists()]
        if not found:
            raise ValueError(f'There is no copy of your data from before the update in {root / COPIES}. Nothing was changed.')
        aside = root / COPIES / f'after-the-update-{time.strftime("%Y%m%d-%H%M%S")}.sqlite'
        with closing(sqlite3.connect(aside)) as kept:
            now.backup(kept)
            if kept.execute('pragma integrity_check').fetchone()[0] != 'ok':
                raise ValueError('The newer data could not be set aside. Nothing was changed.')
        with closing(sqlite3.connect(':memory:')) as before:
            with closing(sqlite3.connect(copy_of(root, found[0]))) as copy:
                if copy.execute('pragma integrity_check').fetchone()[0] != 'ok':
                    raise ValueError('The copy of your data from before the update is damaged. Nothing was changed.')
                copy.backup(before)
            before.execute("insert or replace into settings(name,value) values('paused','true')")
            before.execute('insert into audit(at,event,detail) values(?,?,?)', (time.time(), 'Data from before an update put back', aside.name))
            before.commit()
            # One transaction: either all of it is there afterwards, or nothing changed.
            before.backup(now)
    log.info('Data of version %s are back. The newer ones are in %s', found[0], aside)
    return aside


def main(arguments: list[str]) -> int:
    """For the installer: --data-for VERSION."""
    from infinexa.kernel import places

    root = places.data_folder()
    try:
        go_back(root, int(arguments[0]))
    except (ValueError, IndexError, OSError, sqlite3.Error) as error:
        (root / 'way-back.txt').write_text(str(error), encoding='utf-8')
        return 1
    return 0
