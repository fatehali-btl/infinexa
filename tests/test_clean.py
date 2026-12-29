"""What the cleaning takes away, and above all what it leaves."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import clean  # pyright: ignore[reportMissingImports]

windows = pytest.mark.skipif(sys.platform != 'win32', reason='junctions and locked files are a thing of Windows')


def put(root: Path, name: str, hours: float = 5) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('x')
    then = time.time() - hours * 3600
    for one in (path, path.parent):
        os.utime(one, (then, then))
    return path


def going(root):
    return {p.relative_to(root).as_posix() for p, _ in clean.old(root, 2)}


def test_only_old_results_go(tmp_path):
    put(tmp_path, '.work/probe/a.txt')
    put(tmp_path, '.work/young/a.txt', 0)
    put(tmp_path, '.work/screenshots/index.html')
    put(tmp_path, '.work/builds/b/program.exe')
    put(tmp_path, '.work/tests/run-1/a')
    put(tmp_path, '.work/tests/run-2/a', 0)
    assert going(tmp_path) == {'.work/probe', '.work/tests/run-1'}


def test_an_old_folder_with_a_new_file_deep_inside_stays(tmp_path):
    put(tmp_path, '.work/n8n-dev/data/deep/database', 0)
    then = time.time() - 9000
    for name in ('data/deep', 'data', ''):
        os.utime(tmp_path / '.work/n8n-dev' / name, (then, then))
    assert not going(tmp_path)


def test_earlier_builds_are_only_named(tmp_path):
    put(tmp_path, 'dist/Infinexa/a.exe')
    put(tmp_path, 'dist/Old/a.exe')
    assert not going(tmp_path)
    assert [p.name for p, _ in clean.undecided(tmp_path)] == ['Old']


@windows
@pytest.mark.parametrize('place', ['.work', '.work/qa', '.work/probe', '.work/qa/one'])
def test_a_link_is_never_followed(tmp_path, place):
    import _winapi

    put(tmp_path, 'elsewhere/precious/only.txt')
    link = tmp_path / place
    link.parent.mkdir(parents=True, exist_ok=True)
    _winapi.CreateJunction(str(tmp_path / 'elsewhere'), str(link))
    assert not going(tmp_path)


@windows
def test_what_a_removed_folder_links_to_stays(tmp_path):
    import _winapi

    precious = put(tmp_path, 'elsewhere/precious.txt')
    folder = put(tmp_path, '.work/probe/a.txt').parent
    _winapi.CreateJunction(str(precious.parent), str(folder / 'link'))
    (folder / 'a.txt').chmod(0o444)
    clean.remove(folder)
    assert not list((tmp_path / '.work').iterdir())
    assert precious.read_text() == 'x'


@windows
def test_a_folder_in_use_stays_whole(tmp_path):
    folder = put(tmp_path, '.work/probe/a.txt').parent
    with put(tmp_path, '.work/probe/b.txt').open(), pytest.raises(OSError):
        clean.remove(folder)
    assert len(list(folder.iterdir())) == 2


@windows
def test_the_folder_of_a_running_program_stays_whole(tmp_path):
    folder = put(tmp_path, '.work/probe/a.txt').parent
    program = folder / 'z.exe'
    shutil.copy(Path(os.environ['SYSTEMROOT']) / 'System32/PING.EXE', program)
    running = subprocess.Popen([program, '-n', '30', '127.0.0.1'], stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        with pytest.raises(OSError):
            clean.remove(folder)
        assert {p.name for p in folder.iterdir()} == {'a.txt', 'z.exe'}
    finally:
        running.kill()
        running.wait()


def test_long_paths_are_seen_and_removed(tmp_path):
    folder = tmp_path / '.work/probe'
    deep = clean.long(folder.joinpath(*['d' * 60] * 5))
    deep.mkdir(parents=True)
    (deep / 'a').write_text('x')
    assert clean.look(folder)[0] == 1
    clean.remove(folder)
    assert not folder.exists()
