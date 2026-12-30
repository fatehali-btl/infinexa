"""The proof of concept against a real n8n 2.49.9. Nothing in here imitates n8n.

The other services of scenario 4 are imitated: a small web server stands in for Jira and Teams.
"""

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx
import pytest

from helpers import approved, finished, git, merge_step, repository, wait_for
from infinexa.agent.process import Agent
from infinexa.domain.capabilities import N8N
from infinexa.domain.validation import owner_for, validate
from infinexa.domain.workflow import FileTrigger, Owner, ScheduleTrigger, Step, Workflow
from infinexa.engine.n8n.adapter import GATEWAY, WEBHOOK
from infinexa.engine.port import EngineUnavailable
from infinexa.kernel.link import HEADER
from infinexa.kernel.link import N8N_KEY as KEY
from infinexa.kernel.status import Status
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.runs import RunState

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from dev_n8n import PROJECT, RUNTIME, DevN8n, free_ports, installed

pytestmark = [pytest.mark.live_n8n, pytest.mark.skipif(not installed(), reason='Run scripts/dev_n8n.py install first')]


@pytest.fixture(scope='module')
def n8n():
    # Each worker has an n8n of its own, so that the tests can run side by side.
    number = int(os.environ.get('PYTEST_XDIST_WORKER', 'gw0').removeprefix('gw'))
    instance = DevN8n(PROJECT / '.work' / f'n8n-tests-{number}', free_ports(15790 + 200 * number))
    instance.start()
    yield instance
    assert instance.process is not None
    ended = instance.process.poll()
    instance.stop()
    assert ended is None, f'n8n ended by itself with {ended}, so the tests after that say nothing about our side.'


@pytest.fixture
def agent(n8n, root):
    vault = MemoryVault()
    vault.set(KEY, n8n.key())
    agent = Agent(root, vault)
    agent.executor.settings.set('n8n_address', n8n.address)
    thread = threading.Thread(target=agent.run)
    thread.start()
    yield agent
    agent.ending.set()
    thread.join(20)
    client = agent.n8n.client()
    for item in client.workflows():
        if item['active']:
            client.unpublish(item['id'])
        client.delete_workflow(item['id'])


@pytest.fixture
def services():
    """Stands in for Jira and Teams and remembers what it received."""
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            received.append((self.path, body))
            self.send_response(500 if self.path == '/broken' else 200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"key":"SIM-1"}')

        def log_message(self, format: str, *args: object) -> None:
            pass

    class Server(HTTPServer):
        received: list[tuple[str, object]]
        url: str

    server = Server(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    server.received = received
    server.url = f'http://127.0.0.1:{server.server_address[1]}'
    yield server
    server.shutdown()
    server.server_close()


def start(agent, workflow, key='k', files=()):
    validate(workflow)
    return agent.n8n.start(approved(agent.executor, workflow), 'test', key, list(files))


def script(folder, text, ident='go', **more):
    params = {'folder': str(folder), 'language': 'Python', 'program': sys.executable, 'script': text}
    return Step(id=ident, capability='script.run', params=params, **more)


def states(agent, run):
    return {s.step: s.state for s in agent.executor.runs.steps(run)}


def test_the_connection_and_a_wrong_key(agent, n8n):
    assert agent.n8n.health().ready
    agent.vault.set(KEY, 'wrong')
    agent.n8n.forget()
    assert agent.n8n.health().text == 'n8n refused the API key.'
    agent.vault.set(KEY, n8n.key())
    agent.n8n.forget()


def test_every_node_of_the_catalogue_exists_in_this_version():
    known = {}
    for node in json.loads((RUNTIME / 'node_modules/n8n-nodes-base/dist/types/nodes.json').read_text(encoding='utf-8')):
        versions = node['version'] if isinstance(node['version'], list) else [node['version']]
        entry = known.setdefault('n8n-nodes-base.' + node['name'].removeprefix('n8n-nodes-base.'), (set(), set()))
        entry[0].update(versions)
        entry[1].update(c['name'] for c in node.get('credentials', []))
    for capability in N8N:
        assert capability.node is not None, capability.id
        versions, credentials = known[capability.node.type]
        assert capability.node.version in versions, capability.id
        assert not capability.node.credential or capability.node.credential in credentials, capability.id


def test_1_five_repositories(agent, tmp_path):
    repos = tmp_path / 'repos'
    folders = {
        'clean': repository(repos, 'clean'), 'current': repository(repos, 'current', ahead=False), 'dirty': repository(repos, 'dirty', dirty=True),
        'conflict': repository(repos, 'conflict', conflict=True), 'gone': repository(repos, 'gone'),
    }  # fmt: skip
    plan = Workflow(name='Merge', owner=Owner.N8N, steps=tuple(merge_step(n, p) for n, p in folders.items()), on_failure='continue')
    head = git(folders['conflict'], 'rev-parse', 'feature')
    (repos / 'gone.git').rename(repos / 'moved.git')
    run = start(agent, plan)
    assert finished(agent.executor, run).state is RunState.ATTENTION
    assert states(agent, run) == {
        'clean': Status.COMPLETED, 'current': Status.UP_TO_DATE, 'dirty': Status.SKIPPED, 'conflict': Status.CONFLICT, 'gone': Status.FAILED,
    }  # fmt: skip
    assert (folders['clean'] / 'file.txt').read_text() == 'theirs\n'
    assert git(folders['conflict'], 'rev-parse', 'feature') == head


def test_2_n8n_keeps_the_schedule_of_a_backup(agent, tmp_path):
    source, copies = tmp_path / 'source', tmp_path / 'copies'
    source.mkdir()
    copies.mkdir()
    (source / 'a.txt').write_text('a')
    step = Step(id='backup', capability='files.backup', params={'folder': str(source), 'destination': str(copies), 'keep': 2})
    saved = approved(agent.executor, Workflow(name='Backup', owner=Owner.N8N, trigger=ScheduleTrigger(cron='* * * * *'), steps=(step,)))
    agent.n8n.publish(saved)
    run = wait_for(lambda: next(iter(agent.executor.runs.recent(5, saved.id)), None), 75, 'the schedule of n8n')
    assert run.reason == 'Schedule'
    assert finished(agent.executor, run.id).state is RunState.COMPLETED
    # Our own scheduler looked at it every second as well and left it alone.
    assert len(agent.executor.runs.recent(5, saved.id)) == 1
    assert len(list(copies.iterdir())) == 1
    agent.n8n.withdraw(saved.id)
    assert not agent.n8n.client().api('GET', f'/workflows/{agent.executor.workflows.link(saved.id)["external"]}')['active']


def test_3_a_file_arrives(agent, tmp_path):
    inbox, done = tmp_path / 'in', tmp_path / 'done'
    inbox.mkdir()
    done.mkdir()
    steps = (
        Step(id='check', capability='files.check_table', params={'columns': 'Name'}, files_from='trigger'),
        Step(id='move', capability='files.move', params={'folder': str(done)}, after=('check',), files_from='check'),
    )
    saved = approved(agent.executor, Workflow(name='Arrivals', owner=Owner.N8N, trigger=FileTrigger(folder=str(inbox), pattern='*.csv'), steps=steps))
    time.sleep(2)
    (inbox / 'new.csv').write_text('Name\nA\n')
    run = wait_for(lambda: next(iter(agent.executor.runs.recent(5, saved.id)), None), 20, 'the file')
    assert finished(agent.executor, run.id).state is RunState.COMPLETED
    assert (done / 'new.csv').exists()


def test_4_a_simulated_mail_becomes_a_ticket_and_a_message(agent, services, tmp_path):
    mail = tmp_path / 'mail'
    mail.mkdir()
    (mail / 'exception.eml').write_text('Subject: NullReferenceException in Payroll\n\nat Payroll.Run()\n')
    read = 'import json,os\nfor f in json.load(open(os.environ["STUDIO_FILES"])): print(open(f).readline().strip())'
    body = lambda text: json.dumps({'summary': text})  # noqa: E731
    steps = (
        script(mail, read, 'analyse', files_from='trigger'),
        Step(id='ticket', capability='http.request', params={'url': services.url + '/jira', 'body': body('New exception')}, after=('analyse',)),
        Step(id='tell', capability='http.request', params={'url': services.url + '/teams', 'body': body('Ticket prepared')}, after=('ticket',)),
    )
    plan = Workflow(name='Exceptions', owner=Owner.N8N, trigger=FileTrigger(folder=str(mail), pattern='*.eml'), steps=steps)
    assert owner_for(plan) == 'n8n'
    run = start(agent, plan, files=[str(mail / 'exception.eml')])
    assert finished(agent.executor, run).state is RunState.COMPLETED
    assert [path for path, _ in services.received] == ['/jira', '/teams']
    assert 'NullReferenceException' in agent.executor.runs.step(run, 'analyse').detail


@pytest.mark.parametrize(('site', 'user'), [('github', {'user': 'someone'}), ('gitlab', {})])
def test_the_real_connector_creates_an_issue_in_a_simulated_site(agent, services, site, user):
    client = agent.n8n.client()
    account = client.create_credential(f'Test {site}', f'{site}Api', {'server': services.url, 'accessToken': 'test-value', **user})
    try:
        params = {'owner': 'team', 'repository': 'shop', 'title': 'Backup failed', 'description': 'No space left'}
        run = start(agent, Workflow(name=site, owner=Owner.N8N, steps=(Step(id='issue', capability=f'{site}.create_issue', params=params),)))
        assert finished(agent.executor, run).state is RunState.COMPLETED, agent.executor.runs.steps(run)
        assert len(services.received) == 1
        path, body = services.received[0]
        assert path.endswith('/issues')
        assert 'shop' in path
        assert body['title'] == 'Backup failed'
    finally:
        client.delete_credential(account)


def test_the_result_of_a_step_reaches_a_message(agent, services, tmp_path):
    (tmp_path / 'big.txt').write_text('x')
    steps = (
        Step(id='find', capability='files.find', params={'folder': str(tmp_path), 'pattern': '*.txt'}),
        Step(id='tell', capability='http.request', params={'url': services.url + '/teams', 'body': '[[find]]'}, after=('find',)),
    )
    run = start(agent, Workflow(name='Report', owner=Owner.N8N, steps=steps))
    # The detail is plain text and not JSON, so n8n refuses the body. It must fail loudly and send nothing.
    assert finished(agent.executor, run).state is RunState.ATTENTION
    assert states(agent, run)['tell'] is Status.FAILED and not services.received


def test_a_failure_takes_the_other_way(agent, services, tmp_path):
    steps = (
        script(tmp_path, 'raise SystemExit(4)', 'bad'),
        script(tmp_path, 'open("next.txt","w")', 'next', after=('bad',)),
        script(tmp_path, 'open("rescue.txt","w")', 'rescue', after=('bad',), when='failure'),
    )
    run = start(agent, Workflow(name='Branch', owner=Owner.N8N, steps=steps))
    assert finished(agent.executor, run).state is RunState.ATTENTION
    found = states(agent, run)
    assert found['bad'] is Status.FAILED and found['rescue'] is Status.COMPLETED
    assert (tmp_path / 'rescue.txt').exists() and not (tmp_path / 'next.txt').exists()


def test_a_failed_n8n_step_is_reported(agent, services):
    step = Step(id='send', capability='http.request', params={'url': services.url + '/broken', 'body': '{}'})
    run = start(agent, Workflow(name='Broken', owner=Owner.N8N, steps=(step,)))
    result = finished(agent.executor, run)
    assert result.state is RunState.ATTENTION
    assert '500' in agent.executor.runs.step(run, 'send').detail


def test_a_repeated_webhook_has_no_second_effect(agent, n8n, tmp_path):
    saved = approved(agent.executor, Workflow(name='Once', owner=Owner.N8N, steps=(script(tmp_path, 'open("n.txt","a").write("x")'),)))
    run = agent.n8n.start(saved, 'test', 'k', [])
    finished(agent.executor, run)
    path = agent.executor.workflows.link(saved.id)['path']
    agent.n8n.client().webhook(path, HEADER, agent.vault.get(WEBHOOK), {'run': run})
    external = agent.executor.workflows.link(saved.id)['external']
    wait_for(lambda: [e for e in agent.n8n.client().executions(external) if e['status'] == 'error'], 15, 'the refused execution')
    assert (tmp_path / 'n.txt').read_text() == 'x'


def test_a_stranger_cannot_start_or_call(agent, n8n, tmp_path):
    saved = approved(agent.executor, Workflow(name='Closed', owner=Owner.N8N, steps=(script(tmp_path, 'open("n.txt","w")'),)))
    agent.n8n.publish(saved)
    path = agent.executor.workflows.link(saved.id)['path']
    assert httpx.post(f'{n8n.address}/webhook/{path}', json={'run': ''}).status_code == 403
    gate = agent.server.address
    good = {HEADER: agent.vault.get(GATEWAY)}
    assert httpx.post(f'{gate}/gateway/step', json={}).status_code == 401
    assert httpx.post(f'{gate}/control/quit', json={}, headers=good).status_code == 401
    assert httpx.post(f'{gate}/gateway/step', json={}, headers={**good, 'Origin': 'https://evil.example'}).status_code == 403
    assert httpx.post(f'{gate}/gateway/step', json={}, headers={**good, 'Host': 'evil.example'}).status_code == 403
    assert httpx.post(f'{gate}/gateway/run', json={'command': 'dir'}, headers=good).status_code == 404
    assert not (tmp_path / 'n.txt').exists()


def test_editing_in_n8n_cannot_change_what_happens_here(agent, tmp_path):
    saved = approved(agent.executor, Workflow(name='Safe', owner=Owner.N8N, steps=(script(tmp_path, 'open("n.txt","w")'),)))
    agent.n8n.publish(saved)
    body = agent.n8n.client().api('GET', f'/workflows/{agent.executor.workflows.link(saved.id)["external"]}')
    # No setting of a local step and no secret is in n8n.
    text = json.dumps(body)
    assert 'n.txt' not in text and 'python' not in text.lower()
    assert agent.vault.get(GATEWAY) not in text and agent.vault.get(WEBHOOK) not in text


def test_cancel_ends_the_script_and_the_execution(agent, tmp_path):
    steps = (script(tmp_path, 'import time\nopen("on.txt","w").close()\ntime.sleep(60)'), script(tmp_path, 'open("second.txt","w")', 'second', after=('go',)))
    run = start(agent, Workflow(name='Long', owner=Owner.N8N, steps=steps))
    wait_for((tmp_path / 'on.txt').exists, 20, 'the script')
    began = time.monotonic()
    agent.n8n.cancel(run)
    assert finished(agent.executor, run).state is RunState.CANCELLED
    assert time.monotonic() - began < 10
    assert not (tmp_path / 'second.txt').exists()


def test_zz_n8n_goes_away_and_comes_back(agent, n8n, tmp_path):
    """Last, because it stops the shared n8n. A start fails cleanly, and a run that was cut off is not repeated."""
    place, other = tmp_path / 'cut', tmp_path / 'elsewhere'
    place.mkdir()
    other.mkdir()
    slow = 'import time\nopen("n.txt","a").write("x")\ntime.sleep(3)'
    saved = approved(
        agent.executor, Workflow(name='Cut', owner=Owner.N8N, steps=(script(place, slow), script(place, 'open("second.txt","w")', 'second', after=('go',))))
    )
    run = agent.n8n.start(saved, 'test', 'k1', [])
    wait_for((place / 'n.txt').exists, 20, 'the script')
    n8n.stop()
    with pytest.raises(EngineUnavailable):
        agent.n8n.client().workflows()
    # Work on this computer goes on without n8n. Another folder, because the script still has this one.
    local = approved(agent.executor, Workflow(name='Local', steps=(Step(id='find', capability='files.find', params={'folder': str(other)}),)))
    assert finished(agent.executor, agent.local.start(local, 'test', 'k2', [])).state is RunState.COMPLETED
    n8n.start()
    result = finished(agent.executor, run, 90)
    assert result.state in (RunState.ATTENTION, RunState.UNKNOWN), result
    assert (place / 'n.txt').read_text() == 'x'
    second = saved.workflow.steps[1].model_copy(update={'after': ()})
    changed = approved(agent.executor, saved.workflow.model_copy(update={'steps': (second,)}), saved.id)
    again = agent.n8n.start(changed, 'test', 'k3', [])
    assert finished(agent.executor, again).state is RunState.COMPLETED


def test_an_app_of_either_engine_can_be_a_step_of_the_other(agent, services, tmp_path):
    """The run of the other app belongs to its own engine. What became of it, and a stop, go through."""
    executor = agent.executor
    send = Step(id='send', capability='http.request', params={'url': services.url + '/x', 'body': '{"a": 1}'})
    there = approved(executor, Workflow(name='There', owner=Owner.N8N, steps=(send,)))
    here = approved(executor, Workflow(name='Here', steps=(script(tmp_path, 'open("n.txt","a").write("x")'),)))
    step = lambda other: Step(id='do', capability='app.run', params={'app': other.id})  # noqa: E731
    from_here = approved(executor, Workflow(name='From here', steps=(step(there),)))
    from_there = approved(executor, Workflow(name='From there', owner=Owner.N8N, steps=(step(here),)))
    one, two = agent.local.start(from_here, 'test', 'a', []), agent.n8n.start(from_there, 'test', 'b', [])
    assert finished(executor, one, 60).state is RunState.COMPLETED
    assert finished(executor, two, 60).state is RunState.COMPLETED
    assert services.received == [('/x', {'a': 1})]
    assert (tmp_path / 'n.txt').read_text() == 'x'
    slow = approved(executor, Workflow(name='Slow', owner=Owner.N8N, steps=(script(tmp_path, 'import time; open("on.txt","w"); time.sleep(60)'),)))
    run = agent.local.start(approved(executor, Workflow(name='Stopped', steps=(step(slow),))), 'test', 'c', [])
    wait_for((tmp_path / 'on.txt').exists, 30)
    agent.local.cancel(run)
    assert finished(executor, run, 40).state is RunState.CANCELLED
    assert executor.runs.inner(run, 'do').state is RunState.CANCELLED


def test_rows_in_a_workflow_of_n8n(agent, services, tmp_path):
    """A step on this computer runs for each row that a workflow of n8n sends it.

    One row fails and the others still run. More rows than allowed are refused before the first.
    """
    import openpyxl

    folder = tmp_path / 'rows'
    folder.mkdir()
    for name in ('a', 'c', 'd'):
        book = openpyxl.Workbook()
        sheet = book.active
        assert sheet is not None
        sheet.append(['Name'])
        book.save(folder / f'{name}.xlsx')
    # A file that only claims to be a spreadsheet makes the check of its row fail.
    (folder / 'b.xlsx').write_text('not a workbook')
    finding = Step(id='find', capability='files.find', params={'folder': str(folder), 'scope': 'This folder', 'pattern': '*.xlsx', 'minimumMB': 0})
    each = Step(id='each', capability='files.check_table', params={'columns': 'Name'}, after=('find',), over='find', most=4)
    send = Step(
        id='send',
        capability='http.request',
        params={'url': f'{services.url}/ticket', 'method': 'POST', 'body': '{"done": true}'},
        after=('each',),
        when='always',
    )
    flow = Workflow(name='Rows', steps=(finding, each, send), on_failure='continue')
    flow = flow.model_copy(update={'owner': owner_for(flow)})
    assert flow.owner is Owner.N8N

    run = start(agent, flow, 'rows-1')
    assert finished(agent.executor, run, 180).state is RunState.ATTENTION
    assert states(agent, run)['each'] is Status.FAILED
    assert any(path == '/ticket' for path, _ in services.received), 'a step after the rows still runs'
    rows = {r.title: r.state for r in agent.executor.runs.rows(run, 'each').get('each', [])}
    assert rows == {'a.xlsx': Status.COMPLETED, 'b.xlsx': Status.FAILED, 'c.xlsx': Status.COMPLETED, 'd.xlsx': Status.COMPLETED}, rows

    # Five files are more than the two that this step may run for, so not one of them is checked.
    (folder / 'e.xlsx').write_bytes((folder / 'a.xlsx').read_bytes())
    smaller = flow.model_copy(update={'steps': (finding, each.model_copy(update={'most': 2}), send)})
    run = start(agent, smaller, 'rows-2')
    assert finished(agent.executor, run, 180).state is RunState.ATTENTION
    assert states(agent, run)['each'] is Status.FAILED
    assert 'Nothing was done' in agent.executor.runs.step(run, 'each').detail
    assert agent.executor.runs.rows(run, 'each').get('each', []) == [], 'no row is checked when there are too many of them'


def test_the_longest_wait_for_many_rows_is_one_that_n8n_can_keep(agent, tmp_path):
    """14400 seconds for each of 500 rows are more milliseconds than a timer of Node holds. n8n must still wait for the answer."""
    for name in ('a', 'b'):
        (tmp_path / f'{name}.txt').write_text(name)
    finding = Step(id='find', capability='files.find', params={'folder': str(tmp_path), 'scope': 'This folder', 'pattern': '*.txt', 'minimumMB': 0})
    each = script(tmp_path, 'import time\ntime.sleep(2)  # [[row.name]]', 'each', after=('find',), over='find', most=500, timeout=14400)
    run = start(agent, Workflow(name='Long rows', owner=Owner.N8N, steps=(finding, each)))
    result = finished(agent.executor, run, 90)
    assert result.state is RunState.COMPLETED, (result, agent.executor.runs.steps(run))
