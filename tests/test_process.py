"""The real background process, started as the application starts it, in a data folder of the test."""

import json
import os
import signal
import subprocess
import sys
import time

import httpx
import pytest

from helpers import approved, finished, wait_for
from infinexa.agent.process import Agent
from infinexa.app.agent_client import AgentClient, AgentGone
from infinexa.app.services import Services
from infinexa.domain.workflow import Step, Workflow
from infinexa.kernel.itself import command
from infinexa.kernel.link import NOTE
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.runs import RunState


@pytest.fixture
def services(root, monkeypatch):
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    made = Services(root, MemoryVault())
    made.agent.ensure()
    yield made
    made.agent.quit()


def slow(tmp_path, marker='done.txt', seconds=30) -> Workflow:
    script = f"import time, pathlib\npathlib.Path('begun.txt').write_text('x')\ntime.sleep({seconds})\npathlib.Path('{marker}').write_text('x')"
    params = {'folder': str(tmp_path), 'language': 'Python', 'program': sys.executable, 'script': script}
    return Workflow(name='Slow', steps=(Step(id='slow', capability='script.run', params=params),))


def begun(services, executor, tmp_path) -> str:
    saved = approved(executor, slow(tmp_path))
    run = services.start(saved.id)
    wait_for((tmp_path / 'begun.txt').exists, what='the script')
    return run


def test_strangers_are_refused(services, root):
    note = json.loads((root / NOTE).read_text(encoding='utf-8'))
    base = f'http://127.0.0.1:{note["port"]}'
    from infinexa.kernel.sealed import unseal

    key = unseal(note['key'])
    assert key not in (root / NOTE).read_text(encoding='utf-8')
    with httpx.Client(trust_env=False) as http:
        good = {'X-Infinexa-Token': key}
        assert http.post(base + '/control/state', headers=good, json={}).status_code == 200
        assert http.post(base + '/control/state', json={}).status_code == 401
        assert http.post(base + '/control/state', headers={'X-Infinexa-Token': 'x'}, json={}).status_code == 401
        assert http.post(base + '/control/state', headers={**good, 'Origin': 'https://example.com'}, json={}).status_code == 403
        assert http.post(base + '/control/state', headers={**good, 'Host': 'evil.example'}, json={}).status_code == 403
        assert http.post(base + '/gateway/step', headers=good, json={}).status_code == 401, 'one key does not open the other door'
        assert http.post(base + '/control/shell', headers=good, json={'command': 'whoami'}).status_code == 404
        assert not http.get(base + '/control/state', headers=good).is_success
        # A refusal always arrives, also when much was sent with it.
        for _ in range(40):
            assert http.post(base + '/gateway/step', json={'x': 'y' * 200_000}).status_code == 401


def test_start_needs_an_approval(services, tmp_path):
    saved = services.save(slow(tmp_path))
    with pytest.raises(ValueError, match='approve'):
        services.start(saved.id)
    assert not services.runs.recent()


def test_only_one_process_looks_after_a_folder(services):
    second = subprocess.run(command('--agent'), timeout=30, check=False)
    assert second.returncode == 0
    assert services.agent.state()['running'] == 0


def test_emergency_stop_ends_the_script_and_pauses(services, executor, tmp_path):
    run = begun(services, executor, tmp_path)
    services.agent.stop_all()
    assert finished(executor, run, 15).state is RunState.CANCELLED
    assert services.settings.get('paused')
    assert not (tmp_path / 'done.txt').exists()
    with pytest.raises(ValueError, match='paused'):
        services.start(services.workflows.all()[0].id)
    services.agent.pause(False)
    assert not services.agent.state()['paused']


def test_a_killed_process_is_replaced_and_the_result_is_unknown(services, executor, root, tmp_path):
    run = begun(services, executor, tmp_path)
    # The recorded process, because python.exe of a virtual environment only starts another one.
    os.kill(json.loads((root / NOTE).read_text(encoding='utf-8'))['pid'], signal.SIGTERM)
    wait_for(lambda: not services.agent.alive(), what='the end of the process')
    fresh = AgentClient(root)
    fresh.ensure()
    assert finished(executor, run, 10).state is RunState.UNKNOWN
    assert len(services.runs.recent()) == 1, 'it is not started again by itself'
    assert 'nobody knows' in services.explain(services.runs.get(run), services.runs.steps(run))
    assert fresh.quit()


def test_quit_records_what_it_stopped(services, executor, tmp_path):
    run = begun(services, executor, tmp_path)
    assert services.agent.quit()
    assert services.runs.get(run).state is RunState.CANCELLED


def test_a_background_process_that_cannot_start_says_so_at_once(root, monkeypatch):
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    (root / 'infinexa.sqlite').write_text('This is not a database. ' * 50)
    client = AgentClient(root)
    began = time.monotonic()
    with pytest.raises(AgentGone, match='logs folder'):
        client.ensure()
    assert time.monotonic() - began < 15
    assert (root / 'logs/agent.log').read_text(encoding='utf-8').count('because of a fault') == 1, 'one attempt only'


def test_nothing_is_stored_or_accepted_for_n8n_before_it_is_used(tmp_path):
    vault = MemoryVault()
    agent = Agent(tmp_path, vault)
    try:
        assert not vault._values
        assert agent.server.keys['gateway']() == ''
    finally:
        agent.server.server_close()
