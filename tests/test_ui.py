"""The real window without a screen. Only the background process and the secret store are replaced."""

import gc
import time

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel, QLineEdit

from helpers import approved, finished, repository, wait_for
from infinexa.agent.executor import Executor
from infinexa.ai.providers import Billing, Ready
from infinexa.app.services import Services
from infinexa.domain.workflow import FileTrigger, ScheduleTrigger, Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.kernel import desktop
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.runs import RunState
from infinexa.ui.pages import builder as builder_module
from infinexa.ui.toolkit import widgets
from infinexa.ui.toolkit.design import apply_theme
from infinexa.ui.window import PAGES, Window


class InProcess:
    """The agent without its process: the same engine, called directly."""

    def __init__(self, services):
        self.executor = Executor(services.database, services.vault)
        self.engine, self.services, self.calls = LocalEngine(self.executor), services, []

    def start(self, ident, retry='', plan=''):
        return self.engine.start(self.services.workflows.get(ident), 'Started by you', f'manual:{time.time_ns()}', [])

    def state(self):
        return {'version': '0.1.0'}

    def pause(self, on):
        self.services.settings.set('paused', on)

    def stop_all(self):
        self.executor.cancel()
        self.pause(True)

    def check_n8n(self):
        return False, 'n8n does not answer.'

    def __getattr__(self, name):
        return lambda *a: self.calls.append((name, a))


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, root, monkeypatch):
    shown = []
    monkeypatch.setattr(widgets, 'warn', shown.append)
    monkeypatch.setattr(desktop, 'opens_at_sign_in', lambda: False)
    apply_theme('Light')
    services = Services(root, MemoryVault())
    services.agent = InProcess(services)
    made = Window(services)
    made.warned = shown
    made.show()
    yield made
    made._timer.stop()
    for page in made.pages.values():
        if hasattr(page, '_history'):
            page._history = None
    made.close()
    made.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    # Python tidies up at any moment, so a window has to survive it. A widget that belongs to nobody would crash here.
    del made
    gc.collect()


def press(within, name):
    """Press the one visible button with this name, as a user would."""
    settle()
    found = [b for b in within.findChildren(QAbstractButton) if name in (b.accessibleName(), b.text()) and b.isVisible()]
    assert len(found) == 1, f'{name}: {len(found)} buttons'
    assert found[0].isEnabled(), name
    QTest.mouseClick(found[0], Qt.MouseButton.LeftButton)


def until(condition, seconds=20):
    def look():
        QApplication.processEvents()
        return condition()

    return wait_for(look, seconds)


def settle():
    # Qt shows widgets that were added to a page in a second round.
    for _ in range(3):
        QApplication.processEvents()


def words(widget):
    settle()
    return '\n'.join(x.text() for x in widget.findChildren(QLabel) if x.isVisible())


def backup(tmp_path, **more):
    for name in ('source', 'copies'):
        (tmp_path / name).mkdir(exist_ok=True)
    (tmp_path / 'source' / 'a.txt').write_text('a', encoding='utf-8')
    params = {'folder': str(tmp_path / 'source'), 'destination': str(tmp_path / 'copies'), 'keep': 3}
    return Workflow(name='Backup', steps=(Step(id='back_up', capability='files.backup', params=params),), **more)


def test_every_page_opens_in_both_themes_and_names_its_controls(window, app):
    for mode in ('Light', 'Dark'):
        apply_theme(mode)
        for name, title, _ in PAGES:
            window.go(name)
            app.processEvents()
            assert window.current == name
            for control in window.pages[name].findChildren(QAbstractButton) + window.pages[name].findChildren(QLineEdit):
                if control.isVisible() and control.objectName() != 'qt_spinbox_lineedit':
                    assert control.accessibleName() or control.text() or control.parent().accessibleName(), (title, control)
    assert not window.warned


def test_from_words_to_a_result(window, tmp_path):
    """Request, question, form, review, preview, approval, run and result, with the built-in guide."""
    draft = backup(tmp_path)
    source, copies = draft.steps[0].params['folder'], draft.steps[0].params['destination']
    home = window.go('home') or window.pages['home']
    home.entry.setPlainText(f'Back up "{source}" every day at 8 PM')
    QTest.keyClick(home.entry, Qt.Key.Key_Return)
    chat = window.pages['chat']
    until(lambda: not chat._replies and 'please complete' in words(chat))
    from infinexa.ui.pages.chat import DraftCard

    (card,) = chat.findChildren(DraftCard)
    (form,) = card.forms.values()
    assert list(form.params) == ['destination'], 'only the open question is asked'
    press(card, 'Apply')
    assert card.said.isVisible()
    form.set_value('destination', copies)
    press(card, 'Apply')
    until(lambda: any(b.text() == 'Review and approve' and b.isVisible() for b in chat.findChildren(QAbstractButton)))
    press(chat, 'Review and approve')
    review = window.pages['review']
    assert source in words(review)
    assert 'Every day at 20:00' in words(review)
    assert 'Can delete' in words(review)
    press(review, 'Preview without effect')
    until(lambda: 'Everything would work.' in words(review))
    assert not list((tmp_path / 'copies').iterdir())
    press(review, 'Approve')
    until(lambda: window.current == 'automations')
    press(window.pages['automations'], 'Run Daily backup now')
    until(lambda: window.current == 'run')
    page = window.pages['run']
    until(lambda: page.refresh() or 'Completed' in words(page))
    assert len(list((tmp_path / 'copies').rglob('a.txt'))) == 1
    assert not window.warned


def test_two_conversations_are_kept_apart_and_an_answer_goes_on_in_the_background(window):
    window.go('chat', new=True, text='Find large files')
    chat = window.pages['chat']
    first = chat.talk
    window.go('chat', new=True)
    chat.entry.setPlainText('unsent')
    window.go('chat', talk=first)
    assert chat.entry.toPlainText() == ''
    until(lambda: not chat._replies)
    assert [m.role for m in window.services.conversations.messages(first)] == ['user', 'assistant']
    window.go('chat', new=True)
    assert chat.entry.toPlainText() == 'unsent'
    chat.rename(first, 'Sizes')
    chat.search.setText('sizes')
    assert [chat.list.item(n).text() for n in range(chat.list.count())] == ['Sizes']
    chat.delete(first)
    assert chat.list.count() == 0


def test_paid_use_is_asked_for_in_the_conversation(window):
    services = window.services

    class Paid:
        name, title, billing, key_name = 'anthropic', 'Claude API', Billing.PAID, ''
        asked = 0

        def ready(self):
            return Ready(True, 'Ready')

        def stream(self, *a, **k):
            Paid.asked += 1
            yield 'Hello'

    services.assistant.providers['anthropic'] = Paid()
    services.assistant.choose('anthropic')
    window.go('chat', new=True, text='Hello')
    chat = window.pages['chat']
    until(lambda: 'costs money' in words(chat))
    assert Paid.asked == 0


def test_a_secret_is_not_kept(window):
    window.go('chat', new=True, text='My password=Sup3rSecretValue99 please back up')
    until(lambda: not window.pages['chat']._replies)
    said = window.services.conversations.messages(window.pages['chat'].talk)[0].text
    assert 'Sup3rSecretValue99' not in said


def test_the_list_and_the_diagram_edit_one_workflow(window, tmp_path, monkeypatch):
    window.go('builder', template='backup')
    page = window.pages['builder']
    source = str(backup(tmp_path).steps[0].params['folder'])
    from infinexa.ui.forms import ParamForm

    def form():
        settle()
        return next(f for f in page.findChildren(ParamForm) if f.isVisible())

    form().set_value('folder', source)
    form().set_value('destination', str(tmp_path / 'copies'))
    assert page.workflow.steps[0].params['folder'] == source
    page.add_step('system.disk_space')
    page.mode.setCurrentIndex(1)
    QApplication.processEvents()
    assert set(page.diagram.nodes) == {'trigger', 'back_up', 'disk_space'}
    page.diagram.select('disk_space')
    form().set_value('folder', source)
    form().set_value('minimumGB', 'many')
    until(lambda: page.diagram.nodes['disk_space'].wrong)
    form().set_value('minimumGB', '1')
    before = page.workflow
    page.undo()
    assert page.workflow != before
    page.redo()
    assert page.workflow == before
    page.mode.setCurrentIndex(0)
    assert page.workflow == before
    ident = page.save()
    assert window.services.workflows.get(ident).workflow.steps == before.steps
    assert not window.services.workflows.get(ident).approved
    page.name.setText('Other')
    page.name.textEdited.emit('Other')
    asked = []
    monkeypatch.setattr(builder_module, 'ask', lambda *a, **k: asked.append(a) and None)
    window.go('home')
    assert asked
    assert window.current == 'builder', 'an unsaved draft is not lost'
    page.save()
    page.restore(1)
    assert page.workflow.name == 'Daily backup'
    page.undo()
    assert page.workflow.name == 'Other'
    assert not window.warned


def test_dragging_connects_two_steps(window):
    window.go('builder', template='backup')
    page = window.pages['builder']
    page.add_step('system.disk_space', after='trigger')
    page.mode.setCurrentIndex(1)
    QApplication.processEvents()
    view = page.diagram
    view.fit()
    start = view.mapFromScene(view.nodes['back_up'].output())
    end = view.mapFromScene(view.nodes['disk_space'].sceneBoundingRect().center())
    left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    for kind, at, one, all_ in ((QEvent.Type.MouseButtonPress, start, left, left), (QEvent.Type.MouseMove, end, none, left),
                                (QEvent.Type.MouseButtonRelease, end, left, none)):  # fmt: skip
        event = QMouseEvent(kind, QPointF(at), view.viewport().mapToGlobal(QPointF(at)), one, all_, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(view.viewport(), event)
    assert page.workflow.step('disk_space').after == ('back_up',)
    zoomed = view.transform().m11()
    QTest.keyClick(view, Qt.Key.Key_Minus)
    assert view.transform().m11() < zoomed
    view.select('disk_space')
    QTest.keyClick(view, Qt.Key.Key_Delete)
    assert 'disk_space' not in view.nodes


@pytest.mark.parametrize('cron', ['5 * * * *', '30 20 * * *', '0 9 * * 1-5', '15 7 * * 0'])
def test_the_schedule_form_reads_what_it_writes(window, cron):
    flow = Workflow(name='x', trigger=ScheduleTrigger(cron=cron), steps=(Step(id='a', capability='git.status'),))
    got = []
    form = builder_module.TriggerForm(flow, lambda trigger, *a: got.append(trigger))
    from PySide6.QtWidgets import QTimeEdit

    edit = form.findChild(QTimeEdit)
    edit.setTime(edit.time().addSecs(3600 * 2 + 60))
    edit.setTime(edit.time().addSecs(-3600 * 2 - 60))
    assert got[-1].cron == cron


def test_a_conflict_is_explained_and_can_be_seen(window, tmp_path):
    place = repository(tmp_path, 'shop', conflict=True)
    params = {'folder': str(place), 'source': 'main', 'target': 'feature'}
    saved = approved(window.services.agent.executor, Workflow(name='Merge', steps=(Step(id='m', capability='git.reverse_merge', params=params),)))
    run = window.services.start(saved.id)
    assert finished(window.services.agent.executor, run).state is RunState.ATTENTION
    window.look(force=True)
    assert '1' in window.rail.buttons['activity'].text()
    window.go('run', run=run)
    assert 'both branches changed the same lines' in words(window.pages['run'])
    window.look(force=True)
    assert '1' not in window.rail.buttons['activity'].text()


def test_a_rejected_automation_asks_again_only_after_a_change(window, tmp_path):
    services = window.services
    saved = services.save(backup(tmp_path))
    window.go('review', ident=saved.id)
    press(window.pages['review'], 'Reject')
    until(lambda: window.current == 'approvals')
    assert services.audit(1)[0][1:] == ('Rejected', saved.workflow.name)
    assert not services.waiting()
    assert services.workflows.get(saved.id).rejected
    window.go('builder', ident=saved.id)
    page = window.pages['builder']
    page.edit(lambda w: w.model_copy(update={'on_failure': 'continue'}))
    page.save()
    assert [s.id for s in services.waiting()] == [saved.id]
    window.go('review', ident=saved.id)
    press(window.pages['review'], 'Approve')
    until(lambda: services.workflows.get(saved.id).approved)
    assert services.workflows.get(saved.id).workflow.on_failure == 'continue'


def test_a_change_after_approval_needs_a_new_one(window, tmp_path):
    services = window.services
    saved = approved(services.agent.executor, backup(tmp_path))
    window.go('builder', ident=saved.id)
    page = window.pages['builder']
    page.edit(lambda w: w.model_copy(update={'on_failure': 'continue'}))
    page.save()
    window.look(force=True)
    assert '1' in window.rail.buttons['approvals'].text()
    window.go('automations')
    press(window.pages['automations'], 'Review')
    assert window.current == 'review'


def test_keys_are_stored_but_never_shown(window):
    window.go('credentials')
    page = window.pages['credentials']
    settle()
    field = next(f for f in page.findChildren(QLineEdit) if f.accessibleName() == 'Claude API key')
    assert field.echoMode() is QLineEdit.EchoMode.Password
    field.setText('sk-ant-example-value')
    press(page, 'Save Claude API key')
    settle()
    assert window.services.vault.get('anthropic-api-key') == 'sk-ant-example-value'
    assert all('sk-ant' not in f.text() for f in page.findChildren(QLineEdit) if f.isVisible())
    assert b'sk-ant-example' not in b''.join(p.read_bytes() for p in window.services.root.glob('infinexa.sqlite*'))


def test_pause_and_emergency_stop_from_every_page(window):
    window.go('templates')
    press(window.topbar, 'Pause all')
    until(lambda: window.topbar.pause.text() == 'Resume')
    press(window.topbar, 'Resume')
    until(lambda: window.topbar.pause.text() == 'Pause all')
    window.activateWindow()
    QTest.keyClick(window, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    until(lambda: window.services.settings.get('paused'))


def test_a_narrow_window_keeps_everything_reachable(window, app):
    window.resize(window.minimumSize())
    for name, _, _ in PAGES:
        window.go(name)
        settle()
        area = window.pages[name].area
        assert area.widget().width() <= area.viewport().width(), f'{name} is cut off'
    assert window.rail.narrow


def test_the_settings_of_a_step_fit_beside_the_diagram(window, app):
    window.go('builder', template='check_and_move')
    page = window.pages['builder']
    page.mode.setCurrentIndex(1)
    for ident in page.diagram.nodes:
        page.diagram.select(ident)
        settle()
        side = page.split.widget(1)
        assert side.widget().width() <= side.viewport().width(), f'{ident} is cut off'


def test_a_file_trigger_can_be_completed_in_a_form(window, tmp_path):
    from infinexa.domain import validation
    from infinexa.ui.forms import answered, questions

    flow = Workflow(name='x', trigger=FileTrigger(folder=''), steps=(Step(id='check', capability='files.check_table', files_from='trigger'),))
    ((ident, _, params),) = questions(flow, validation.problems(flow))
    assert (ident, [p.name for p in params]) == ('trigger', ['folder'])
    assert not validation.problems(answered(flow, ident, {'folder': str(tmp_path)}))
