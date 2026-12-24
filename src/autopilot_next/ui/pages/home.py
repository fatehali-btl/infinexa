from typing import Any

from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

from autopilot_next.app.services import when
from autopilot_next.ui.parts import Card, Entry, Page, ago, state_label
from autopilot_next.ui.toolkit.glass import Symbol, flow
from autopilot_next.ui.toolkit.widgets import button, label, safe

IDEAS = (
    'Back up my Documents folder every day at 8 PM',
    'Check every Excel file that arrives in Downloads',
    'Tidy my Downloads folder every Monday',
    'Warn me when a drive is almost full',
)


class Home(Page):
    title = ''

    def __init__(self, shell):
        super().__init__(shell)
        hero = QVBoxLayout()
        hero.setSpacing(12)
        hero.addSpacing(18)
        hero.addWidget(label('What would you like to automate?', 'hero'))
        hero.addWidget(label('Describe it in your own words, in English, Hindi or Hinglish. You review everything before it runs.', 'muted', True))
        box = QFrame()
        box.setObjectName('composer')
        inner = QHBoxLayout(box)
        inner.setContentsMargins(16, 10, 12, 10)
        self.entry = Entry()
        self.entry.submitted.connect(safe(self.ask))
        send = Symbol('send', 'Start', 'round')
        send.clicked.connect(safe(self.ask))
        inner.addWidget(self.entry, 1)
        inner.addWidget(send)
        hero.addWidget(box)
        ideas = []
        for text in IDEAS:
            idea = button(text, lambda t=text: self.take(t))
            idea.setObjectName('chip')
            ideas.append(idea)
        hero.addWidget(flow(*ideas, gap=8))
        self.column.insertLayout(0, hero)

    def take(self, text):
        self.entry.setPlainText(text)
        self.entry.setFocus()
        self.entry.moveCursor(self.entry.textCursor().MoveOperation.End)

    def ask(self):
        text = self.entry.toPlainText().strip()
        if text:
            self.entry.clear()
            self.shell.go('chat', new=True, text=text)

    def opened(self, **about: Any):
        self.entry.setFocus()

    def signature(self):
        s = self.services
        self._runs, self._waiting, self._next = s.runs.recent(5), s.waiting(), s.upcoming(4)
        self._bad = s.runs.unseen_problems()[:3]
        return str((self._runs, self._waiting, self._next, self._bad))

    def build(self):
        if self._waiting or self._bad:
            self.section('Needs your attention')
            for run in self._bad:
                right = [state_label(run.state)]
                self.body.addWidget(Card(run.name, [ago(run.started)], 'pulse', right, act=lambda r=run.id: self.shell.go('run', run=r)))
            for saved in self._waiting[:3]:
                card = Card(saved.workflow.name, ['Waits for your approval'], 'bolt', act=lambda i=saved.id: self.shell.go('review', ident=i))
                self.body.addWidget(card)
        if self._next:
            self.section('Next')
            for at, saved in self._next:
                line = f'{ago(at)}  ·  {when(saved.workflow)}'
                self.body.addWidget(Card(saved.workflow.name, [line], 'calendar', act=lambda i=saved.id: self.shell.go('builder', ident=i)))
        if self._runs:
            self.section('Recent activity')
            for run in self._runs:
                right = [state_label(run.state)]
                line = f'{ago(run.started)}  ·  {run.reason}'
                self.body.addWidget(Card(run.name, [line], 'pulse', right, act=lambda r=run.id: self.shell.go('run', run=r)))
        elif not self._waiting:
            self.section('Start with a template')
            self.empty('Ready-made automations', 'Choose one and fill in your folders.', ('Open templates', lambda: self.shell.go('templates')))
