"""What of a long chat reaches the model. Whether a model understands it is not measured here, and no model is asked."""

import time
from collections.abc import Mapping

import pytest

from infinexa.ai import planner
from infinexa.ai.planner import LONGEST, OLDER, PINNED_EACH, REMEMBERED, window
from infinexa.ai.providers import Turn
from infinexa.ai.recall import PERHAPS, REPLACED, Line, pick
from infinexa.app.assistant import Assistant
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.conversations import Conversations
from infinexa.persistence.database import Database
from infinexa.persistence.settings import Settings
from long_chats import measure


def talk(n: int) -> str:
    return f'Lamp {n} in corridor {n * 7} flickers, page {n * 13} mentions it. ' + 'Nothing else happened there, as far as anybody could see.'


def chat(messages: int, said: Mapping[int, str | Turn], request: str = 'Go on') -> list[Turn]:
    """A chat of so many messages of the person, some of them given, that ends with the request."""
    turns = []
    for n in range(messages):
        mine = said.get(n, talk(n))
        turns += [mine if isinstance(mine, Turn) else Turn('user', mine), Turn('assistant', f'Changed {n}.')]
    return [*turns, Turn('user', request)]


def older(turns: list[Turn]) -> list[str]:
    """The lines of older messages that are sent."""
    before = window(turns)[0][0].text.split('\n\nThe chat goes on here:')[0]
    return before.split('\n')[1:]


@pytest.mark.parametrize(
    ('messages', 'otherwise', 'unseen', 'share', 'outdated', 'doubted'),
    [
        (100, False, False, 1.0, 0.35, 0.0),
        (200, False, False, 1.0, 0.15, 0.05),
        (500, False, False, 0.95, 0.35, 0.05),
        (1000, False, False, 0.95, 0.15, 0.05),
        # In other words few first messages are sent at all, so a share of outdated ones says nothing there.
        (500, True, False, 0.45, 1.0, 0.05),
        (1000, True, False, 0.45, 1.0, 0.05),
        # Held out: nothing in ai/recall.py was chosen for these.
        (500, False, True, 0.95, 0.25, 0.2),
        (1000, True, True, 0.3, 1.0, 0.2),
    ],
)
def test_what_was_said_once_reaches_the_model(messages, otherwise, unseen, share, outdated, doubted):
    m = measure(messages, chats=2, otherwise=otherwise, unseen=unseen)
    assert m.found >= share * m.asked
    assert m.outdated <= outdated * m.corrected
    assert m.denied == 0
    assert m.doubted <= doubted * m.valid


def test_the_newer_statement_is_sent_and_the_older_one_is_marked():
    said = {5: 'The backup goes to the drive Falcon.', 60: 'Put the backup on the drive Heron instead.'}
    lines = older(chat(200, said, 'Where does the backup go, to which drive?'))
    assert f'- The backup goes to the drive Falcon. {REPLACED}' in lines
    assert '- Put the backup on the drive Heron instead.' in lines


def test_a_chain_of_corrections_leads_to_the_last_one():
    lines = [
        Line('The backup goes to the drive Falcon.'),
        Line('Put the backup on the drive Heron instead.'),
        Line('Put the backup on the drive Osprey instead.'),
    ]
    # The room does not depend on what comes later, so nothing but the group fits.
    sent = list(pick(lines, 'Which drive has the backup?', 400).values())
    assert [REPLACED in line for line in sent] == [True, True, False]


def test_a_correction_among_the_newest_messages_marks_the_older_one():
    lines = older(chat(100, {5: 'The backup goes to the drive Falcon.', 95: 'Put the backup on the drive Heron instead.'}, 'Which drive has the backup?'))
    assert f'- The backup goes to the drive Falcon. {REPLACED}' in lines


def test_a_guess_is_not_said_as_if_it_were_sure():
    lines = [Line('The hall in Ghent opens at 9:00 for members.'), Line('The hall in Ghent opens at 10:30 for members.')]
    assert pick(lines, '', 400)[0].endswith(PERHAPS)


@pytest.mark.parametrize(
    'other',
    [
        'Does the backup go to the drive Heron?',
        'The backup of Lyon goes to the shelf.',
        'The backup also goes to the drive Heron.',
        'The backup goes to the drive Falcon.',
    ],
)
def test_a_question_an_addition_and_a_repetition_replace_nothing(other):
    sent = pick([Line('The backup goes to the drive Falcon.'), Line(other)], 'backup', 400)
    assert sent[0] == '- The backup goes to the drive Falcon.'


BESIDE_EACH_OTHER = [
    ('The report for Berlin goes only to Anna.', 'The report for Munich goes only to Ben.'),
    ('Invoices from Leeds must be approved by Priya.', 'Invoices from York must now be approved by Tomas.'),
    ('Never delete files in the folder Contracts.', 'Only delete files in the folder Temp.'),
    ('Never delete files in the folder Contracts.', 'From now on delete files in the folder Temp.'),
    ('Do not send invoices to Olga.', 'Do not send invoices to Marta from now on.'),
    ('Move the button to the top.', 'Move the button to the top.'),
    ('Delete files in the folder Temp.', 'Never delete files in the folder Contracts from now on.'),
]


@pytest.mark.parametrize(('one', 'other'), BESIDE_EACH_OTHER)
def test_two_rules_that_hold_beside_each_other_get_no_mark(one, other):
    assert list(pick([Line(one), Line(other)], '', 400).values()) == [f'- {one}', f'- {other}']


@pytest.mark.parametrize(
    ('one', 'other'),
    [
        ('The report for Berlin goes to Anna.', 'The report for Munich now goes to Anna.'),
        ('The report for Berlin goes to Anna.', 'The report for Munich goes to Ben instead.'),
        ('The York report goes to Anna.', 'The Leeds report goes to Anna from now on.'),
        ('Never send the report to Olga.', 'Only send the report to Marta instead.'),
    ],
)
def test_a_doubtful_pair_is_never_called_replaced(one, other):
    assert REPLACED not in pick([Line(one), Line(other)], '', 400)[0]


@pytest.mark.parametrize(
    ('polite', 'marks'),
    [
        ('Can you put the backup on the drive Heron instead?', {REPLACED}),
        ('Could you change the backup drive to Heron from now on?', {REPLACED}),
        ('Sorry, would you put the backup on the drive Heron from now on?', {REPLACED, PERHAPS}),
        # These only want to know something.
        ('Can you tell me why the backup goes to the drive Heron instead?', {''}),
        ('Can you put the backup on the drive Heron?', {''}),
    ],
)
def test_a_correction_may_be_a_polite_question(polite, marks):
    said = 'The backup goes to the drive Falcon.'
    assert pick([Line(said), Line(polite)], '', 400)[0].removeprefix(f'- {said}').strip() in marks


def test_the_present_request_ends_no_rule():
    lines = older(chat(100, {5: 'Send the report for Berlin to Anna.'}, 'Send the report for Berlin to Ben instead of the lamp'))
    assert '- Send the report for Berlin to Anna.' in lines


def test_a_changed_message_does_not_come_back(tmp_path):
    database = Database(tmp_path / 'studio.db')
    store = Conversations(database)
    ident = store.create()
    for turn in chat(40, {})[:-1]:
        store.add(ident, turn.role, turn.text)
    wrong = store.add(ident, 'user', 'The backup goes to the drive Falcon.')
    store.add(ident, 'assistant', 'Falcon it is.')
    # Only the store is used here, as in Assistant.edit().
    editor = Assistant.__new__(Assistant)
    editor._conversations = store
    editor.edit(ident, wrong, 'The backup goes to the drive Heron.')
    for n in range(40):
        store.add(ident, 'assistant', 'Done.')
        store.add(ident, 'user', talk(100 + n))
    store.add(ident, 'assistant', 'Done.')
    store.add(ident, 'user', 'Which drive has the backup? What did you say about it?')
    text = '\n'.join(t.text for t in window([Turn(m.role, m.text) for m in store.messages(ident)])[0])
    assert 'Heron' in text
    assert 'Falcon' not in text


def test_nothing_is_remembered_between_two_calls():
    said = chat(100, {5: 'The backup goes to the drive Falcon.'}, 'Which drive has the backup?')
    assert any('Falcon' in line for line in older(said))
    assert not any('Falcon' in line for line in older([t for t in said if 'Falcon' not in t.text]))


@pytest.mark.parametrize(
    'secret', ['password: Winter-77-Elk', 'Password:\nWinter-77-Elk', 'Use the key sk-Winter-77-Elk', 'https://me:Winter-77-Elk@example.org/x']
)
@pytest.mark.parametrize('pinned', [False, True])
def test_a_password_in_an_older_message_is_not_sent_again(secret, pinned):
    turns = chat(60, {5: Turn('user', f'The shop needs this for the login. {secret}', pinned)}, 'What does the shop need for the login?')
    text = '\n'.join(older(turns))
    assert 'The shop needs this' in text
    assert 'Winter-77-Elk' not in text


@pytest.mark.parametrize('pinned', [False, True])
@pytest.mark.parametrize(
    'text',
    [
        'Set a new password:\n\nAlways send the reports to Marta and never to Olga.',
        'Password:\nWinter-77-Elk\nAlways send the reports to Marta and never to Olga.',
        'Password:\n\nWinter-77-Elk\n\nAlways send the reports to Marta and never to Olga.',
        'Password:\n\nwinter elk seven green lamp\nAlways send the reports to Marta and never to Olga.',
        'Password\n:\nWinter-77-Elk\nAlways send the reports to Marta and never to Olga.',
    ],
)
def test_a_password_below_its_name_does_not_hide_the_rule_after_it(text, pinned):
    [line] = [line for line in older(chat(60, {5: Turn('user', text, pinned=pinned)}, 'Who gets the reports?')) if 'assword' in line]
    assert 'Always send the reports to Marta and never to Olga.' in line
    assert 'elk' not in line.casefold()


def test_older_answers_are_sent_only_when_somebody_asks_for_them():
    turns = chat(100, {})
    turns[7] = Turn('assistant', 'I suggest a walnut desk. password: Winter-77-Elk\n```automation\n{"name": "Secret plan"}\n```')
    assert not any('walnut' in line for line in older([*turns[:-1], Turn('user', 'A walnut desk is fine')]))
    lines = older([*turns[:-1], Turn('user', 'Which desk did you suggest?')])
    # Never as if the person had said it.
    assert [line for line in lines if 'walnut' in line] == ['- You answered: I suggest a walnut desk. [hidden]']


def test_a_pinned_message_is_always_sent_and_may_be_longer():
    long = 'Zebra crossing. ' + 'stripe ' * 100 + 'end of the stripes'
    assert 400 < len(long) < PINNED_EACH
    lines = older(chat(500, {200: Turn('user', long, pinned=True)}, 'Which lamp flickers in corridor 700?'))
    assert f'- {long}' in lines


def test_many_pinned_messages_leave_room_for_what_is_asked():
    said = {n: Turn('user', f'Pin {n}. ' + 'x' * 900, pinned=True) for n in range(20, 40)}
    lines = older(chat(300, {**said, 100: 'The backup goes to the drive Falcon.'}, 'Which drive has the backup?'))
    assert '- The backup goes to the drive Falcon.' in lines
    # The newest pinned ones come first.
    assert any(line.startswith('- Pin 39.') for line in lines)
    assert sum(len(line) + 1 for line in lines) <= OLDER


@pytest.mark.parametrize('request_', ['Go on', 'Which lamp flickers?', 'x' * 2 * LONGEST, '???', 'What did you say about the lamp?'])
def test_order_and_limit_are_kept(request_):
    turns = chat(400, {n: 'Always lock door number ' + str(n) for n in range(3, 400, 9)}, request_)
    sent, earlier = window(turns)
    lines = older(turns)
    assert sum(len(line) + 1 for line in lines) <= OLDER
    mine = [line.removeprefix('- ').removesuffix(REPLACED).removesuffix(PERHAPS).strip() for line in lines if not line.startswith('- You answered: ')]
    assert earlier == len(mine)
    places = [next(n for n, t in enumerate(turns) if t.text == line) for line in mine]
    assert places == sorted(places)
    assert places[0] == 0
    assert len(sent) <= REMEMBERED
    assert sent[1:] == turns[len(turns) - len(sent) + 1 :]


def test_a_long_chat_does_not_make_anybody_wait():
    turns = chat(1000, {}, 'Which lamp flickers in corridor 700?')
    begun = time.perf_counter()
    window(turns)
    # Generous, because other tests run at the same time. tests/long_chats.py measures it.
    assert time.perf_counter() - begun < 1


def test_what_a_person_pins_stays_pinned_also_when_it_is_edited(tmp_path):
    database = Database(tmp_path / 'data.sqlite')
    store = Conversations(database)
    one, other = store.create(), store.create()
    said = store.add(one, 'user', 'Reports go to North')
    answered = store.add(one, 'assistant', 'Good.')
    store.pin(one, said, True)
    assert [bool(m.extra.get('pinned')) for m in store.messages(one)] == [True, False]
    for place, message in ((other, said), (one, answered), (one, 999)):
        with pytest.raises(ValueError, match='not there any more'):
            store.pin(place, message, True)
    Assistant(store, Settings(database), MemoryVault()).edit(one, said, 'Reports go to South')
    assert [(m.text, m.extra.get('pinned')) for m in store.messages(one)] == [('Reports go to South', True)]


def test_nothing_is_kept_in_mind_that_would_not_arrive_whole(tmp_path):
    from infinexa.app.services import Services
    from infinexa.kernel.vault import MemoryVault

    assistant = Services(tmp_path, MemoryVault()).assistant
    talk = assistant._conversations.create('x', 'owner')
    with pytest.raises(ValueError, match='letters of a message'):
        assistant.pin(talk, assistant.say(talk, 'a' * 1_001), True)
    some = [assistant.say(talk, f'{n} ' + 'word ' * 198) for n in range(6)]
    for message in some[:5]:
        assistant.pin(talk, message, True)
    with pytest.raises(ValueError, match='Too much'):
        assistant.pin(talk, some[5], True)
    assistant.pin(talk, some[0], False)
    assistant.pin(talk, some[5], True)
    with pytest.raises(ValueError, match='not there any more'):
        assistant.pin(talk, 10**30, True)


@pytest.mark.parametrize(
    'lines',
    [
        ['password:', '', 'Please keep this one to yourself.', 'Tr0ub4dor&3'],
        ['password:', '', 'Please keep this one to yourself.', '', 'Tr0ub4dor&3'],
        ['password:', '-----', '', 'Tr0ub4dor&3'],
        ['password:', '', '12 345 678 90 eleven.'],
    ],
)
def test_a_password_after_something_else_below_its_name_is_hidden(lines):
    sent = planner._in_one_line('\n'.join(lines))
    assert 'Tr0ub4dor' not in sent
    assert '345' not in sent
    assert '[hidden]' in sent


def test_words_said_when_a_draft_was_made_are_gone_with_the_message(tmp_path):
    from infinexa.app.services import Services
    from infinexa.domain.workflow import Workflow
    from infinexa.kernel.vault import MemoryVault

    assistant = Services(tmp_path, MemoryVault()).assistant
    talk = assistant._conversations.create('x', 'owner')
    first = assistant.say(talk, 'Back up "C:\\GrimlockOld"')
    assistant._conversations.add(talk, 'assistant', 'Here it is.', {'draft': True})
    assistant._conversations.set_draft(
        talk,
        {
            'workflow': Workflow.model_validate(
                {'name': 'GrimlockOld', 'steps': [{'id': 'a', 'capability': 'notify.show', 'title': 'x', 'params': {'text': 'x'}}]}
            ).model_dump(mode='json'),
            'ident': '',
        },
    )
    assistant.edit(talk, first, 'Never mind.')
    assert assistant.draft(talk) is None
