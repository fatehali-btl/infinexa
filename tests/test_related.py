"""Related chats: found by their words alone, and never a chat that the person may not see."""

import pytest

from infinexa.domain.related import ranked, words
from infinexa.domain.roles import Role
from test_server import Server


@pytest.fixture
def server(root) -> Server:
    return Server(root)


@pytest.fixture
def owner(server):
    return server.client()


def _person(server, role: Role):
    ident = server.people.add('Ria', 'a long password', 'personal', role)
    return ident, server.client(ident)


def chat(server, client, *asked: str, project: str = '') -> str:
    ident = client.post(f'/api/chats?project={project}' if project else '/api/chats').json()['id']
    for text in asked:
        server.services.assistant.say(ident, text)
    return ident


def related(client, ident: str) -> list[str]:
    answer = client.get(f'/api/chats/{ident}/related')
    assert answer.status_code == 200, answer.text
    return [c['id'] for c in answer.json()]


def test_a_chat_is_related_by_its_words_and_the_most_shared_come_first(server, owner):
    ours = chat(server, owner, 'Send the shop invoices every Friday')
    fewer = chat(server, owner, 'Shop invoices are due in 14 days')
    more = chat(server, owner, 'Invoices for the shop, the shop invoices')
    one = chat(server, owner, 'Friday report')
    chat(server, owner, 'Holiday photos from Goa')
    assert related(owner, ours) == [more, fewer, one], 'shared words decide, and a chat without one is not listed'
    assert ours not in related(owner, ours)


def test_nothing_of_another_person_is_related_to_my_chat(server, owner):
    ours = chat(server, owner, 'Shop invoices')
    _, ria = _person(server, Role.DEVELOPER)
    theirs = chat(server, ria, 'Shop invoices too')
    assert related(owner, ours) == [], 'a chat of somebody else is never named'
    assert related(ria, theirs) == [], 'and my chat is not named to them'


def test_a_chat_in_a_private_project_is_related_only_while_the_person_may_see_it(server, owner):
    hidden = owner.post('/api/projects', json={'name': 'Hidden', 'private': True}).json()['id']
    ria_id, ria = _person(server, Role.DEVELOPER)
    with server.services.database.write() as c:
        c.execute('insert into project_members values(?,?,?)', (hidden, ria_id, Role.DEVELOPER))
    inside = chat(server, ria, 'Shop invoices in the project', project=hidden)
    outside = chat(server, ria, 'Shop invoices at home')
    assert related(ria, outside) == [inside]
    with server.services.database.write() as c:
        c.execute('delete from project_members where project=? and user=?', (hidden, ria_id))
    assert related(ria, outside) == [], 'a project the person may no longer see is not named'
    assert ria.get(f'/api/chats/{inside}/related').status_code == 400


def test_a_chat_is_not_related_by_the_words_the_program_writes(server, owner):
    # The title of a change and the first message of a correction are the program's own words, never a shared topic.
    backup = words(['Change Backup photos'])
    assert ranked(backup, [('check', words(['Change Check website']))], 5) == []
    correct = 'Something did not work in this run of Sort invoices. Propose a correction of the app.'
    assert ranked(words([correct]), [('other', words(['Something did not work in this run of Backup photos. Propose a correction of the app.']))], 5) == []
    assert ranked(words(['Change Backup photos']), [('shop', words(['Backup the shop photos']))], 5) == ['shop']


def test_an_empty_new_chat_is_related_to_nothing(server, owner):
    empty = chat(server, owner)
    other = chat(server, owner, 'Make a new report of sales')
    assert words(['New chat']) == frozenset()
    assert related(owner, empty) == [], 'the title New chat says nothing'
    assert related(owner, other) == []


def test_the_matching_uses_no_word_that_says_nothing(server):
    assert ranked(frozenset({'a'}), [('x', frozenset({'a'})), ('y', frozenset())], 5) == ['x']
    assert ranked(frozenset({'a'}), [('x', frozenset({'b'}))], 5) == []
    assert words(['Please show the shop and the invoices']) == frozenset({'shop', 'invoices'}), 'common words are dropped'


def test_a_hindi_sentence_ends_with_its_word_not_with_the_full_stop():
    assert words(['भेजो।']) == frozenset({'भेजो'})
    assert words(['भेजो।']) == words(['भेजो']), 'a danda does not change the word'
