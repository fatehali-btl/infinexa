"""Results of automations, and one result in detail while it runs and afterwards."""

import time
from typing import Any

from PySide6.QtWidgets import QPlainTextEdit, QWidget

from autopilot_next.domain.capabilities import CATALOGUE
from autopilot_next.kernel.desktop import show_folder
from autopilot_next.persistence.runs import RunState
from autopilot_next.ui.parts import STEP_STYLES, Card, Page, ago, lasted, quiet, state_label
from autopilot_next.ui.toolkit.widgets import button, combo, label, progress, row

SHOWN = 60


class Activity(Page):
    title = 'Activity'
    subtitle = 'Everything that ran, with its results.'

    def __init__(self, shell):
        super().__init__(shell)
        self.which = combo(['Everything', 'Needs attention'])
        self.which.setAccessibleName('Which results')
        self.which.currentIndexChanged.connect(lambda _: self.refresh())
        self.head.addWidget(self.which)
        self.head.addWidget(quiet('Mark all as seen', lambda: self.shell.run(self.services.runs.mark_seen)))

    def signature(self):
        self._runs = self.services.runs.recent(SHOWN, attention=self.which.currentIndex() == 1)
        return str(self._runs)

    def build(self):
        if not self._runs:
            self.empty('Nothing to show', 'Results appear here as soon as an automation runs.')
        for run in self._runs:
            took = f'  ·  {lasted(run.finished - run.started)}' if run.finished else ''
            right = [state_label(run.state)]
            if not run.seen and run.state in (RunState.ATTENTION, RunState.UNKNOWN):
                right.insert(0, label('New', 'danger'))
            line = f'{ago(run.started)}{took}  ·  {run.reason}'
            self.body.addWidget(Card(run.name, [line], 'pulse', right, act=lambda r=run.id: self.shell.go('run', run=r)))


class RunPage(Page):
    title = 'Result'

    def __init__(self, shell):
        super().__init__(shell)
        self.about, self._run = {}, ''
        self.head.addWidget(quiet('Back', self.shell.back))

    def opened(self, **about: Any):
        if about:
            self.about, self._run = about, about['run']
            self._shown = None

    def signature(self):
        self._record, self._steps = self.services.runs.get(self._run), self.services.runs.steps(self._run)
        if self._record.finished and not self._record.seen:
            self.services.runs.mark_seen(self._run)
        return str((self._record, self._steps)).replace('seen=False', 'seen=True')

    def build(self):
        run, steps = self._record, self._steps
        flow = self.services.workflows.version(run.workflow, run.version)
        ended = run.finished or time.time()
        lines = [f'{ago(run.started)}  ·  {lasted(ended - run.started)}  ·  {run.reason}  ·  version {run.version}']
        self.body.addWidget(Card(run.name, lines, 'pulse', [state_label(run.state)]))
        if run.finished is None:
            self.body.addWidget(progress(sum(1 for s in steps if s.finished), len(steps)))
        elif text := self.services.explain(run, steps):
            self.body.addWidget(Card('What happened', [text], 'info'))
        acts: list[QWidget | None] = [None]
        if run.finished is None:
            acts.append(quiet('Stop this run', lambda: self.shell.run(lambda: self.services.agent.cancel(run.id), said='Stopping…'), danger=True))
        else:
            acts.append(quiet('Open automation', lambda: self.shell.go('builder', ident=run.workflow)))
            acts.append(button('Run again', self.again, True))
        self.body.addWidget(row(*acts))
        self.section('Steps')
        for step in steps:
            made = flow.step(step.step)
            capability = CATALOGUE[made.capability]
            took = lasted(step.finished - step.started) if step.finished and step.started else ''
            right: list[QWidget] = [label(str(step.state), STEP_STYLES.get(step.state, 'muted'))]
            if step.files:
                right.append(quiet('Show in folder', lambda f=step.files[0]: show_folder(f)))
            card = Card(made.title or capability.title, [took], capability.icon, right)
            if step.detail:
                view = QPlainTextEdit(step.detail)
                view.setReadOnly(True)
                view.setObjectName('code')
                view.setAccessibleName(f'Output of {made.title or capability.title}')
                view.setFixedHeight(min(260, (step.detail.count('\n') + 2) * view.fontMetrics().lineSpacing() + 20))
                view.moveCursor(view.textCursor().MoveOperation.End)
                card.words.addWidget(view)
            self.body.addWidget(card)

    def again(self):
        run = self._record
        if run.state is RunState.UNKNOWN and not self.shell.sure(
            'Run it again?', 'Nobody knows whether the last step took effect. Check the result first, or the effect could happen twice.', 'Run again'
        ):
            return
        self.shell.run(lambda: self.services.start(run.workflow), lambda new: self.shell.go('run', run=new))
