from PySide6.QtWidgets import QCheckBox, QLineEdit

from autopilot_next.app.services import when
from autopilot_next.domain.workflow import Owner
from autopilot_next.ui.parts import Card, Page, ago, quiet
from autopilot_next.ui.toolkit.preferences import PreferenceSwitch
from autopilot_next.ui.toolkit.widgets import button


class Automations(Page):
    title = 'My automations'
    subtitle = 'An automation starts only after you approved exactly this version of it.'

    def __init__(self, shell):
        super().__init__(shell)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search')
        self.search.setAccessibleName('Search automations')
        self.search.setMaximumWidth(220)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: self.refresh())
        self.head.addWidget(self.search)
        self.head.addWidget(button('Build by hand', lambda: self.shell.go('builder', new=True)))
        self.head.addWidget(button('Describe a new one', lambda: self.shell.go('chat', new=True), True))

    def signature(self):
        text = self.search.text().casefold()
        s = self.services
        self._all = [x for x in s.workflows.all() if text in x.workflow.name.casefold()]
        self._last = {x.id: next(iter(s.runs.recent(1, x.id)), None) for x in self._all}
        self._problems = {x.id: s.workflows.problem(x.id) for x in self._all}
        return str((self._all, self._last, self._problems, text))

    def build(self):
        if not self._all:
            if self.search.text():
                self.empty('Nothing found', 'Try another word.')
            else:
                self.empty('No automations yet', 'Describe a task, or start from a template.', ('Open templates', lambda: self.shell.go('templates')))
        for saved in self._all:
            self.body.addWidget(self._card(saved))

    def _card(self, saved):
        flow, last = saved.workflow, self._last[saved.id]
        lines = [when(flow) + ('  ·  through n8n' if flow.owner is Owner.N8N else '')]
        lines.append(f'Last run {ago(last.started)}: {last.state.lower()}' if last else flow.description)
        if self._problems[saved.id]:
            lines.append(self._problems[saved.id])
        right = []
        if saved.approved:
            run = button('Run now', lambda: self.run(saved.id))
            run.setAccessibleName(f'Run {flow.name} now')
            right.append(run)
            if flow.trigger.kind != 'manual':
                switch = QCheckBox()
                switch.setChecked(saved.active)
                switch.setAccessibleName(f'{flow.name} starts by itself')
                switch.setToolTip('Starts by itself')
                PreferenceSwitch(switch)
                switch.toggled.connect(lambda on: self.shell.run(lambda: self.services.switch(saved.id, on)))
                right.append(switch)
        else:
            right.append(button('Review', lambda: self.shell.go('review', ident=saved.id), True))
        edit = quiet('Edit', lambda: self.shell.go('builder', ident=saved.id))
        edit.setAccessibleName(f'Edit {flow.name}')
        remove = quiet('Remove', lambda: self.remove(saved), danger=True)
        remove.setAccessibleName(f'Remove {flow.name}')
        return Card(flow.name, lines, {'manual': 'play', 'schedule': 'calendar', 'file': 'files'}[flow.trigger.kind], [*right, edit, remove])

    def run(self, ident):
        self.shell.run(lambda: self.services.start(ident), lambda run: self.shell.go('run', run=run))

    def remove(self, saved):
        text = 'It no longer starts. Its results stay in Activity. You cannot undo this.'
        if self.shell.sure(f'Remove “{saved.workflow.name}”?', text, 'Remove'):
            self.shell.run(lambda: self.services.remove(saved.id), said='Removed.')
