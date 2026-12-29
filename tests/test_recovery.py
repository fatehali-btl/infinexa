"""Going on with a run after its app was corrected. Mail, tickets and the other service are simulated: each effect is counted, and none may happen twice."""

import threading

import pytest

from helpers import approved, finished, wait_for
from infinexa.agent import operations
from infinexa.domain.capabilities import CATALOGUE, Capability, Output, Param, Risk
from infinexa.domain.workflow import FileTrigger, Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.kernel.status import Status
from infinexa.persistence.recovery import Fate
from infinexa.persistence.runs import RunState


@pytest.fixture
def sent(monkeypatch):
    """A service that takes mail, tickets and requests. It refuses whatever is addressed to “wrong”."""
    got: list[str] = []

    def send(task, action, preview):
        if action['to'].startswith('wrong'):
            raise RuntimeError('The service does not know this address.')
        got.append(f'{action["to"]}: {action["text"]}')
        task.data = {'number': str(len(got))}

    for kind in ('mail', 'ticket', 'request'):
        texts = Param('to', 'To', 'text', required=True), Param('text', 'Text', 'text', required=True)
        made = Capability(f'sim.{kind}', f'Send {kind}', 'mail', 'Test', '', '', Risk.EXTERNAL, texts, outputs=(Output('number', 'Number'),))
        monkeypatch.setitem(CATALOGUE, made.id, made)
        monkeypatch.setitem(operations.OPERATIONS, made.id, send)
    return got


@pytest.fixture
def engine(executor):
    return LocalEngine(executor)


def send(ident: str, to: str = 'team', text: str = 'Hello', kind: str = 'mail', **more) -> Step:
    return Step(id=ident, capability=f'sim.{kind}', params={'to': to, 'text': text}, **more)


def rows(folder, ident='find', pattern='*.csv', **more) -> Step:
    return Step(id=ident, capability='files.find', params={'folder': str(folder), 'pattern': pattern}, **more)


def ticket(to='[[row.name]]', text='New', over='find', ident='ticket', **more) -> Step:
    return send(ident, to, text, 'ticket', after=(over,), over=over, most=10, **more)


@pytest.fixture
def folder(tmp_path):
    made = tmp_path / 'in'
    made.mkdir()
    for name in ('a', 'b', 'wrong'):
        (made / f'{name}.csv').write_text('x', encoding='utf-8')
    return made


class App:
    """One app, its runs, and what is planned for the last one."""

    def __init__(self, executor, engine, *steps, **more):
        self.executor, self.engine, self.runs = executor, engine, []
        self.saved = approved(executor, Workflow(name='App', steps=steps, **more))
        self.go()

    def go(self, retry: str = '', wait: bool = True, files=()) -> RunState | None:
        self.runs.append(self.engine.start(self.saved, 'test', f'{self.saved.id}{len(self.runs)}', list(files), retry))
        return finished(self.executor, self.last).state if wait else None

    @property
    def last(self) -> str:
        return self.runs[-1]

    def corrected(self, *steps, **more) -> 'App':
        self.saved = approved(self.executor, Workflow(name='App', steps=steps, **more), self.saved.id)
        return self

    @property
    def plan(self):
        return self.executor.recovery.plan(self.executor.runs.get(self.last), self.saved)

    @property
    def fates(self) -> dict[str, Fate]:
        return {i.step: i.fate for i in self.plan.items}

    def on(self) -> RunState | None:
        assert self.plan.possible, self.plan.reasons
        return self.go(self.last)

    def refused(self, words: str) -> None:
        """The plan says why, and the engine keeps to it whoever asks."""
        assert words in ' '.join(self.plan.reasons)
        with pytest.raises(ValueError, match='cannot go on safely'):
            self.engine.start(self.saved, 'test', 'refused', [], self.last)


def test_a_corrected_step_is_done_and_the_mail_before_it_is_not_sent_again(executor, engine, sent):
    app = App(executor, engine, send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',)), send('call', kind='request', after=('ticket',)))
    assert sent == ['team: Hello']
    app.corrected(send('mail'), send('ticket', 'right', 'See mail [[mail.number]]', 'ticket', after=('mail',)), send('call', kind='request', after=('ticket',)))
    assert app.fates == {'mail': Fate.KEEP, 'ticket': Fate.RUN, 'call': Fate.RUN}
    assert app.on() is RunState.COMPLETED
    assert sent == ['team: Hello', 'right: See mail 1', 'team: Hello'], 'the kept result can be used, and nothing is sent twice'
    assert executor.runs.step(app.last, 'mail').detail.startswith('Done in the earlier run.')


def test_more_time_or_another_name_keeps_everything(executor, engine, sent):
    app = App(executor, engine, send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',)))
    app.corrected(send('mail', title='Tell them', timeout=900), send('ticket', 'right', kind='ticket', after=('mail',)))
    assert app.fates['mail'] is Fate.KEEP


@pytest.mark.parametrize('changed', [{'text': 'Another text'}, {'to': 'others'}])
def test_an_effect_that_was_changed_is_never_repeated(executor, engine, sent, changed):
    app = App(executor, engine, send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',)))
    app.corrected(send('mail', **changed), send('ticket', 'right', kind='ticket', after=('mail',)))
    app.refused('took effect with the earlier settings')
    assert sent == ['team: Hello']
    assert executor.recovery.effects(executor.runs.get(app.last)) == ['Send mail']


def test_what_only_reads_is_done_again_and_what_was_built_on_it_stops_that(executor, engine, sent, folder):
    bad = send('call', 'wrong', kind='request', after=('find',))
    app = App(executor, engine, rows(folder), bad)
    app.corrected(rows(folder, pattern='a*'), send('call', 'right', '[[find.files]]', 'request', after=('find',)))
    assert app.fates == {'find': Fate.AGAIN, 'call': Fate.RUN}
    assert app.on() is RunState.COMPLETED
    assert sent == ['right: 1']
    app = App(executor, engine, rows(folder), send('mail', after=('find',)), send('call', 'wrong', kind='request', after=('mail',)))
    app.corrected(rows(folder, pattern='a*'), send('mail', after=('find',)), send('call', kind='request', after=('mail',)))
    app.refused('has to be done again')


def test_a_new_step_before_an_effect_stops_and_after_it_does_not(executor, engine, sent):
    mail, bad = send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',))
    app = App(executor, engine, mail, bad)
    good = send('ticket', 'right', kind='ticket', after=('mail', 'first'))
    app.corrected(mail, send('first', 'new', kind='request', after=('mail',)), good)
    assert app.on() is RunState.COMPLETED
    assert sent == ['team: Hello', 'new: Hello', 'right: Hello']
    app = App(executor, engine, mail, bad)
    app.corrected(send('first', kind='request'), send('mail', after=('first',)), send('ticket', 'right', kind='ticket', after=('mail',)))
    app.refused('which is new')


# Rows.


def test_rows_that_worked_stay_and_the_others_use_the_changed_settings(executor, engine, sent, folder):
    app = App(executor, engine, rows(folder), ticket(), on_failure='continue')
    assert sent == ['a.csv: New', 'b.csv: New']
    app.corrected(rows(folder), ticket('to [[row.name]]', 'Corrected'), on_failure='continue')
    item = app.plan.items[1]
    assert (item.fate, item.kept) == (Fate.REST, 2)
    assert app.on() is RunState.COMPLETED
    assert sent == ['a.csv: New', 'b.csv: New', 'to wrong.csv: Corrected']


def test_other_rows_than_before_stop_when_some_took_effect(executor, engine, sent, folder):
    app = App(executor, engine, rows(folder), ticket(), on_failure='continue')
    app.corrected(rows(folder, pattern='*.*'), ticket('to [[row.name]]'), on_failure='continue')
    app.refused('took effect already and follows')
    assert len(sent) == 2


def test_the_rows_of_a_kept_step_are_there_for_the_next(executor, engine, sent, folder):
    (folder / 'wrong.csv').unlink()
    app = App(executor, engine, rows(folder), ticket(), ticket('wrong', '[[row.number]]', 'ticket', 'mail'))
    app.corrected(rows(folder), ticket(), ticket('[[row.name]]', 'Ticket [[row.number]]', 'ticket', 'mail'))
    assert app.fates == {'find': Fate.KEEP, 'ticket': Fate.KEEP, 'mail': Fate.RUN}
    assert app.on() is RunState.COMPLETED
    assert sent == ['a.csv: New', 'b.csv: New', 'a.csv: Ticket 1', 'b.csv: Ticket 2']


def test_rows_are_remembered_when_an_attempt_did_not_reach_them(executor, engine, sent, folder):
    app = App(executor, engine, rows(folder), ticket(), on_failure='continue')
    executor.settings.set('paused', True)
    app.corrected(rows(folder), ticket('to [[row.name]]'), on_failure='continue')
    app.on()
    executor.settings.set('paused', False)
    app.corrected(rows(folder), ticket('at [[row.name]]'), on_failure='continue')
    assert app.on() is RunState.COMPLETED
    assert sent == ['a.csv: New', 'b.csv: New', 'at wrong.csv: New']


def test_a_table_that_lost_a_row_does_not_send_the_next_one_twice(executor, engine, sent):
    """Steps made for the rows of a table are numbered. Without the first row, the second has its number."""
    app = App(executor, engine, send('mail_1', 'wrong'), send('mail_2', 'anna'), send('mail_3', 'wrong too'), on_failure='continue')
    app.corrected(send('mail_1', 'anna'), send('mail_2', 'ben'), on_failure='continue')
    assert app.fates == {'mail_1': Fate.KEEP, 'mail_2': Fate.NEW}
    assert app.on() is RunState.COMPLETED
    assert sent == ['anna: Hello', 'ben: Hello']


def test_an_effect_that_was_replaced_is_not_done_in_another_way(executor, engine, sent):
    app = App(executor, engine, send('mail'), send('call', 'wrong', kind='request', after=('mail',)))
    app.corrected(send('ticket', kind='ticket'), send('call', kind='request', after=('ticket',)))
    app.refused('is not in the app any more')
    app.corrected(send('call', 'right', kind='request'))
    assert app.plan.notes == ('“Send mail” took effect and is not in the app any more. What it did stays.',)
    assert app.on() is RunState.COMPLETED
    assert sent == ['team: Hello', 'right: Hello']


# Files.


def test_copies_are_not_made_twice(executor, engine, sent, folder, tmp_path):
    to = tmp_path / 'out'
    to.mkdir()
    copy = Step(id='copy', capability='files.copy', params={'folder': str(to)}, after=('find',), files_from='find')
    app = App(executor, engine, rows(folder), copy, send('mail', 'wrong', after=('copy',)))
    assert executor.runs.step(app.last, 'copy').state is Status.COMPLETED, executor.runs.step(app.last, 'copy').detail
    made = sorted(p.name for p in to.rglob('*.csv'))
    assert made == ['a.csv', 'b.csv', 'wrong.csv']
    (to / 'a.csv').unlink()
    made.remove('a.csv')
    app.corrected(rows(folder), copy, send('mail', after=('copy',)))
    assert app.on() is RunState.COMPLETED
    assert sorted(p.name for p in to.rglob('*.csv')) == made, 'a copy that somebody took away since is not made again'


def test_the_files_that_started_it_are_only_used_by_the_same_start(executor, engine, sent, folder, tmp_path):
    def step(to):
        return send('mail', to, over='trigger', most=5)

    start = FileTrigger(folder=str(folder), pattern='*.csv')
    app = App(executor, engine, step('wrong [[row.name]]'), trigger=start)
    app.go(files=[str(folder / 'a.csv')])
    app.corrected(step('[[row.name]]'), trigger=FileTrigger(folder=str(tmp_path), pattern='*.csv'))
    app.refused('What starts the app was changed')
    app.corrected(step('[[row.name]]'), trigger=start)
    engine.start(app.saved, 'test', 'on', [str(folder / 'a.csv')], app.last)
    wait_for(lambda: sent, what='the mail')
    assert sent == ['a.csv: Hello']


# An app inside another one.


def inner_and_outer(executor, engine):
    inner = approved(executor, Workflow(name='Inner', steps=(send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',)))))
    do = Step(id='do', capability='app.run', params={'app': inner.id}, after=('first',))
    return inner, do, App(executor, engine, send('first', 'boss'), do)


def test_a_corrected_app_inside_goes_on_and_does_not_begin_again(executor, engine, sent):
    inner, do, app = inner_and_outer(executor, engine)
    good = Workflow(name='Inner', steps=(send('mail'), send('ticket', 'right', kind='ticket', after=('mail',))))
    approved(executor, good, inner.id)
    app.corrected(send('first', 'boss'), do)
    assert app.fates == {'first': Fate.KEEP, 'do': Fate.REST}
    assert app.on() is RunState.COMPLETED, executor.runs.step(app.last, 'do').detail
    assert sent == ['boss: Hello', 'team: Hello', 'right: Hello']


def test_what_took_effect_inside_stops_the_outer_app_too(executor, engine, sent):
    inner, do, app = inner_and_outer(executor, engine)
    other = Workflow(name='Inner', steps=(send('mail', text='Other'), send('ticket', 'right', kind='ticket', after=('mail',))))
    approved(executor, other, inner.id)
    app.corrected(send('first', 'boss'), do)
    app.refused('took effect with the earlier settings')
    assert len(sent) == 2


# Questions, unknown results, approval.


def answer(executor, run: str, yes: str = 'yes') -> str:
    step, text = wait_for(lambda: executor._database.read('select step,text from decisions where run=? and answer is null', run), 15, 'a question')[0]
    with executor._database.write() as c:
        c.execute('update decisions set answer=? where run=? and step=?', (yes, run, step))
    return text


def test_a_yes_counts_only_for_what_was_shown(executor, engine, sent, folder):
    """Two tickets exist. Only the one that is left is asked for again, because it would be another one now."""
    ask = Step(id='ask', capability='person.approve', params={'text': 'Send [[row.name]]?'}, after=('find',), over='find', most=9)
    app = App.__new__(App)
    app.executor, app.engine, app.runs = executor, engine, []
    app.saved = approved(executor, Workflow(name='App', steps=(rows(folder), ask, ticket(over='ask')), on_failure='continue'))
    app.go(wait=False)
    for _ in range(3):
        answer(executor, app.last)
    finished(executor, app.last)
    assert sent == ['a.csv: New', 'b.csv: New']
    app.corrected(rows(folder), ask, ticket('to [[row.name]]', over='ask'), on_failure='continue')
    assert app.fates == {'find': Fate.KEEP, 'ask': Fate.REST, 'ticket': Fate.REST}
    app.go(app.last, wait=False)
    assert 'wrong.csv' in answer(executor, app.last)
    assert finished(executor, app.last).state is RunState.COMPLETED
    assert sent == ['a.csv: New', 'b.csv: New', 'to wrong.csv: New']


def test_the_same_app_does_not_ask_again(executor, engine, sent):
    ask = Step(id='ask', capability='person.approve', params={'text': 'Send?'})
    app = App.__new__(App)
    app.executor, app.engine, app.runs = executor, engine, []
    app.saved = approved(executor, Workflow(name='App', steps=(ask, send('mail', 'wrong', after=('ask',)))))
    app.go(wait=False)
    answer(executor, app.last)
    finished(executor, app.last)
    assert app.fates == {'ask': Fate.KEEP, 'mail': Fate.RUN}
    app.corrected(ask, send('mail', 'right', after=('ask',)))
    assert app.fates == {'ask': Fate.AGAIN, 'mail': Fate.RUN}
    app.go(app.last, wait=False)
    answer(executor, app.last, 'no')
    finished(executor, app.last)
    assert sent == []


def test_an_unknown_result_has_to_be_settled_first(executor, engine, sent):
    app = App(executor, engine, send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',)))
    with executor._database.write() as c:
        c.execute("update run_steps set state='Unknown' where run=? and step='ticket'", (app.last,))
        c.execute("update runs set state='Unknown' where id=?", (app.last,))
    app.corrected(send('mail'), send('ticket', 'right', kind='ticket', after=('mail',)))
    app.refused('Nobody knows yet')
    assert executor.recovery.effects(executor.runs.get(app.last)) == ['Send mail', 'Send ticket: nobody knows yet whether it took effect']
    executor.runs.settle(app.last, 'ticket', True, 'You')
    app.refused('took effect with the earlier settings')


def test_a_change_without_approval_does_not_go_on(executor, engine, sent):
    app = App(executor, engine, send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',)))
    changed = Workflow(name='App', steps=(send('mail'), send('ticket', 'right', kind='ticket', after=('mail',))))
    saved = executor.workflows.save(changed, app.saved.id)
    with pytest.raises(Exception, match='approv'):
        engine.start(saved, 'test', 'x', [], app.last)
    assert len(sent) == 1


def test_a_run_goes_on_once(executor, engine, sent):
    """Two clicks, or a click on the older run: what the later one did would happen twice."""
    app = App(executor, engine, send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',)))
    app.corrected(send('mail'), send('ticket', 'right', kind='ticket', after=('mail',)))
    first, said = app.last, []

    def click(key):
        try:
            engine.start(app.saved, 'test', key, [], first)
        except ValueError as error:
            said.append(str(error))

    clicks = [threading.Thread(target=click, args=(str(n),)) for n in range(4)]
    for c in clicks:
        c.start()
    for c in clicks:
        c.join()
    wait_for(lambda: not executor.runs.open(), what='the end')
    assert len(said) == 3
    assert sent == ['team: Hello', 'right: Hello']
    app.refused('A later run went on')


def test_another_content_behind_the_same_settings_is_another_step(executor, engine, sent, tmp_path):
    """The settings are the same, and the folder they name is another place now."""
    app = App(executor, engine, send('mail'), send('ticket', 'wrong', kind='ticket', after=('mail',)))
    with executor._database.write() as c:
        c.execute("update approvals set bindings=json_set(bindings, '$.mail.folder', 'elsewhere')")
    app.saved = approved(executor, app.saved.workflow, app.saved.id)
    app.refused('took effect with the earlier settings')
