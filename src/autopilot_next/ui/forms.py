"""Forms for the settings of a step. They are A2UI 1.0 messages made from the catalogue, shown by the checked renderer.

A form can only fill in settings that the catalogue knows. It has no way to run or approve anything.
"""

from collections.abc import Callable
from typing import Any

from PySide6.QtWidgets import QPlainTextEdit, QVBoxLayout, QWidget

from autopilot_next.domain.capabilities import CATALOGUE, Param
from autopilot_next.domain.validation import Problem
from autopilot_next.domain.workflow import FROM_TRIGGER, FileTrigger, Workflow
from autopilot_next.ui.toolkit.highlight import CodeField
from autopilot_next.ui.toolkit.layout import Layout
from autopilot_next.ui.toolkit.renderer import Surface
from autopilot_next.ui.toolkit.surface_rules import CATALOG
from autopilot_next.ui.toolkit.widgets import label

HINTS = {'pattern': '*.xlsx', 'branch': 'main', 'url': 'https://…'}


class ParamForm(QWidget):
    """Fields for some settings. changed(name, value) is called for each edit, with None when a number cannot be read."""

    def __init__(self, params: list[Param], values: dict[str, Any], changed: Callable[[str, Any], None]):
        super().__init__()
        self.params, self._changed = {p.name: p for p in params}, changed
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        ui, places, rows = Layout('settings'), [], []
        self._long: dict[str, QPlainTextEdit] = {}
        for p in params:
            value = values.get(p.name, p.default)
            title = p.label if p.required or p.kind in ('flag', 'choice', 'number') else f'{p.label} (optional)'
            match p.kind:
                case 'flag':
                    rows.append(ui.checkbox(p.name, title, bool(value)))
                case 'choice':
                    row = ui.choices(p.name, title, list(p.options))
                    ui.data[p.name] = [value if value in p.options else p.options[0]]
                    rows.append(row)
                case 'code' | 'long_text':
                    field = CodeField(str(value)) if p.kind == 'code' else QPlainTextEdit(str(value))
                    if p.kind == 'code':
                        field.setObjectName('code')
                    field.setMinimumHeight(190 if p.kind == 'code' else 84)
                    field.setTabChangesFocus(p.kind != 'code')
                    field.setAccessibleName(title)
                    field.textChanged.connect(lambda name=p.name, f=field: self._edited(name, f.toPlainText()))
                    self._long[p.name] = field
                    rows += [ui.text(p.name + 'Title', title), ui.native(p.name, field)]
                case _:
                    if p.kind == 'folder':
                        places.append(p.name)
                    elif p.kind in ('app', 'program'):
                        places.append((p.name, 'file'))
                    rows.append(ui.field(p.name, title, '' if value is None else str(value), HINTS.get(p.kind, '')))
        if not rows:
            layout.addWidget(label('Nothing to set here.', 'muted'))
            self.surface = None
            return
        ui.nodes.append({'component': 'Column', 'id': 'root', 'children': rows})
        self.message = {
            'version': '1.0',
            'createSurface': {'surfaceId': ui.name, 'catalogId': CATALOG, 'components': ui.nodes, 'dataModel': ui.data},
        }
        self.surface = Surface(self.message, tuple(places), slots=ui.slots, handlers=ui.handlers)
        layout.addWidget(self.surface.root)
        for name, edit in self.surface.inputs.items():
            signal = {'QCheckBox': 'toggled', 'QComboBox': 'currentTextChanged'}.get(type(edit).__name__, 'textChanged')
            getattr(edit, signal).connect(lambda _=None, key=name: self._edited(key, self.surface.data[key] if self.surface else None))

    def _edited(self, name: str, value: Any) -> None:
        self._changed(name, self._value(self.params[name], value))

    @staticmethod
    def _value(param: Param, value: Any) -> Any:
        if param.kind == 'choice':
            return value[0] if isinstance(value, list) else value
        if param.kind == 'number':
            try:
                return int(str(value).strip())
            except ValueError:
                return None
        if param.kind in ('folder', 'app', 'program', 'url', 'branch', 'pattern', 'text') and isinstance(value, str):
            return value.strip().strip('"')
        return value

    def values(self) -> dict[str, Any]:
        found = {name: self._value(self.params[name], value) for name, value in self.surface.data.items() if name in self.params} if self.surface else {}
        return found | {name: field.toPlainText() for name, field in self._long.items()}

    def set_value(self, name: str, value: str) -> None:
        if name in self._long:
            self._long[name].setPlainText(value)
        elif self.surface:
            self.surface.update(**{name: value})


WATCHED = Param('folder', 'Folder to watch', 'folder', required=True)


def questions(workflow: Workflow, problems: list[Problem]) -> list[tuple[str, str, list[Param]]]:
    """What a person still has to say: (step id, title, settings). Made from what the check found missing or wrong."""
    asked: dict[str, dict[str, Param]] = {}
    for p in problems:
        if not p.step or not p.param:
            continue
        if p.step == FROM_TRIGGER:
            if p.param == 'folder' and isinstance(workflow.trigger, FileTrigger):
                asked.setdefault(p.step, {})['folder'] = WATCHED
            continue
        capability = CATALOGUE.get(workflow.step(p.step).capability)
        if capability and (param := capability.param(p.param)):
            asked.setdefault(p.step, {})[p.param] = param
    result = []
    for ident, params in asked.items():
        title = 'When a file arrives' if ident == FROM_TRIGGER else workflow.step(ident).title or CATALOGUE[workflow.step(ident).capability].title
        result.append((ident, title, list(params.values())))
    return result


def answered(workflow: Workflow, ident: str, values: dict[str, Any]) -> Workflow:
    """The workflow with some settings filled in."""
    if ident == FROM_TRIGGER:
        return workflow.model_copy(update={'trigger': workflow.trigger.model_copy(update=values)})
    steps = tuple(s.model_copy(update={'params': {**s.params, **values}}) if s.id == ident else s for s in workflow.steps)
    return workflow.model_copy(update={'steps': steps})
