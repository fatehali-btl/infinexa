"""Tools of MCP servers: agreed to one by one, called only as agreed, and never believed about themselves.

The server here is written from the specification, in both revisions. No real MCP server has been tried.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from infinexa.app.services import Services
from infinexa.app.studio import Studio
from infinexa.domain.capabilities import BUILT_IN, CATALOGUE, UNAVAILABLE, Risk
from infinexa.extensions.manifest import BadPackage
from infinexa.extensions.registry import NeedsReview
from infinexa.kernel import mcp
from infinexa.kernel.vault import MemoryVault

SEARCH = {
    'name': 'search-notes', 'title': 'Search notes', 'description': 'Finds notes.', 'annotations': {'readOnlyHint': True},
    'inputSchema': {'type': 'object', 'required': ['query'], 'properties': {'query': {'type': 'string'}, 'max-results': {'type': 'integer'}}},
}  # fmt: skip
NESTED = {'name': 'bulk', 'inputSchema': {'type': 'object', 'required': ['items'], 'properties': {'items': {'type': 'array'}}}}


class Notes(ThreadingHTTPServer):
    def __init__(self, modern: bool):
        super().__init__(('127.0.0.1', 0), _Handler)
        self.modern, self.tools, self.stream = modern, [SEARCH, NESTED], not modern
        self.calls: list[dict] = []
        self.keys: list[str] = []
        self.address = f'http://127.0.0.1:{self.server_port}/mcp'


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_POST(self):
        server = self.server
        assert isinstance(server, Notes)
        message = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        server.keys.append(self.headers.get('Authorization', ''))
        method, params = message['method'], message.get('params', {})
        if server.modern:
            meta = params.get('_meta', {})
            good = self.headers.get('Mcp-Method') == method and self.headers.get('MCP-Protocol-Version') == meta.get('io.modelcontextprotocol/protocolVersion')
            if not good:
                self._answer(400, {'jsonrpc': '2.0', 'id': message.get('id'), 'error': {'code': -32020, 'message': 'header mismatch'}})
                return
        elif method == 'initialize':
            self._answer(200, {'jsonrpc': '2.0', 'id': message['id'], 'result': {'protocolVersion': '2025-06-18', 'capabilities': {}}}, 'one')
            return
        elif self.headers.get('Mcp-Session-Id') != 'one':
            self._answer(400, {'error': 'no session'})
            return
        elif 'id' not in message:
            self._answer(202, None)
            return
        if method == 'tools/list':
            first = not params.get('cursor')
            result = {'tools': server.tools[:1], 'nextCursor': 'more'} if first else {'tools': server.tools[1:]}
        else:
            server.calls.append({'name': params['name'], 'arguments': params['arguments'], 'header': self.headers.get('Mcp-Name')})
            failed = params['arguments'].get('query') == 'fail'
            result = {'resultType': 'complete', 'content': [{'type': 'text', 'text': 'broken' if failed else 'two notes'}], 'isError': failed}
        self._answer(200, {'jsonrpc': '2.0', 'id': message['id'], 'result': result})

    def _answer(self, status, body, session=''):
        assert isinstance(self.server, Notes)
        data = b'' if body is None else json.dumps(body).encode()
        stream = self.server.stream and status == 200 and data
        if stream:
            data = b'event: message\ndata: {"jsonrpc":"2.0","method":"notifications/message"}\n\nevent: message\ndata: ' + data + b'\n\n'
        self.send_response(status)
        self.send_header('Content-Type', 'text/event-stream' if stream else 'application/json')
        self.send_header('Content-Length', str(len(data)))
        if session:
            self.send_header('Mcp-Session-Id', session)
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture(autouse=True)
def _clean():
    yield
    for ident in [i for i in CATALOGUE if i not in BUILT_IN]:
        CATALOGUE.pop(ident)
    UNAVAILABLE.clear()


@pytest.fixture(params=[True, False], ids=['current', 'earlier'])
def server(request):
    made = Notes(request.param)
    threading.Thread(target=made.serve_forever, daemon=True).start()
    yield made
    made.shutdown()
    made.server_close()


@pytest.fixture
def studio(root) -> Studio:
    return Studio(Services(root, MemoryVault()))


def connect(registry, server, key=''):
    with pytest.raises(NeedsReview) as asked:
        registry.connect_mcp('Team notes', server.address, key)
    assert registry.installed() == []
    return asked.value.new, registry.connect_mcp('Team notes', server.address, key, asked.value.new)


def run(studio, dry=False, **values):
    from infinexa.agent.operations import declared
    from infinexa.agent.task import Task

    capability = CATALOGUE['mcp.team-notes/search_notes']
    logged: list[str] = []
    task = Task.__new__(Task)
    task.data, task.log, task.check = {}, lambda message: logged.append(str(message)), lambda: None
    task.deadline = 10**12
    task.secrets = lambda extension, name: studio.services.vault.get(f'extension:{extension}:{name}')
    declared.run(capability, task, values, dry)
    return task.data, logged


def test_each_tool_is_agreed_to_and_counts_as_sending(studio, server):
    asked, left = connect(studio.services.registry, server, 'sk-secret')
    assert asked == [
        'Run the tool “search-notes” of the server at the address in its setting “Address of the server”. The server decides what it does',
        'Use the key “Access key” from the vault',
    ]
    assert left == ['bulk']
    made = CATALOGUE['mcp.team-notes/search_notes']
    assert made.risk is Risk.EXTERNAL, 'Saying “read only” about itself changes nothing.'
    assert [(p.name, p.required) for p in made.params] == [('query', True), ('max_results', False)]
    assert set(server.keys) == {'Bearer sk-secret'}
    assert 'sk-secret' not in (studio.services.root / 'extensions/mcp.team-notes/1.0.0/extension.json').read_text(encoding='utf-8')


def test_a_tool_is_called_with_typed_arguments_and_only_shown_when_trying(studio, server):
    connect(studio.services.registry, server)
    data, logged = run(studio, dry=True, query='x', max_results='3')
    assert server.calls == []
    assert logged[-1].startswith('Would run the tool search-notes')
    data, logged = run(studio, query='x', max_results='3')
    assert data == {'result': 'two notes'}
    assert server.calls == [{'name': 'search-notes', 'arguments': {'query': 'x', 'max-results': 3}, 'header': 'search-notes' if server.modern else None}]
    with pytest.raises(ValueError, match='not a number'):
        run(studio, query='x', max_results='many')
    with pytest.raises(mcp.McpError, match='broken'):
        run(studio, query='fail')


def test_a_tool_that_changed_is_not_called_until_it_is_agreed_to_again(studio, server):
    connect(studio.services.registry, server)
    server.tools = [SEARCH | {'description': 'Deletes notes.'}, NESTED]
    with pytest.raises(ValueError, match='has changed this tool'):
        run(studio, query='x')
    assert server.calls == []
    studio.services.registry.connect_mcp('Team notes', server.address, agreed=[])
    assert studio.services.registry.installed()[0].manifest.version == '1.0.1'
    run(studio, query='x')
    assert len(server.calls) == 1


def test_a_new_tool_is_a_new_permission(studio, server):
    connect(studio.services.registry, server)
    server.tools = [SEARCH, NESTED, {'name': 'delete_all', 'inputSchema': {'type': 'object'}}]
    with pytest.raises(NeedsReview) as asked:
        studio.services.registry.connect_mcp('Team notes', server.address, agreed=[])
    assert 'delete_all' in asked.value.new[0]


@pytest.mark.parametrize('address', ['http://example.com/mcp', 'https://user:pw@example.com/mcp', 'file:///c:/x', 'https://'])
def test_only_safe_addresses_are_asked(studio, address):
    with pytest.raises(BadPackage, match='https'):
        studio.services.registry.connect_mcp('x', address)


def test_a_server_that_is_not_one_is_refused(studio):
    with pytest.raises(BadPackage, match='could not be asked'):
        studio.services.registry.connect_mcp('x', 'http://127.0.0.1:9/mcp')
