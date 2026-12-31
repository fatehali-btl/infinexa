"""What the guard takes for a loss, and when it gives up. The processes are small stand-ins that hold the real lock and note."""

import json
import os
import subprocess
import sys
import threading
import time

import pytest

from helpers import wait_for
from infinexa.agent import guard as module
from infinexa.agent.guard import Guard
from infinexa.app.agent_client import AgentClient, AgentGone
from infinexa.kernel import desktop
from infinexa.kernel.link import ENDING, LOCK, NOTE
from infinexa.kernel.losses import LIMIT, Losses, pause
from infinexa.kernel.programs import Running
from infinexa.kernel.single import Lock

pytestmark = pytest.mark.skipif(sys.platform != 'win32', reason='Only Windows has a guard so far')
# Holds the lock and the note like the background process until its input ends, then ends in the way it is told.
WORKER = """
import json, os, sys
from pathlib import Path
from infinexa.kernel.single import Lock
root, code, tidy = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3] == 'tidy'
lock = Lock(root / 'agent.lock')
assert lock.take_soon()
(root / 'agent.json').write_text(json.dumps({'pid': os.getpid()}))
print('ready', flush=True)
sys.stdin.read()
if tidy:
    (root / 'agent.json').unlink()
os._exit(code)
"""


class World:
    def __init__(self, root):
        self.root, self.started, self.next = root, 0, (1, 'untidy')
        self.workers: list[subprocess.Popen] = []
        self.guards: list[threading.Thread] = []
        self.watching = threading.Event()

    def work(self, code=0, tidy='tidy') -> subprocess.Popen:
        one = subprocess.Popen([sys.executable, '-c', WORKER, str(self.root), str(code), tidy], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        assert one.stdout
        assert one.stdout.readline().strip() == b'ready'
        self.workers.append(one)
        return one

    def start_apart(self, what):
        assert what == '--agent'
        self.started += 1
        return self.work(*self.next)

    def guard(self) -> threading.Thread:
        thread = threading.Thread(target=Guard(self.root).run, daemon=True)
        thread.start()
        self.guards.append(thread)
        # A guard that looks only after its worker has ended finds nothing to look after and ends. So wait for the state, not for a time.
        wait_for(self.watching.is_set, 10, 'the guard to wait for the end of its process')
        assert thread.is_alive()
        return thread


def end(worker: subprocess.Popen) -> None:
    assert worker.stdin
    worker.stdin.close()
    worker.wait(10)


def watched(event: threading.Event) -> type[Running]:
    """Running that tells when the guard has begun to wait for the end of a process."""

    class Watched(Running):
        def poll(self, seconds: float | None = 0) -> int | None:
            if seconds is None:
                event.set()
            return super().poll(seconds)

    return Watched


@pytest.fixture
def world(root, monkeypatch):
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    made = World(root)
    monkeypatch.setattr(module, 'start_apart', made.start_apart)
    monkeypatch.setattr(module, 'Running', watched(made.watching))
    monkeypatch.setattr(module, 'pause', lambda count: 0.4)
    yield made
    # A guard that is left would start the real background process as soon as its worker ends.
    (root / ENDING).touch()
    for worker in made.workers:
        if worker.poll() is None:
            end(worker)
    for thread in made.guards:
        thread.join(10)
        assert not thread.is_alive()


@pytest.mark.parametrize(('code', 'tidy', 'lost'), [(0, 'tidy', 0), (1, 'tidy', 1), (3221225477, 'untidy', 1), (0, 'untidy', 1)])
def test_only_an_end_that_was_asked_for_is_none(world, code, tidy, lost):
    worker = world.work(code, tidy)
    thread = world.guard()
    end(worker)
    if lost:
        wait_for(lambda: world.started == 1, 10, 'the next process')
        time.sleep(0.5)
        assert thread.is_alive()
        assert world.started == 1
    else:
        thread.join(5)
        assert not thread.is_alive()
        assert not world.started


def test_it_gives_up(world, root):
    worker = world.work(1, 'untidy')
    thread = world.guard()
    for n in range(LIMIT):
        end(worker)
        wait_for(lambda n=n: world.started == n + 1 and len(world.workers) == n + 2, 10, 'the next process')
        time.sleep(0.3)
        worker = world.workers[-1]
    end(worker)
    thread.join(5)
    assert not thread.is_alive()
    assert world.started == LIMIT
    client = AgentClient(root)
    with pytest.raises(AgentGone, match='not started again'):
        client.state()
    assert client.recover() == 0, 'The server does not go on where the guard gave up.'
    assert Losses(root).given_up


@pytest.mark.parametrize('why', ['the person ends the program', 'Windows signs out'])
def test_nothing_is_started_when(world, root, monkeypatch, why):
    worker = world.work(1, 'untidy')
    thread = world.guard()
    if why == 'Windows signs out':
        monkeypatch.setattr(desktop, 'signing_out', lambda: True)
    else:
        (root / ENDING).touch()
    end(worker)
    thread.join(5)
    assert not thread.is_alive()
    assert not world.started


def late_guard(world) -> threading.Thread:
    """A guard whose first look comes after its process has ended, as when the process dies just after it started the guard."""
    thread = threading.Thread(target=Guard(world.root).run, daemon=True)
    thread.start()
    world.guards.append(thread)
    return thread


def test_a_process_that_ended_before_the_first_look_is_a_loss(world):
    end(world.work(1, 'untidy'))
    thread = late_guard(world)
    wait_for(lambda: world.started == 1, 10, 'the next process')
    # It looks after the new process now, and starts nothing more while that one lives.
    wait_for(world.watching.is_set, 10, 'the guard to wait for the end of the new process')
    assert thread.is_alive()
    assert world.started == 1


@pytest.mark.parametrize('why', ['asked to end', 'signing out', 'ended by itself', 'given up'])
def test_nothing_is_started_for_an_end_before_the_first_look_when(world, root, monkeypatch, why):
    code, tidy = (0, 'tidy') if why == 'ended by itself' else (1, 'untidy')
    end(world.work(code, tidy))
    if why == 'asked to end':
        (root / ENDING).touch()
    elif why == 'signing out':
        monkeypatch.setattr(desktop, 'signing_out', lambda: True)
    elif why == 'given up':
        for _ in range(LIMIT):
            Losses(root).note()
    thread = late_guard(world)
    thread.join(5)
    assert not thread.is_alive()
    assert not world.started


def test_it_follows_a_process_that_somebody_else_started(world, monkeypatch):
    # The other process has to be there within the pause, also on a busy computer.
    monkeypatch.setattr(module, 'pause', lambda count: 4)
    worker = world.work(1, 'untidy')
    thread = world.guard()
    end(worker)
    other = world.work(0, 'tidy')
    time.sleep(4.5)
    assert not world.started
    end(other)
    thread.join(5)
    assert not thread.is_alive()


def test_an_old_note_is_not_taken_for_the_process(root):
    """Windows gives the number of a process that ended to another one. This one runs, but holds no lock."""
    (root / NOTE).write_text(json.dumps({'pid': os.getpid()}))
    lock = Lock(root / LOCK)
    assert lock.take()
    lock.release()
    assert Guard(root)._found() is None


def test_losses_are_counted_within_an_hour(root, monkeypatch):
    losses, now = Losses(root), [1000.0]
    monkeypatch.setattr(time, 'time', lambda: now[0])
    assert [losses.note() for _ in range(LIMIT)] == [1, 2, 3, 4, 5]
    now[0] += 3601
    assert losses.note() == 1
    assert [losses.note() for _ in range(LIMIT)] == [2, 3, 4, 5, 0]
    assert losses.given_up
    now[0] += 4000
    assert losses.given_up, 'Until a person starts it. Otherwise it would go on for ever, only slower.'
    losses.forget()
    assert not losses.given_up
    assert [pause(n) for n in (1, 2, 5, 9)] == [2, 4, 32, 60]
    (root / 'agent-lost.json').write_text('damaged')
    assert losses.note() == 1
