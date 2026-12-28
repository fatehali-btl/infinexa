"""What started the application may end, also together with everything that it started. A terminal of a coding agent ends like that."""

import json
import os
import re
import subprocess
import sys
import time

import pytest

from helpers import approved, finished, wait_for
from infinexa.agent.executor import Executor
from infinexa.app.agent_client import AgentClient
from infinexa.app.services import Services
from infinexa.domain.workflow import Step, Workflow
from infinexa.kernel.itself import command
from infinexa.kernel.link import ENDING, GUARD, LOCK, NOTE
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


def noted(root) -> int:
    """The number of the background process. Windows refuses to open the note in the moment in which it is put in place."""
    until = time.monotonic() + 3
    while True:
        try:
            return json.loads((root / NOTE).read_text(encoding='utf-8'))['pid']
        except PermissionError:
            if time.monotonic() > until:
                raise
            time.sleep(0.05)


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
    before = noted(root)
    end_tree(terminal)
    time.sleep(1)
    assert held(root, WEB), 'the interface'
    assert held(root, LOCK), 'the background process'
    assert noted(root) == before, 'It is the same one, not a new one.'


def test_a_run_goes_on_when_the_interface_ends_with_its_terminal(opened, root, tmp_path):
    # --no-window belongs to a terminal on purpose. The background process does not.
    terminal = opened('--no-window')
    services = Services(root, MemoryVault())
    executor = Executor(services.database, services.vault)
    script = "import time, pathlib\npathlib.Path('begun.txt').write_text('x')\ntime.sleep(4)\npathlib.Path('done.txt').write_text('x')"
    params = {'folder': str(tmp_path), 'language': 'Python', 'program': sys.executable, 'script': script}
    saved = approved(executor, Workflow(name='Slow', steps=(Step(id='slow', capability='script.run', params=params),)))
    run = services.start(saved.id)
    wait_for((tmp_path / 'begun.txt').exists, what='the script')
    end_tree(terminal)
    wait_for(lambda: not held(root, WEB), what='the end of the interface')
    assert held(root, LOCK)
    assert finished(executor, run, 20).state is RunState.COMPLETED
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


def number(root) -> int:
    try:
        return noted(root) if held(root, LOCK) else 0
    except (OSError, ValueError):
        return 0


def lose(pid: int) -> None:
    subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True, check=True)


def watched(root) -> list[tuple[int, int]]:
    """Each guard with the process that it looks after, in order."""
    if not (root / 'logs/guard.log').exists():
        return []
    found = re.findall(r'Guard (\d+) looks after the background process (\d+)', (root / 'logs/guard.log').read_text(encoding='utf-8'))
    return [(int(guard), int(worker)) for guard, worker in found]


@pytest.fixture
def worker(root, monkeypatch):
    """The background process and its guard, without any interface."""
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    client = AgentClient(root)
    client.ensure()
    wait_for(lambda: held(root, GUARD) and watched(root), 20, 'the guard')
    yield client
    assert client.quit()


def test_a_lost_background_process_comes_back_without_an_interface(worker, root, tmp_path):
    begun, done = tmp_path / 'begun.txt', tmp_path / 'done.txt'
    script = f"import time\nopen(r'{begun}', 'a').write('x')\ntime.sleep(6)\nopen(r'{done}', 'a').write('x')"
    params = {'folder': str(tmp_path), 'language': 'Python', 'program': sys.executable, 'script': script}
    services = Services(root, MemoryVault())
    executor = Executor(services.database, services.vault)
    saved = approved(executor, Workflow(name='Slow', steps=(Step(id='slow', capability='script.run', params=params),)))
    run = services.start(saved.id)
    wait_for(begun.exists, what='the script')
    before = number(root)
    lose(before)
    after = wait_for(lambda: (n := number(root)) != before and n, 30, 'the next one')
    ended = finished(executor, run, 10)
    assert ended.state is RunState.UNKNOWN, 'Nobody knows how far it came.'
    time.sleep(7)
    assert not done.exists(), 'What the lost process had started ended with it.'
    assert begun.read_text() == 'x', 'It is not done again.'
    assert len(services.runs.recent()) == 1
    assert number(root) == after, 'One and the same.'
    assert [w for _, w in watched(root)] == [before, after]
    assert len({g for g, _ in watched(root)}) == 1, 'One guard for both.'
    assert subprocess.run(command('--agent'), timeout=30, check=False).returncode == 0, 'A second one ends at once.'
    assert subprocess.run(command('--guard'), timeout=30, check=False).returncode == 0
    assert number(root) == after


def test_ending_the_program_is_no_loss(worker, root):
    assert worker.quit()
    assert not held(root, LOCK)
    assert not held(root, GUARD)
    time.sleep(5)
    assert not held(root, LOCK)
    assert not (root / 'agent-lost.json').exists()
    assert not (root / ENDING).exists()


def test_ending_the_program_while_the_next_one_is_awaited(worker, root):
    lose(number(root))
    wait_for((root / 'agent-lost.json').exists, 10, 'the guard to notice')
    assert subprocess.run(command('--quit'), timeout=60, check=False).returncode == 0
    assert not held(root, GUARD)
    time.sleep(6)
    assert not held(root, LOCK), 'It does not come back.'


def test_a_lost_guard_is_replaced(worker, root):
    before = number(root)
    lose(watched(root)[0][0])
    wait_for(lambda: len(watched(root)) == 2, 30, 'the next guard')
    assert [w for _, w in watched(root)] == [before, before]
    lose(before)
    assert wait_for(lambda: (n := number(root)) != before and n, 30, 'the next one')


def test_a_lost_background_process_comes_back_while_the_interface_runs(opened, root):
    opened()
    for _ in range(2):
        before = number(root)
        lose(before)
        assert wait_for(lambda old=before: (n := number(root)) != old and n, 30, 'the next one')
    subprocess.run(command('--quit'), timeout=60, check=True)
    time.sleep(3)
    assert not held(root, LOCK), 'Whoever ends the program does not get it back.'
