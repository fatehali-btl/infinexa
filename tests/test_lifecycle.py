"""What started the application may end, also together with everything that it started. A terminal of a coding agent ends like that."""

import json
import os
import subprocess
import sys
import time

import pytest

from helpers import approved, finished, wait_for
from infinexa.app.agent_client import command
from infinexa.app.services import Services
from infinexa.domain.workflow import Step, Workflow
from infinexa.kernel.link import LOCK, NOTE
from infinexa.kernel.single import Lock
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.runs import RunState
from infinexa.server.main import LOCK as WEB

pytestmark = pytest.mark.skipif(sys.platform != 'win32', reason='Windows has no sessions that a process can leave')
# A terminal that stays open after it started a program.
TERMINAL = 'import subprocess, sys, time\nsubprocess.Popen(sys.argv[1:])\ntime.sleep(120)'


def held(root, name) -> bool:
    return (root / name).exists() and Lock(root / name).held_elsewhere()


def end_tree(process: subprocess.Popen) -> None:
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(process.pid)], capture_output=True, check=False)
    process.wait(10)


@pytest.fixture
def opened(root, monkeypatch):
    """Starts the application from a terminal of its own, and ends the application afterwards."""
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    terminals = []

    def start(*args: str) -> subprocess.Popen:
        terminals.append(subprocess.Popen([sys.executable, '-c', TERMINAL, *command(*args)], stdout=subprocess.DEVNULL))
        wait_for(lambda: held(root, WEB) and (root / NOTE).exists() and held(root, LOCK), 40, 'the application')
        return terminals[-1]

    yield start
    subprocess.run(command('--quit'), timeout=60, check=False)
    for terminal in terminals:
        end_tree(terminal)


def test_the_application_outlives_the_terminal_that_opened_it(opened, root):
    terminal = opened()
    before = json.loads((root / NOTE).read_text(encoding='utf-8'))['pid']
    end_tree(terminal)
    time.sleep(1)
    assert held(root, WEB), 'the interface'
    assert held(root, LOCK), 'the background process'
    assert json.loads((root / NOTE).read_text(encoding='utf-8'))['pid'] == before, 'It is the same one, not a new one.'


def test_a_run_goes_on_when_the_interface_ends_with_its_terminal(opened, root, tmp_path):
    # --no-window belongs to a terminal on purpose. The background process does not.
    terminal = opened('--no-window')
    services = Services(root, MemoryVault())
    script = "import time, pathlib\npathlib.Path('begun.txt').write_text('x')\ntime.sleep(4)\npathlib.Path('done.txt').write_text('x')"
    params = {'folder': str(tmp_path), 'language': 'Python', 'program': sys.executable, 'script': script}
    saved = approved(services._executor, Workflow(name='Slow', steps=(Step(id='slow', capability='script.run', params=params),)))
    run = services.start(saved.id)
    wait_for((tmp_path / 'begun.txt').exists, what='the script')
    end_tree(terminal)
    wait_for(lambda: not held(root, WEB), what='the end of the interface')
    assert held(root, LOCK)
    assert finished(services._executor, run, 20).state is RunState.COMPLETED
    assert (tmp_path / 'done.txt').exists()


def test_the_application_leaves_the_job_of_a_tool(root, monkeypatch):
    """Some tools put what they start into a job of Windows, which ends everything in it when the tool ends."""
    import win32job

    from infinexa.kernel.programs import _new_job

    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    job, kind = _new_job(), win32job.JobObjectExtendedLimitInformation
    limits = win32job.QueryInformationJobObject(job, kind)
    limits['BasicLimitInformation']['LimitFlags'] |= win32job.JOB_OBJECT_LIMIT_BREAKAWAY_OK
    win32job.SetInformationJobObject(job, kind, limits)
    tool = subprocess.Popen([sys.executable, '-c', f'input()\n{TERMINAL}', *command()], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
    try:
        win32job.AssignProcessToJobObject(job, int(tool._handle))  # type: ignore[attr-defined]
        assert tool.stdin
        tool.stdin.write(b'\n')
        tool.stdin.flush()
        wait_for(lambda: held(root, WEB) and (root / NOTE).exists() and held(root, LOCK), 40, 'the application')
        job.Close()
        tool.wait(10)
        time.sleep(1)
        assert held(root, WEB)
        assert held(root, LOCK)
    finally:
        tool.kill()
        subprocess.run(command('--quit'), timeout=60, check=False)


def test_a_lost_background_process_comes_back_while_the_interface_runs(opened, root):
    opened()

    def number() -> int:
        try:
            return json.loads((root / NOTE).read_text(encoding='utf-8'))['pid'] if held(root, LOCK) else 0
        except (OSError, ValueError):
            return 0

    for _ in range(2):
        before = number()
        subprocess.run(['taskkill', '/F', '/PID', str(before)], capture_output=True, check=True)
        assert wait_for(lambda old=before: (n := number()) != old and n, 20, 'the next one')
    subprocess.run(command('--quit'), timeout=60, check=True)
    time.sleep(3)
    assert not held(root, LOCK), 'Whoever ends the program does not get it back.'
