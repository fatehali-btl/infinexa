"""How an answer is written, stopped, broken off and found again. The provider here is a gate that the test opens, so no clock decides."""

import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from helpers import wait_for
from infinexa.ai.planner import follow_ups, visible
from infinexa.ai.providers import Billing, ProviderError, Ready, Stop
from infinexa.app.answers import ENDED, STOPPED
from infinexa.domain.roles import Role
from infinexa.server.api import Told
from test_server import Server, owner, server  # noqa: F401  Fixtures.


class Gate:
    """A provider that says what the test puts in, when the test puts it in."""

    name, title, key_name, billing, streams = 'gate', 'Gate', '', Billing.NONE, True

    def __init__(self):
        self.pieces, self.turns, self.left = queue.Queue(), [], threading.Event()

    def ready(self):
        return Ready(True, '')

    def models(self):
        return []

    def stream(self, system, turns, model, stop):
        self.turns.append(turns)
        pieces = self.pieces = queue.Queue()
        stop.then(lambda: (self.left.set(), pieces.put(None)))
        while (piece := pieces.get(timeout=20)) is not None:
            if isinstance(piece, Exception):
                raise piece
            yield piece


@pytest.fixture
def gate(server) -> Gate:  # noqa: F811
    made = Gate()
    server.services.assistant.providers['gate'] = made
    server.services.settings.set('provider', 'gate')
    return made


def begin(client, gate, text='Tell me something', ident=''):
    asked = len(gate.turns)
    ident = ident or client.post('/api/chats').json()['id']
    answer = client.post(f'/api/chats/{ident}/messages', json={'text': text})
    assert answer.status_code == 200, answer.text
    wait_for(lambda: len(gate.turns) > asked, 20, 'the question at the provider')
    return ident


def read(client, ident):
    return client.get(f'/api/chats/{ident}').json()


def test_parts_are_there_before_the_answer_is_complete(owner, gate):  # noqa: F811
    ident = begin(owner, gate)
    gate.pieces.put('One ')
    assert wait_for(lambda: read(owner, ident)['text'], 5) == 'One'
    gate.pieces.put('two.')
    wait_for(lambda: read(owner, ident)['text'] == 'One two.', 5)
    assert read(owner, ident)['busy']
    gate.pieces.put(None)
    done = wait_for(lambda: not (c := read(owner, ident))['busy'] and c, 5)
    last = done['messages'][-1]
    assert last['text'] == 'One two.' and 'broken' not in last['extra']
    assert [s['text'] for s in last['extra']['activity']] == ['Understanding your request', 'Asking Gate', 'Writing the answer']


def test_stop_before_the_first_word_frees_the_chat_at_once(owner, gate):  # noqa: F811
    ident = begin(owner, gate)
    began = time.monotonic()
    assert owner.post(f'/api/chats/{ident}/stop').json() == {'stopped': True}
    assert time.monotonic() - began < 1
    chat = read(owner, ident)
    assert not chat['busy'] and chat['messages'][-1]['text'] == '' and chat['messages'][-1]['extra']['broken'] == STOPPED
    # The provider is told as well, and does not go on in secret.
    assert gate.left.wait(5)
    # The next question is not refused, and the turn without words is not sent as an empty one.
    begin(owner, gate, 'And now?', ident)
    assert all(t.text for t in gate.turns[-1])
    gate.pieces.put('Now.')
    gate.pieces.put(None)
    done = wait_for(lambda: not (c := read(owner, ident))['busy'] and c, 5)
    assert [m['role'] for m in done['messages']] == ['user', 'assistant', 'user', 'assistant']


def test_what_a_stopped_provider_still_says_reaches_nobody(owner, server, gate):  # noqa: F811
    ident = begin(owner, gate)
    first = gate.pieces
    first.put('Kept ')
    wait_for(lambda: read(owner, ident)['text'], 5)
    # A provider that does not listen to the stop.
    live = server.app.state.answers.get(ident)
    live.stop.then(None)
    owner.post(f'/api/chats/{ident}/stop')
    begin(owner, gate, 'Another question', ident)
    first.put('late words\n```automation\n{"name":"x","trigger":{"kind":"manual"},"steps":[]}\n```')
    first.put(None)
    gate.pieces.put('Second answer.')
    gate.pieces.put(None)
    done = wait_for(lambda: not (c := read(owner, ident))['busy'] and c, 5)
    assert [m['text'] for m in done['messages'] if m['role'] == 'assistant'] == ['Kept', 'Second answer.']
    assert done['draft'] is None


def test_a_stop_after_the_end_changes_nothing(owner, gate):  # noqa: F811
    ident = begin(owner, gate)
    gate.pieces.put('All.')
    gate.pieces.put(None)
    wait_for(lambda: not read(owner, ident)['busy'], 5)
    assert owner.post(f'/api/chats/{ident}/stop').json() == {'stopped': False}
    assert len(read(owner, ident)['messages']) == 2


def test_only_one_of_finish_and_stop_wins():
    for _ in range(200):
        stop = Stop()
        with ThreadPoolExecutor(2) as pool:
            won = [pool.submit(act) for act in (stop.set, stop.finish)]
        assert sorted(w.result() for w in won) == [False, True]


def test_an_answer_that_breaks_off_is_kept_with_the_reason(owner, gate):  # noqa: F811
    ident = begin(owner, gate)
    gate.pieces.put('Half of ')
    gate.pieces.put(ProviderError('The connection was lost.'))
    done = wait_for(lambda: not (c := read(owner, ident))['busy'] and c, 5)
    last = done['messages'][-1]
    assert last['text'] == 'Half of' and last['extra']['broken'] == 'broken' and last['extra']['why'] == 'The connection was lost.'
    # Answered again, the half one is replaced and not doubled.
    asked = len(gate.turns)
    owner.post(f'/api/chats/{ident}/again')
    wait_for(lambda: len(gate.turns) > asked, 5)
    gate.pieces.put('Whole.')
    gate.pieces.put(None)
    done = wait_for(lambda: not (c := read(owner, ident))['busy'] and c, 5)
    assert [m['text'] for m in done['messages']] == ['Tell me something', 'Whole.']


def test_two_questions_at_once_give_one_answer(owner, gate):  # noqa: F811
    ident = begin(owner, gate)
    for path in ('messages', 'again'):
        assert owner.post(f'/api/chats/{ident}/{path}', json={'text': 'Again'} if path == 'messages' else {}).status_code == 400
    assert len(gate.turns) == 1 and len(read(owner, ident)['messages']) == 1
    owner.post(f'/api/chats/{ident}/stop')


def test_chats_answer_beside_each_other(owner, gate):  # noqa: F811
    one = begin(owner, gate, 'First chat')
    first = gate.pieces
    two = begin(owner, gate, 'Second chat')
    second = gate.pieces
    first.put('For one.')
    second.put('For two.')
    wait_for(lambda: read(owner, one)['text'] and read(owner, two)['text'], 5)
    owner.post(f'/api/chats/{one}/stop')
    assert read(owner, two)['busy'] and read(owner, two)['text'] == 'For two.'
    second.put(None)
    done = wait_for(lambda: not (c := read(owner, two))['busy'] and c, 5)
    assert done['messages'][-1]['text'] == 'For two.' and read(owner, one)['messages'][-1]['text'] == 'For one.'


@pytest.mark.parametrize('clean_end', [True, False])
def test_what_was_written_is_there_after_the_program_ended(root, clean_end):
    before = Server(root)
    made = Gate()
    before.services.assistant.providers['gate'] = made
    before.services.settings.set('provider', 'gate')
    client = before.client()
    ident = begin(client, made)
    made.pieces.put('The first half ')
    kept = root / 'unfinished' / f'{ident}.json'
    wait_for(kept.exists, 5)
    if clean_end:
        before.app.state.answers.close()
        assert not kept.exists()
    (root / 'interface' / 'index.html').unlink()
    (root / 'interface').rmdir()
    after = Server(root).client()
    chat = read(after, ident)
    assert chat['messages'][-1]['text'] == 'The first half' and chat['messages'][-1]['extra']['broken'] == ENDED
    assert not chat['busy'] and not chat['unanswered'] and not kept.exists()


def test_a_page_gets_only_what_is_new():
    class Answer:
        chat, number, problem, streams, by, steps, text = 'c', 1, '', True, 'x', [], 'नमस्ते 🙂 a'

    told, answer = Told(), Answer()
    first = told.part(answer)
    assert first['at'] == 0 and first['text'] == answer.text and told.part(answer) is None
    answer.text += ' more'
    # The browser counts the face as two letters.
    assert (told.part(answer) or {})['at'] == len('नमस्ते 🙂 a'.encode('utf-16-le')) // 2
    answer.text = 'नमस्ते 🙂 b'
    part = told.part(answer)
    assert part['text'] == 'b'


def test_a_chat_of_somebody_else_cannot_be_stopped(server, owner, gate):  # noqa: F811
    ident = begin(owner, gate)
    other = server.client(server.people.add('Mia', 'a long password', 'personal', Role.DEVELOPER))
    assert other.post(f'/api/chats/{ident}/stop').status_code == 400
    assert read(owner, ident)['busy']
    owner.post(f'/api/chats/{ident}/stop')


def test_suggestions_are_words_and_never_shown_raw():
    text = 'Fine.\n\n```next\n["At 7 PM instead", 5, "", "At 7 PM instead", "' + 'x' * 100 + '"]\n```'
    assert follow_ups(text) == ['At 7 PM instead'] and visible(text) == 'Fine.'
    for n in range(len(text)):
        assert '`' not in visible(text[:n], arriving=True)
    assert follow_ups('```next\nnot json\n```') == [] and follow_ups('none') == []
