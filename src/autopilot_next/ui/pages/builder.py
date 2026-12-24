"""The editor. The list and the diagram are two views of the same workflow, so one can change to the other at any time."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QComboBox, QFrame, QHBoxLayout, QLineEdit, QMenu, QScrollArea, QSplitter, QTimeEdit, QVBoxLayout, QWidget

from autopilot_next.app.services import when
from autopilot_next.domain import editing, validation
from autopilot_next.domain.capabilities import CATALOGUE
from autopilot_next.domain.templates import template
from autopilot_next.domain.workflow import FROM_TRIGGER, FileTrigger, ManualTrigger, ScheduleTrigger, Step, Workflow
from autopilot_next.scheduling import calendar
from autopilot_next.ui.diagram import Diagram
from autopilot_next.ui.forms import ParamForm
from autopilot_next.ui.parts import Card, Page, ago, clear, quiet
from autopilot_next.ui.toolkit.certain import shortcut
from autopilot_next.ui.toolkit.glass import Symbol, flow
from autopilot_next.ui.toolkit.preferences import Segments
from autopilot_next.ui.toolkit.widgets import ask, button, label, number, pick, row, safe

STARTS = ('When I start it', 'On a schedule', 'When a file arrives')
RHYTHMS = ('Every hour', 'Every day', 'Every weekday', 'Every week', 'Own expression')
WEEKDAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
WHEN = {
    'success': 'When that worked',
    'failure': 'Only when that failed',
    'always': 'In any case',
    'found': 'When that found files',
    'empty': 'When that found nothing',
}
MISSED = {'run_once': 'Catch up once', 'skip': 'Skip it'}


def _choice(name: str, options: list[tuple[str, str]], value: str, act: Callable[[str], None]) -> QComboBox:
    box = QComboBox()
    box.setAccessibleName(name)
    for text, data in options:
        box.addItem(text, data)
    box.setCurrentIndex(max(0, box.findData(value)))
    box.activated.connect(lambda _: act(box.currentData()))
    return box


class TriggerForm(QWidget):
    """How it starts. changed(trigger, field, rebuild) is called for every edit."""

    def __init__(self, workflow: Workflow, changed: Callable):
        super().__init__()
        self._changed, self.trigger = changed, workflow.trigger
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        kinds = ['manual', 'schedule', 'file']
        column.addWidget(_choice('How it starts', list(zip(STARTS, kinds, strict=True)), self.trigger.kind, self._kind))
        if isinstance(self.trigger, ScheduleTrigger):
            self._schedule(column, self.trigger)
        elif isinstance(self.trigger, FileTrigger):
            self._files(column, self.trigger)

    def _kind(self, kind: str) -> None:
        if kind == self.trigger.kind:
            return
        made = {'manual': ManualTrigger(), 'schedule': ScheduleTrigger(cron='0 20 * * *'), 'file': FileTrigger(folder='')}[kind]
        self._changed(made, '', True)

    def _update(self, field: str, rebuild: bool = False, **values) -> None:
        self.trigger = self.trigger.model_copy(update=values)
        self._changed(self.trigger, f'trigger.{field}', rebuild)

    def _schedule(self, column: QVBoxLayout, trigger: ScheduleTrigger) -> None:
        rhythm, hour, minute, day = _rhythm(trigger.cron)
        time = QTimeEdit()
        time.setDisplayFormat('HH:mm')
        time.setTime(time.time().fromString(f'{hour:02}:{minute:02}', 'HH:mm'))
        time.setAccessibleName('Time')
        days = _choice('Day', [(d, str((n + 1) % 7)) for n, d in enumerate(WEEKDAYS)], str(day), lambda _: write())

        def write(_=None) -> None:
            t = time.time()
            at = f'{t.minute()} {"*" if how.currentIndex() == 0 else t.hour()} * * '
            cron = at + ('*', '*', '1-5', days.currentData())[how.currentIndex()]
            self._update('cron', cron=cron)

        def chosen(_: str) -> None:
            if how.currentIndex() < 4:
                write()
            self._update('rhythm', True)

        how = _choice('How often', [(r, str(n)) for n, r in enumerate(RHYTHMS)], str(rhythm), chosen)
        time.timeChanged.connect(write)
        if rhythm == 4 or self.property('own'):
            field = QLineEdit(trigger.cron)
            field.setAccessibleName('Schedule expression')
            field.setToolTip('Minute, hour, day, month, weekday. Sunday is 0.')
            field.textChanged.connect(lambda text: self._update('cron', cron=text))
            column.addWidget(row(how, field))
            column.addWidget(label('Minute, hour, day, month, weekday. For example 0 9 * * 1,3 is Monday and Wednesday at nine.', 'small', True))
        else:
            time.setVisible(True)
            column.addWidget(flow(how, *([days] if rhythm == 3 else []), time))
        zone = QLineEdit(trigger.zone)
        zone.setPlaceholderText('Time zone of this computer')
        zone.setAccessibleName('Time zone')
        zone.textChanged.connect(lambda text: self._update('zone', zone=text.strip()))
        missed = _choice(
            'A start missed while the computer was off', [(t, k) for k, t in MISSED.items()], trigger.missed, lambda v: self._update('missed', missed=v)
        )
        zone.setMinimumWidth(170)
        column.addWidget(flow(row(label('Time zone', 'muted'), zone), row(label('Missed start', 'muted'), missed)))

    def _files(self, column: QVBoxLayout, trigger: FileTrigger) -> None:
        folder = QLineEdit(trigger.folder)
        folder.setPlaceholderText('Folder to watch')
        folder.setAccessibleName('Folder to watch')
        folder.textChanged.connect(lambda text: self._update('folder', folder=text.strip().strip('"')))
        pattern = QLineEdit(trigger.pattern)
        pattern.setAccessibleName('File name')
        pattern.setToolTip('For example *.xlsx')
        pattern.textChanged.connect(lambda text: self._update('pattern', pattern=text.strip()))
        deep = QCheckBox('Also in subfolders')
        deep.setChecked(trigger.subfolders)
        deep.toggled.connect(lambda on: self._update('subfolders', subfolders=on))
        column.addWidget(row(folder, button('Browse', lambda: pick(folder))))
        column.addWidget(row(label('File name', 'muted'), pattern, deep, None))


def _rhythm(cron: str) -> tuple[int, int, int, int]:
    """Which of RHYTHMS an expression is, with hour, minute and weekday."""
    try:
        minutes, hours, days, months, week = calendar.fields(cron)
    except ValueError:
        return 4, 9, 0, 1
    if len(minutes) != 1 or len(days) < 31 or len(months) < 12:
        return 4, 9, 0, 1
    minute, hour = min(minutes), min(hours)
    if len(hours) == 24 and len(week) == 7:
        return 0, 0, minute, 1
    if len(hours) != 1:
        return 4, 9, 0, 1
    kind = 1 if len(week) == 7 else 2 if week == {1, 2, 3, 4, 5} else 3 if len(week) == 1 else 4
    return kind, hour, minute, min(week) if kind == 3 else 1


class StepForm(QWidget):
    """Name, settings and, in the diagram, everything else about a step."""

    def __init__(self, workflow: Workflow, step: Step, changed: Callable, full: bool):
        super().__init__()
        self._step, self._changed = step, changed
        capability = CATALOGUE[step.capability]
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        if full:
            name = QLineEdit(step.title)
            name.setPlaceholderText(capability.title)
            name.setAccessibleName('Name of the step')
            name.setMaxLength(80)
            name.textChanged.connect(lambda text: self._update('title', title=text))
            column.addWidget(label('Name', 'muted'))
            column.addWidget(name)
        self._params = dict(step.params)
        self.form = ParamForm(list(capability.params), step.params, self._param)
        column.addWidget(self.form)
        if capability.needs_files or step.files_from:
            sources = [('Choose…', '')]
            if isinstance(workflow.trigger, FileTrigger):
                sources.append(('The file that arrived', FROM_TRIGGER))
            sources += [(_name(workflow, a), a) for a in step.after if CATALOGUE[workflow.step(a).capability].gives_files]
            column.addWidget(row(label('Files from', 'muted'), _choice('Files from', sources, step.files_from, lambda v: self._update('', files_from=v))))
        if step.after:
            names = ' and '.join(_name(workflow, a) for a in step.after)
            pick_when = _choice('When it runs', [(t, k) for k, t in WHEN.items()], step.when, lambda v: self._update('', when=v))
            column.addWidget(row(label(f'After {names}', 'muted', True), pick_when))
        if full:
            self._order(column, workflow)
            limits = [label('Time limit (s)', 'muted'), self._number('timeout', 'Time limit in seconds', 5, 14400)]
            if capability.repeatable:
                limits += [label('Retries', 'muted'), self._number('retries', 'Try again times', 0, 5)]
            column.addWidget(row(*limits, None))
            column.addWidget(label(f'{capability.access} ({capability.risk})', 'small', True))

    def _order(self, column: QVBoxLayout, workflow: Workflow) -> None:
        others = [s for s in workflow.steps if s.id != self._step.id]
        if not others:
            return
        column.addWidget(label('Runs after', 'muted'))
        for other in others:
            box = QCheckBox(_name(workflow, other.id))
            box.setChecked(other.id in self._step.after)

            def toggle(on: bool, first: str = other.id, me: str = self._step.id) -> None:
                self._changed(lambda w: (editing.connect if on else editing.disconnect)(w, first, me), '', True)

            box.toggled.connect(toggle)
            column.addWidget(box)

    def _number(self, name: str, title: str, low: int, high: int) -> QWidget:
        box = number(getattr(self._step, name), low, high)
        box.setAccessibleName(title)
        box.valueChanged.connect(lambda value: self._update(name, **{name: value}))
        return box

    def _param(self, name: str, value) -> None:
        self._params = {**self._params, name: value}
        params = self._params
        self._changed(lambda w: editing.change(w, self._step.id, params=params), f'{self._step.id}.{name}', False)

    def _update(self, field: str, **values) -> None:
        self._changed(lambda w: editing.change(w, self._step.id, **values), f'{self._step.id}.{field}' if field else '', not field)


def _name(workflow: Workflow, ident: str) -> str:
    step = workflow.step(ident)
    return step.title or CATALOGUE[step.capability].title


class Builder(Page):
    title = ''

    def __init__(self, shell):
        super().__init__(shell)
        self.about, self.ident, self.version = {}, '', 0
        self._saved: Workflow | None = None
        self._states: dict[str, str] = {}
        self._history: editing.History | None = None
        self._frame()
        self._later = QTimer(self, interval=250, singleShot=True)
        self._later.timeout.connect(self._check)
        for keys, act in (('Ctrl+Z', self.undo), ('Ctrl+Y', self.redo), ('Ctrl+S', self.save)):
            shortcut(keys, self, act)

    def _frame(self) -> None:
        self.name = QLineEdit()
        self.name.setAccessibleName('Name of the automation')
        self.name.setPlaceholderText('Name of the automation')
        self.name.setMaxLength(80)
        self.name.setMinimumWidth(180)
        self.name.textEdited.connect(lambda text: self.edit(lambda w: w.model_copy(update={'name': text or 'New automation'}), 'name'))
        self.mode = QComboBox()
        self.mode.addItems(['Simple', 'Advanced'])
        self.mode.setAccessibleName('View')
        self.mode.setCurrentIndex(int(bool(self.services.settings.get('advanced'))))
        segments = Segments(self.mode, ['Simple', 'Advanced'], ['list', 'branch'])
        self.mode.currentIndexChanged.connect(lambda _: self.rebuild())
        self.undo_button, self.redo_button = Symbol('undo', 'Undo (Ctrl+Z)', 'circle'), Symbol('redo', 'Redo (Ctrl+Y)', 'circle')
        self.undo_button.clicked.connect(safe(self.undo))
        self.redo_button.clicked.connect(safe(self.redo))
        self.versions = Symbol('history', 'Earlier versions', 'circle')
        self.versions.clicked.connect(safe(self.show_versions))
        self.saver = button('Save draft', self.save)
        self.reviewer = button('Review and approve', self.review, True)
        tools = QHBoxLayout()
        tools.setSpacing(8)
        tools.addWidget(self.name, 1)
        for item in (self.mode, segments, self.undo_button, self.redo_button, self.versions, self.saver, self.reviewer):
            tools.addWidget(item)
        self.said = label('', 'muted', True)
        outer = self.outer
        outer.removeWidget(self.area)
        top = QVBoxLayout()
        top.setContentsMargins(28, 18, 28, 4)
        top.addLayout(tools)
        top.addWidget(self.said)
        outer.addLayout(top)
        outer.addWidget(self.area, 1)
        # The diagram with the settings of the chosen step at its right.
        self.split = QSplitter()
        self.split.setContentsMargins(28, 6, 28, 20)
        self.split.setChildrenCollapsible(False)
        left = QWidget()
        column = QVBoxLayout(left)
        column.setContentsMargins(0, 0, 0, 0)
        self.diagram = Diagram()
        self.diagram.chosen.connect(lambda _: self._side())
        self.diagram.connected.connect(lambda a, b: safe(lambda: self.edit(lambda w: editing.connect(w, a, b)))())
        self.diagram.deleted.connect(lambda i: safe(lambda: self.remove_step(i))())
        closer, wider, fit = Symbol('plus', 'Zoom in', 'circle'), quiet('−', lambda: self.diagram.zoom(1 / 1.15)), quiet('Fit', self.diagram.fit)
        wider.setAccessibleName('Zoom out')
        closer.clicked.connect(lambda: self.diagram.zoom(1.15))
        self.adder = button('Add step', lambda: self.add_menu(self.adder, self.diagram.selected))
        column.addWidget(self.diagram, 1)
        column.addWidget(row(self.adder, label('Drag the ring of a step to connect it.', 'small'), None, wider, closer, fit))
        side = QScrollArea()
        side.setWidgetResizable(True)
        side.setFrameShape(QFrame.Shape.NoFrame)
        side.setMinimumWidth(340)
        side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        side.setWidget(holder)
        self.side = QVBoxLayout(holder)
        self.side.setContentsMargins(14, 0, 14, 0)
        self.side.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.split.addWidget(left)
        self.split.addWidget(side)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 2)
        outer.addWidget(self.split, 1)

    # Opening and leaving.

    def opened(self, **about: Any) -> None:
        if not about and self._history:
            return
        self.about = about
        self.ident, self.version, self._saved = '', 0, None
        if 'ident' in about:
            saved = self.services.workflows.get(about['ident'])
            self.ident, self.version, self._saved = saved.id, saved.version, saved.workflow
            start = saved.workflow
        elif 'template' in about:
            start = template(about['template']).workflow
        else:
            start = Workflow(name='New automation', steps=(editing.new_step(None, 'files.backup'),))
        self._history = editing.History(start)
        self._states = {}
        self.diagram.selected = FROM_TRIGGER
        self.rebuild()
        QTimer.singleShot(0, self, self.diagram.fit)

    @property
    def workflow(self) -> Workflow:
        return self.history.now

    @property
    def history(self) -> editing.History:
        if self._history is None:
            raise ValueError('Open an automation first.')
        return self._history

    @property
    def dirty(self) -> bool:
        return self._history is not None and self.workflow != self._saved and (self._saved is not None or self.history.can_undo)

    def leaving(self) -> bool:
        """Never lose a draft without asking."""
        if not self.dirty:
            return True
        answer = ask(self, 'Save your changes?', 'You can finish the draft later under My automations.', 'Save draft', 'Discard')
        if answer == 0:
            self.save()
        elif answer == 1:
            self._history = None
        return answer is not None

    # Changing.

    def edit(self, act: Callable[[Workflow], Workflow], field: str = '', rebuild: bool = True) -> None:
        self.history.push(act(self.workflow), field)
        if rebuild and field != 'name':
            self.rebuild()
        else:
            self._later.start()

    def _trigger_changed(self, trigger, field: str, rebuild: bool) -> None:
        self.edit(lambda w: w.model_copy(update={'trigger': trigger}), field, rebuild)

    def _step_changed(self, act, field: str, rebuild: bool) -> None:
        safe(lambda: self.edit(act, field, rebuild))()

    def undo(self) -> None:
        self.history.undo()
        self.rebuild()

    def redo(self) -> None:
        self.history.redo()
        self.rebuild()

    def add_menu(self, at: QWidget, after: str | None = None) -> None:
        menu = QMenu(self)
        groups: dict[str, QMenu] = {}
        for c in CATALOGUE.values():
            if c.category not in groups:
                groups[c.category] = menu.addMenu(c.category)
            action = groups[c.category].addAction(c.title)
            action.setToolTip(c.summary)
            action.setData(c.id)
        chosen = menu.exec(at.mapToGlobal(at.rect().bottomLeft()))
        ident = chosen.data() if chosen else None
        menu.deleteLater()
        if ident:
            self.add_step(ident, after)

    def add_step(self, capability: str, after: str | None = None) -> None:
        workflow, ident = editing.add(self.workflow, capability, '' if after == FROM_TRIGGER else after)
        self.diagram.selected = ident
        self.edit(lambda _: workflow)

    def duplicate_step(self, ident: str) -> None:
        workflow, made = editing.duplicate(self.workflow, ident)
        self.diagram.selected = made
        self.edit(lambda _: workflow)

    def remove_step(self, ident: str) -> None:
        self.edit(lambda w: editing.remove(w, ident))

    def save(self) -> str:
        """Keep the draft. Returns its id."""
        # A setting that cannot be read, such as letters in a number, is saved as missing.
        saved = self.services.save(self.workflow, self.ident)
        self.ident, self.version, self._saved = saved.id, saved.version, saved.workflow
        self.about = {'ident': saved.id}
        self.history.push(saved.workflow)
        self._check()
        self.shell.toast('Saved.' if saved.approved else 'Draft saved. It runs after your approval.')
        return saved.id

    def review(self) -> None:
        self.shell.go('review', ident=self.save() if self.dirty or not self.ident else self.ident)

    def show_versions(self) -> None:
        if not self.ident:
            raise ValueError('There are no earlier versions yet.')
        menu = QMenu(self)
        for version, at, origin in self.services.workflows.history(self.ident)[:20]:
            source = {'assistant': 'from the assistant', 'editor': 'from the editor'}.get(origin, origin)
            action = menu.addAction(f'Version {version}  ·  {ago(at)}  ·  {source}' + ('  (this one)' if version == self.version else ''))
            action.setData(version)
        chosen = menu.exec(self.versions.mapToGlobal(self.versions.rect().bottomLeft()))
        version = chosen.data() if chosen else None
        menu.deleteLater()
        if version:
            self.restore(version)

    def restore(self, version: int) -> None:
        """Bring an earlier version back as a change, which can be undone and needs its own approval."""
        old = self.services.workflows.version(self.ident, version)
        self.edit(lambda _: old)
        self.shell.toast(f'Version {version} is back in the editor. Save it to keep it.')

    # Showing.

    def refresh(self, force: bool = False) -> None:
        """Called whenever data change. Only the state of a run is followed, because the user may be typing."""
        if self._history is None:
            return
        states = {}
        if self.ident:
            run = next(iter(self.services.runs.recent(1, self.ident)), None)
            if run and run.version == self.version:
                states = {s.step: str(s.state) for s in self.services.runs.steps(run.id)}
        if states != self._states or force:
            self._states = states
            self._check()

    def rebuild(self) -> None:
        advanced = self.mode.currentIndex() == 1
        if self.name.text() != self.workflow.name:
            self.name.setText(self.workflow.name)
        self.area.setVisible(not advanced)
        self.split.setVisible(advanced)
        self._check()
        if advanced:
            self._side()
        else:
            place = self.area.verticalScrollBar().value()
            clear(self.body)
            self._list()
            QTimer.singleShot(0, self, lambda: self.area.verticalScrollBar().setValue(place))

    def _check(self) -> None:
        workflow = self.services.with_owner(self.workflow)
        found = validation.problems(workflow)
        wrong = {p.step for p in found if p.step}
        self.said.setText(found[0].text + (f' And {len(found) - 1} more.' if len(found) > 1 else '') if found else f'{when(workflow)}  ·  ready for review')
        self.said.setObjectName('warning' if found else 'success')
        self.said.style().polish(self.said)
        self.undo_button.setEnabled(self.history.can_undo)
        self.redo_button.setEnabled(self.history.can_redo)
        self.saver.setEnabled(self.dirty or not self.ident)
        self.diagram.show_workflow(workflow, wrong, self._states)

    def _list(self) -> None:
        w = self.workflow
        start = Card('When it starts', [], 'calendar')
        start.words.addWidget(TriggerForm(w, self._trigger_changed))
        self.body.addWidget(start)
        line = editing.is_line(w)
        try:
            ordered = w.ordered()
        except ValueError:
            ordered = list(w.steps)
        for n, step in enumerate(ordered):
            name = _name(w, step.id)
            tools = []
            for symbol, text, by in (('up', 'Move up', -1), ('down', 'Move down', 1)):
                mover = Symbol(symbol, f'{text}: {name}', 'circle')
                mover.setEnabled(line and 0 <= n + by < len(ordered))
                mover.clicked.connect(safe(lambda i=step.id, b=by: self.edit(lambda x: editing.move(x, i, b))))
                tools.append(mover)
            twin = Symbol('copy', f'Duplicate {name}', 'circle')
            twin.clicked.connect(safe(lambda i=step.id: self.duplicate_step(i)))
            tools.append(twin)
            bin_ = Symbol('trash', f'Remove {name}', 'circle')
            bin_.setEnabled(len(ordered) > 1)
            bin_.clicked.connect(safe(lambda i=step.id: self.remove_step(i)))
            card = Card(f'{n + 1}. {name}', [CATALOGUE[step.capability].summary], CATALOGUE[step.capability].icon, [*tools, bin_], top=True)
            card.words.addWidget(StepForm(w, step, self._step_changed, False))
            self.body.addWidget(card)
        self.end = button('Add step', lambda: self.add_menu(self.end))
        self.body.addWidget(row(self.end, None))

    def _side(self) -> None:
        clear(self.side)
        w, ident = self.workflow, self.diagram.selected
        if ident == FROM_TRIGGER:
            self.side.addWidget(label('When it starts', 'section'))
            self.side.addWidget(TriggerForm(w, self._trigger_changed))
            self.side.addWidget(label('When a step fails', 'section'))
            self.side.addWidget(
                _choice('When a step fails', [('Stop the others', 'stop'), ('Go on with independent steps', 'continue')], w.on_failure,
                        lambda v: self.edit(lambda x: x.model_copy(update={'on_failure': v})))
            )  # fmt: skip
            several = number(w.parallel, 1, 8)
            several.setAccessibleName('Steps at the same time')
            several.valueChanged.connect(lambda v: self.edit(lambda x: x.model_copy(update={'parallel': v}), 'parallel', False))
            self.side.addWidget(row(label('Steps at the same time', 'muted'), several, None))
            return
        self.side.addWidget(label(_name(w, ident), 'section', True))
        self.side.addWidget(StepForm(w, w.step(ident), self._step_changed, True))
        self.side.addWidget(
            row(None, quiet('Duplicate', lambda: self.duplicate_step(ident)), quiet('Remove step', lambda: self.remove_step(ident), danger=True))
        )
