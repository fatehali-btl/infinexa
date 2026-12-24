"""Conversations with the assistant. A proposal appears as a card with a form for what is still missing."""

from collections.abc import Callable
from functools import partial
from typing import Any

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu, QVBoxLayout, QWidget

from autopilot_next.ai.providers import Billing, ConsentNeeded, Stop
from autopilot_next.app.assistant import attachment
from autopilot_next.app.services import describe, when
from autopilot_next.domain import validation
from autopilot_next.domain.capabilities import CATALOGUE
from autopilot_next.kernel.redaction import clean
from autopilot_next.ui.forms import ParamForm, answered, questions
from autopilot_next.ui.messages import Message
from autopilot_next.ui.parts import Card, Entry, Page, clear
from autopilot_next.ui.toolkit.design import icon
from autopilot_next.ui.toolkit.glass import Symbol
from autopilot_next.ui.toolkit.widgets import background, button, confirm, label, preview, row, safe

# Milliseconds between looks at the text that arrives. More would only cost time.
FRAME = 60


class _Reply(QObject):
    """One answer on its way. It goes on when the user looks at another conversation."""

    changed = Signal()

    def __init__(self):
        super().__init__()
        self.text, self.stop = '', Stop()


class Chat(Page):
    title = ''

    def __init__(self, shell):
        super().__init__(shell)
        self.about, self.talk, self._replies, self._files = {}, '', {}, []
        self._unsent: dict[str, str] = {}
        self._live = None
        self._error: dict[str, Exception] = {}
        self._side()
        self._foot()
        self._draw = QTimer(self, interval=FRAME, singleShot=True)
        self._draw.timeout.connect(self._stream)

    # The two parts around the conversation.

    def _side(self):
        """The list of conversations, left of the messages."""
        outer = self.outer
        outer.removeWidget(self.area)
        line = QHBoxLayout()
        line.setSpacing(0)
        side = self.side = QWidget()
        side.setFixedWidth(236)
        column = QVBoxLayout(side)
        column.setContentsMargins(14, 16, 6, 12)
        column.addWidget(button('New chat', lambda: self.shell.go('chat', new=True), True))
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search conversations')
        self.search.setAccessibleName('Search conversations')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: self._list())
        column.addWidget(self.search)
        from PySide6.QtWidgets import QListWidget

        self.list = QListWidget()
        self.list.setObjectName('history')
        self.list.setAccessibleName('Conversations')
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.itemClicked.connect(lambda item: self.shell.go('chat', talk=item.data(Qt.ItemDataRole.UserRole)))
        self.list.itemActivated.connect(lambda item: self.shell.go('chat', talk=item.data(Qt.ItemDataRole.UserRole)))
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        column.addWidget(self.list, 1)
        line.addWidget(side)
        self.right = QVBoxLayout()
        self.right.setSpacing(0)
        self.right.addWidget(self.area, 1)
        line.addLayout(self.right, 1)
        outer.addLayout(line)

    def _foot(self):
        box = QFrame()
        box.setObjectName('composer')
        column = QVBoxLayout(box)
        column.setContentsMargins(16, 10, 12, 10)
        self.entry = Entry('Describe a task, or change the proposal…', 1)
        self.entry.submitted.connect(safe(self.send))
        self.entry.textChanged.connect(self._state)
        attach = Symbol('clip', 'Attach a text file', 'circle')
        attach.clicked.connect(safe(self.attach))
        folder = Symbol('folder', 'Insert a folder', 'circle')
        folder.clicked.connect(safe(self.folder))
        self.who = button('', lambda: self.shell.go('settings', part='ai'))
        self.who.setObjectName('link')
        self.attached = button('', self.detach)
        self.attached.setObjectName('link')
        self.attached.setToolTip('Remove the attached files')
        self.go = Symbol('send', 'Send', 'round')
        self.go.clicked.connect(safe(self.send))
        column.addWidget(self.entry)
        column.addWidget(row(attach, folder, self.who, self.attached, None, self.go))
        holder = QWidget()
        around = QHBoxLayout(holder)
        around.setContentsMargins(28, 4, 28, 18)
        around.addStretch(1)
        box.setMaximumWidth(860)
        around.addWidget(box, 1000)
        around.addStretch(1)
        self.right.addWidget(holder)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.side.setVisible(self.width() > 720)

    # Choosing a conversation.

    def opened(self, **about: Any):
        self._unsent[self.talk] = self.entry.toPlainText()
        if about.get('new'):
            self.talk = ''
        elif 'talk' in about:
            self.talk = about['talk']
        elif not self.talk and not about:
            self.talk = next((c.id for c in self.services.conversations.all()), '')
        self.about = {'talk': self.talk} if self.talk else {}
        self._shown = None
        self._files = []
        self.entry.setPlainText(self._unsent.get(self.talk, ''))
        self._list()
        self._state()
        self.entry.setFocus()
        if about.get('text'):
            self.entry.setPlainText(about['text'])
            self.send()

    def _list(self):
        from PySide6.QtWidgets import QListWidgetItem

        self.list.clear()
        for c in self.services.conversations.all(self.search.text()):
            item = QListWidgetItem(c.title, self.list)
            item.setData(Qt.ItemDataRole.UserRole, c.id)
            item.setToolTip(c.title)
            if c.id == self.talk:
                self.list.setCurrentItem(item)

    def _menu(self, at):
        item = self.list.itemAt(at)
        if item is None:
            return
        ident, menu = item.data(Qt.ItemDataRole.UserRole), QMenu(self)
        rename, delete = menu.addAction(icon('edit'), 'Rename…'), menu.addAction(icon('trash'), 'Delete…')
        chosen = menu.exec(self.list.viewport().mapToGlobal(at))
        menu.deleteLater()
        if chosen == rename:
            text, good = QInputDialog.getText(self, 'Rename', 'Name', text=item.text())
            if good:
                self.rename(ident, text)
        elif chosen == delete and confirm(self, 'Delete this conversation?', 'Automations made from it stay. You cannot undo this.', 'Delete'):
            self.delete(ident)

    def rename(self, ident, text):
        safe(lambda: self.services.conversations.rename(ident, text))()
        self._list()

    def delete(self, ident):
        if reply := self._replies.pop(ident, None):
            reply.stop.set()
        self.services.conversations.delete(ident)
        if ident == self.talk:
            self.shell.go('chat', new=True)
            self.refresh(force=True)
        self._list()

    # Writing.

    def _state(self):
        waiting = self.talk in self._replies
        self.go.setText('Stop' if waiting else 'Send')
        self.go.setIcon(icon('stop' if waiting else 'send', 'white'))
        self.go.setToolTip('Stop the answer' if waiting else 'Send (Enter). Shift+Enter starts a new line.')
        self.go.setEnabled(waiting or bool(self.entry.toPlainText().strip()))
        provider, model = self.services.assistant.provider, self.services.settings.get('model')
        self.who.setText(f'{provider.title}{" · " + model if model else ""}  –  {provider.billing}')
        self.who.setToolTip('Choose who answers')
        self.attached.setText(f'{len(self._files)} file{"" if len(self._files) == 1 else "s"} attached  ×')
        self.attached.setVisible(bool(self._files))

    def attach(self):
        for path in QFileDialog.getOpenFileNames(self, 'Attach text files')[0]:
            from pathlib import Path

            file = attachment(Path(path))
            billing = self.services.assistant.provider.billing
            place = 'stays on this computer' if billing in (Billing.NONE, Billing.LOCAL) else 'is sent to the AI service'
            if preview(f'{file["name"]} {place} with your next message', file['text'], 'Attach'):
                self._files.append(file)
        self._state()

    def detach(self):
        self._files = []
        self._state()

    def folder(self):
        if path := QFileDialog.getExistingDirectory(self, 'Insert a folder'):
            from pathlib import Path

            self.entry.insertPlainText(f'"{Path(path)}" ')
            self.entry.setFocus()

    def send(self):
        if reply := self._replies.get(self.talk):
            reply.stop.set()
            return
        text = self.entry.toPlainText()
        if not text.strip():
            return
        if not self.talk:
            self.talk = self.services.conversations.create()
            self.about = {'talk': self.talk}
        self.services.assistant.say(self.talk, text, self._files)
        if clean(text) != text:
            self.shell.toast('Something that looked like a password or key was hidden. Keep those in Credentials.')
        self.entry.clear()
        self._files = []
        self._list()
        self.ask()

    def ask(self):
        """Let the provider answer the last message."""
        talk, reply = self.talk, _Reply()
        self._replies[talk] = reply
        self._error.pop(talk, None)
        reply.changed.connect(lambda: self._draw.isActive() or self._draw.start())

        def heard(text):
            reply.text = text
            reply.changed.emit()

        def work():
            try:
                return self.services.assistant.answer(talk, heard, reply.stop)
            except Exception as error:  # noqa: BLE001  It belongs into this conversation and not into a dialog.
                return error

        background(work, lambda result: self._answered(talk, reply, result), self)
        self._state()
        self.refresh(force=True)

    def _answered(self, talk, reply, result):
        if self._replies.get(talk) is not reply:
            return  # The conversation was deleted in the meantime.
        del self._replies[talk]
        if isinstance(result, Exception):
            self._error[talk] = result
        if talk == self.talk:
            self._state()
            self.refresh(force=True)

    def _stream(self):
        reply = self._replies.get(self.talk)
        if reply and self._live is not None:
            clear(self._live)
            self._live.addWidget(Message('Assistant', reply.text or 'Thinking…'))
            self._bottom()

    def _bottom(self):
        bar = self.area.verticalScrollBar()
        QTimer.singleShot(0, self, lambda: bar.setValue(bar.maximum()))

    # Showing.

    def signature(self):
        self._messages = self.services.conversations.messages(self.talk) if self.talk else []
        return (self.talk, str(self._messages), self.talk in self._replies)

    def build(self):
        self._live = None
        if not self.talk:
            self.body.addWidget(label('What would you like to automate?', 'hero'))
            self.body.addWidget(label('For example: “Back up D:\\Work to E:\\Backup every day at 8 PM and keep the newest 7 copies.”', 'muted', True))
            return
        last_user = max((m.id for m in self._messages if m.role == 'user'), default=0)
        waiting = self.talk in self._replies
        last_draft = max((m.id for m in self._messages if m.extra.get('draft')), default=0)
        for m in self._messages:
            if m.role == 'user':
                acts: list[tuple[str, str, Callable[[], object]]] = [('copy', 'Copy', partial(self._copy, m.text))]
                if not waiting:
                    acts.append(('edit', 'Edit and ask again', partial(self.edit, m)))
                self.body.addWidget(Message('You', m.text, acts))
                for file in m.extra.get('files', []):
                    self.body.addWidget(row(None, label(f'Attached: {file["name"]}', 'small')))
                continue
            acts = [('copy', 'Copy answer', partial(self._copy, m.text))]
            if m.id > last_user and not waiting:
                acts.append(('refresh', 'Answer again', self.again))
            self.body.addWidget(Message('Assistant', m.text, acts))
            if m.id == last_draft and (draft := self.services.assistant.draft(self.talk)):
                self.body.addWidget(DraftCard(self, draft))
        if waiting:
            holder = QWidget()
            self._live = QVBoxLayout(holder)
            self._live.setContentsMargins(0, 0, 0, 0)
            self._live.addWidget(Message('Assistant', self._replies[self.talk].text or 'Thinking…'))
            self.body.addWidget(holder)
        elif error := self._error.get(self.talk):
            self.body.addWidget(self._trouble(error))
        self._bottom()

    @staticmethod
    def _copy(text):
        QApplication.clipboard().setText(text)

    def _trouble(self, error):
        provider = self.services.assistant.provider
        if isinstance(error, ConsentNeeded):
            text = 'This costs money. Each message is charged to your account by the provider, and this application does not know the price.'
            yes = button('Agree and send', lambda: self._agree(provider.name), True)
            return Card(str(error), [text], 'cloud', [button('Choose another', lambda: self.shell.go('settings', part='ai')), yes])
        text = str(error) if isinstance(error, ValueError) else 'The answer failed because of a fault. Details are in the logs.'
        if not isinstance(error, ValueError):
            import logging

            logging.getLogger(__name__).error('The assistant failed', exc_info=error)
        return Card('No answer', [text], 'info', [button('AI settings', lambda: self.shell.go('settings', part='ai')), button('Try again', self.ask, True)])

    def _agree(self, name):
        self.services.assistant.agree_to_cost(name)
        self.ask()

    def again(self):
        self.services.assistant.again(self.talk)
        self.ask()

    def edit(self, message):
        text, good = QInputDialog.getMultiLineText(self, 'Edit your message', 'What follows is asked again and replaced.', message.text)
        if good and text.strip():
            self.services.assistant.edit(self.talk, message.id, text)
            self.ask()


class DraftCard(QFrame):
    """The proposal: what it does, a form for what is missing, and the next step."""

    def __init__(self, page, workflow):
        super().__init__()
        self.setObjectName('card')
        self.setAccessibleName(f'Proposal {workflow.name}')
        self.page, self.workflow, self.forms = page, workflow, {}
        column = QVBoxLayout(self)
        column.setContentsMargins(18, 14, 18, 14)
        column.setSpacing(8)
        column.addWidget(label(workflow.name, 'section', True))
        column.addWidget(label(when(workflow), 'muted', True))
        for n, step in enumerate(workflow.ordered(), 1):
            capability = CATALOGUE.get(step.capability)
            name = step.title or (capability.title if capability else step.capability)
            detail = describe(workflow, step.id) if capability else ''
            column.addWidget(label(f'{n}.  {name}' + (f'  ·  {detail}' if detail.strip(' →:,') else ''), 'muted', True))
        problems = validation.problems(workflow)
        for ident, title, params in questions(workflow, problems):
            column.addWidget(label(f'{title}: please complete', 'section'))
            values = {'folder': workflow.trigger.folder} if ident == 'trigger' else workflow.step(ident).params
            self.forms[ident] = ParamForm(params, values, lambda *_: None)
            column.addWidget(self.forms[ident])
        self.said = label('', 'danger', True)
        self.said.hide()
        column.addWidget(self.said)
        others = [p for p in problems if not p.missing]
        if others:
            self._say(' '.join(p.text for p in others))
        editor = button('Open in editor', self.editor)
        if self.forms:
            done = button('Apply', self.apply, True)
        else:
            done = button('Review and approve', self.review, True)
            done.setEnabled(not problems)
        column.addWidget(row(None, editor, done))

    def _say(self, text):
        self.said.setText(text)
        self.said.show()

    def _filled(self):
        workflow = self.workflow
        for ident, form in self.forms.items():
            workflow = answered(workflow, ident, form.values())
        return workflow

    def apply(self):
        workflow = self._filled()
        wrong = validation.problems(workflow)
        # Kept in any case, so that nothing typed is lost.
        self.page.services.assistant.set_draft(self.page.talk, workflow)
        if wrong:
            self.workflow = workflow
            self._say(' '.join(p.text for p in wrong))
            return
        self.page.refresh(force=True)

    def _save(self):
        services, talk = self.page.services, self.page.talk
        ident = services.assistant.saved_as(talk)
        try:
            saved = services.save(self._filled(), ident, 'assistant')
        except ValueError:
            saved = services.save(self._filled(), '', 'assistant')
        services.assistant.set_draft(talk, saved.workflow, saved.id)
        return saved.id

    def review(self):
        self.page.shell.go('review', ident=self._save())

    def editor(self):
        self.page.shell.go('builder', ident=self._save())
