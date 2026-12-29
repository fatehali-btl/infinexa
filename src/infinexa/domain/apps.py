"""An automation application: its settings, how they become a workflow, and the interface to operate it.

The definition is data that a person, the assistant or an extension may write. It is checked here before anything uses
it. With the settings that a user entered it builds a Workflow, the only thing that is approved and run. So the
interface can never cause something that the approval did not show.
"""

import re
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict
from pydantic import Field as Entry

from infinexa.domain import data as records
from infinexa.domain import formula
from infinexa.domain.capabilities import CATALOGUE, UNAVAILABLE, WAITING, Capability, Param
from infinexa.domain.engines import remote
from infinexa.domain.validation import MENTION, ROW
from infinexa.domain.workflow import (
    FROM_TRIGGER,
    MOST_FOUND,
    FileTrigger,
    GitTrigger,
    HookTrigger,
    ManualTrigger,
    RecordTrigger,
    RunTrigger,
    ScheduleTrigger,
    Step,
    SystemTrigger,
    Trigger,
    When,
    Workflow,
)
from infinexa.kernel.redaction import clean
from infinexa.scheduling import calendar

FORMAT = 'infinexa-app/1'
# Written up to version 0.4. The content is the same, so it is read as the format of today and stored again under it.
_EARLIER = 'autopilot-app/1'
MOST_ROWS = 40
# How many found rows a step may run for when nobody said.
USUAL_MOST = 50
_NAME = re.compile(r'[a-z][A-Za-z0-9_]{0,39}')

type FieldKind = Literal[
    'text',
    'long_text',
    'code',
    'folder',
    'app',
    'program',
    'files',
    'pattern',
    'branch',
    'number',
    'flag',
    'choice',
    'url',
    'table',
    'schedule',
    'automation',
    'record',
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)


class ShowIf(_Strict):
    input: str
    equals: str | int | bool


class Column(_Strict):
    name: str = Entry(pattern=_NAME.pattern)
    label: str = Entry(min_length=1, max_length=80)
    kind: FieldKind = 'text'
    help: str = Entry(default='', max_length=300)
    default: Any = ''
    required: bool = False
    options: tuple[str, ...] = Entry(default=(), max_length=200)
    low: int = 0
    high: int = 1_000_000
    advanced: bool = False


class Input(Column):
    """A setting of the application. A table has columns, and a step can run once for each of its rows."""

    columns: tuple[Column, ...] = Entry(default=(), max_length=12)
    # Asked for only while another setting has this value.
    show_if: ShowIf | None = None


class FromInput(_Strict):
    input: str


class FromRow(_Strict):
    row: str


type Value = FromInput | FromRow | str | int | bool | None


class AppStep(_Strict):
    id: str = Entry(pattern=r'[a-z][a-z0-9_]{0,29}')
    capability: str
    version: int = 1
    title: str = Entry(default='', max_length=60)
    params: dict[str, Value] = Entry(default_factory=dict)
    # The table whose rows this step runs for. Empty for once.
    each: str = ''
    after: tuple[str, ...] = ()
    when: When = 'success'
    files_from: str = ''
    # The step before whose found rows or files this one runs for, one by one, and for how many at most. Its texts can hold [[row.name]].
    over: str = ''
    most: int = Entry(default=0, ge=0, le=MOST_FOUND)
    timeout: int = Entry(default=600, ge=5, le=14400)
    retries: int = Entry(default=0, ge=0, le=5)


class AppTrigger(_Strict):
    kind: Literal['manual', 'schedule', 'file', 'run', 'hook', 'git', 'system', 'record'] = 'manual'
    # The inputs that hold the schedule, the folder, the branch, the app to follow or the records.
    schedule: str = ''
    folder: str = ''
    branch: str = ''
    follows: str = ''
    record: str = ''
    pattern: str = '*'
    event: Literal['New file', 'Changed file', 'Renamed file', 'Deleted file'] = 'New file'
    result: Literal['success', 'failure', 'any'] = 'success'


class _Block(_Strict):
    title: str = Entry(default='', max_length=80)
    show_if: ShowIf | None = None


class FormBlock(_Block):
    """Fields and editable tables for the settings."""

    component: Literal['form'] = 'form'
    inputs: tuple[str, ...] = Entry(min_length=1, max_length=40)


class TextBlock(_Block):
    component: Literal['text'] = 'text'
    text: str = Entry(max_length=2000)


class ResultsBlock(_Block):
    """What became of each step, live while it runs."""

    component: Literal['results'] = 'results'
    order: Literal['steps', 'failed_first'] = 'steps'
    filter: bool = False
    # Values that steps hand on, shown as columns.
    values: tuple[str, ...] = Entry(default=(), max_length=6)


class SummaryBlock(_Block):
    component: Literal['summary'] = 'summary'


class ChartBlock(_Block):
    """One line for each step over the last runs: a value that it hands on, or how long the runs took."""

    component: Literal['chart'] = 'chart'
    value: str = 'duration'
    kind: Literal['line', 'bar'] = 'line'


class FilesBlock(_Block):
    """The files that the last run made, to open or save."""

    component: Literal['files'] = 'files'


class HistoryBlock(_Block):
    component: Literal['history'] = 'history'
    only: Literal['all', 'problems'] = 'all'


type Block = Annotated[FormBlock | TextBlock | ResultsBlock | SummaryBlock | ChartBlock | FilesBlock | HistoryBlock, Entry(discriminator='component')]


class Tab(_Strict):
    title: str = Entry(min_length=1, max_length=40)
    blocks: tuple[Block, ...] = Entry(max_length=20)


class App(_Strict):
    format: Annotated[Literal['infinexa-app/1'], BeforeValidator(lambda f: FORMAT if f == _EARLIER else f)] = FORMAT
    name: str = Entry(min_length=1, max_length=80)
    description: str = Entry(default='', max_length=2000)
    icon: str = Entry(default='bolt', pattern=r'[a-z_]{1,30}')
    inputs: tuple[Input, ...] = Entry(default=(), max_length=60)
    trigger: AppTrigger = Entry(default_factory=AppTrigger)
    # Empty for an app that only keeps records.
    steps: tuple[AppStep, ...] = Entry(default=(), max_length=30)
    data: records.DataModel | None = None
    on_failure: Literal['stop', 'continue'] = 'stop'
    parallel: int = Entry(default=1, ge=1, le=8)
    view: tuple[Tab, ...] = Entry(default=(), max_length=6)
    # Extensions that the steps need, with the version it was made with.
    extensions: dict[str, str] = Entry(default_factory=dict)

    def input(self, name: str) -> Input | None:
        return next((i for i in self.inputs if i.name == name), None)

    def defaults(self) -> dict[str, Any]:
        return {i.name: ([] if i.default in ('', None) else i.default) if i.kind == 'table' else i.default for i in self.inputs}


class BadApp(ValueError):
    pass


def check(app: App) -> None:
    """Whether the parts of a definition fit together. Says what is wrong in words that a model can use as well."""
    wrong: list[str] = []
    names = [i.name for i in app.inputs]
    wrong += [f'two inputs are called {n}' for n in {n for n in names if names.count(n) > 1}]
    ids = [s.id for s in app.steps]
    wrong += [f'two steps are called {n}' for n in {n for n in ids if ids.count(n) > 1}]
    for item in app.inputs:
        if item.kind == 'table' and not item.columns:
            wrong.append(f'the table {item.name} has no columns')
        if item.kind != 'table' and item.columns:
            wrong.append(f'{item.name} has columns but is no table')
        if any(c.kind in ('table', 'schedule', 'record') for c in item.columns):
            wrong.append(f'a column of {item.name} is itself a table or schedule')
        if item.kind == 'choice' and not item.options:
            wrong.append(f'{item.name} has no options')
        if item.show_if and (item.show_if.input not in names or item.show_if.input == item.name):
            wrong.append(f'{item.name} depends on {item.show_if.input}, which is not another input')
    if app.trigger.kind == 'schedule' and _kind(app, app.trigger.schedule) != 'schedule':
        wrong.append('the trigger needs an input of the kind schedule')
    if app.trigger.kind in ('file', 'git') and _kind(app, app.trigger.folder) != 'folder':
        wrong.append('the trigger needs an input of the kind folder')
    if app.trigger.kind == 'git' and _kind(app, app.trigger.branch) != 'branch':
        wrong.append('the trigger needs an input of the kind branch')
    if app.trigger.kind == 'run' and _kind(app, app.trigger.follows) != 'automation':
        wrong.append('the trigger needs an input of the kind automation')
    if app.trigger.kind == 'record' and _kind(app, app.trigger.record) != 'record':
        wrong.append('the trigger needs an input of the kind record')
    for step in app.steps:
        wrong += _check_step(app, step)
    known = {o.name for s in app.steps if s.capability in CATALOGUE for o in CATALOGUE[s.capability].outputs}
    for block in (b for tab in app.view for b in tab.blocks):
        used = block.inputs if isinstance(block, FormBlock) else ()
        used += (block.show_if.input,) if block.show_if else ()
        wrong += [f'the view shows {n}, which is not an input' for n in used if n not in names]
        if isinstance(block, ChartBlock) and known and block.value != 'duration' and block.value not in known:
            wrong.append(f'the chart shows {block.value}, which no step hands on')
    if not app.steps and app.data is None:
        wrong.append('an app needs steps or records')
    if app.data is not None:
        wrong += records.problems(app.data)
        wrong += [f'records of {f.entity} are taken from the step {f.step}, which does not exist' for f in app.data.feeds if f.step not in ids]
        wrong += _check_feeds(app.data)
    if wrong:
        raise BadApp('; '.join(wrong[:8]) + '.')


def _check_feeds(model: records.DataModel) -> list[str]:
    wrong = []
    for feed in model.feeds:
        entity = model.entity(feed.entity)
        if entity is None:
            wrong.append(f'a step adds records to {feed.entity}, which is not an entity')
            continue
        for name, source in feed.values.items():
            field = entity.field(name)
            if field is None or field.formula or field.kind in ('link', 'person'):
                wrong.append(f'a step cannot fill in {entity.name}.{name}')
            if not re.fullmatch(r'(output|param)\.\w+|status|time', source):
                wrong.append(f'{entity.name}.{name} must come from output.name, param.name, status or time, not {source}')
    return wrong


def _kind(app: App, name: str) -> str:
    found = app.input(name)
    return found.kind if found else ''


def _check_step(app: App, step: AppStep) -> list[str]:
    wrong = []
    table = app.input(step.each) if step.each else None
    if step.each and (table is None or table.kind != 'table'):
        wrong.append(f'step {step.id} runs for each row of {step.each}, which is not a table')
    columns = {c.name for c in table.columns} if table else set()
    for name, value in step.params.items():
        if isinstance(value, FromInput) and _kind(app, value.input) in ('', 'table', 'schedule', 'record'):
            wrong.append(f'{name} of step {step.id} uses {value.input}, which is not a simple input')
        if isinstance(value, FromRow) and value.row not in columns:
            wrong.append(f'{name} of step {step.id} uses the column {value.row}, which does not exist')
    ids = {s.id for s in app.steps}
    wrong += [f'step {step.id} follows {p}, which does not exist' for p in step.after if p not in ids]
    if step.over:
        if step.each:
            wrong.append(f'step {step.id} runs for each row of a table and for each found row, use one of them')
        if step.over not in (*step.after, FROM_TRIGGER):
            wrong.append(f'step {step.id} runs for each row of {step.over}, which it does not follow')
        if not step.most:
            wrong.append(f'step {step.id} runs for each found row and needs most, the number of rows allowed')
        if (rows_of := next((s for s in app.steps if s.id == step.over), None)) and rows_of.each:
            wrong.append(f'step {step.id} cannot run for each row of {step.over}, which runs several times itself')
    giver = next((s for s in app.steps if s.id == step.files_from), None)
    if giver and giver.each and not step.each:
        wrong.append(f'step {step.id} cannot take files from {giver.id}, which runs several times')
    return wrong


def rows(app: App, values: dict[str, Any], table: str) -> list[dict[str, Any]]:
    """The rows that are switched on and not blank."""
    item = app.input(table)
    if item is None:
        return []
    free = [c for c in item.columns if c.default in ('', None)]
    given = [r for r in values.get(table) or [] if isinstance(r, dict) and r.get('on', True)]
    return [r for r in given if any(r.get(c.name) not in ('', None) for c in free or item.columns)]


def build(app: App, values: dict[str, Any]) -> Workflow:
    """The workflow that these settings mean. Incomplete settings give an incomplete workflow, which cannot be approved."""
    values = app.defaults() | values
    made: dict[str, list[str]] = {}
    steps: list[Step] = []
    for step in app.steps:
        if step.each:
            lines = rows(app, values, step.each)[:MOST_ROWS]
            made[step.id] = [f'{step.id}_{n}' for n in range(1, len(lines) + 1)]
        else:
            lines, made[step.id] = [{}], [step.id]
        for n, (ident, row) in enumerate(zip(made[step.id], lines, strict=True)):
            same = [p for p in step.after if _each(app, p) and _each(app, p) == step.each]
            after = tuple(i for p in step.after for i in ([made.get(p, [])[n]] if p in same else made.get(p, [])))
            source = step.files_from
            if source in made:
                source = made[source][n] if _each(app, source) else source
            params = {k: v for k, v in ((k, _value(v, values, row, made, n)) for k, v in step.params.items()) if v is not None}
            steps.append(
                Step(
                    id=ident, capability=step.capability, version=step.version, title=_title(app, step, row), params=params,
                    after=after, when=step.when, files_from=source, timeout=step.timeout, retries=step.retries,
                    over=step.over, most=step.most if step.over else 0,
                )
            )  # fmt: skip
    if not steps:
        raise BadApp('Fill in at least one row first.')
    return Workflow(
        name=app.name, description=app.description, trigger=_trigger(app, values), steps=tuple(steps), on_failure=app.on_failure, parallel=app.parallel
    )


def _each(app: App, ident: str) -> str:
    return next((s.each for s in app.steps if s.id == ident), '')


def _title(app: App, step: AppStep, row: dict) -> str:
    base = step.title or (CATALOGUE[step.capability].title if step.capability in CATALOGUE else step.capability)
    if not row:
        return base
    table = app.input(step.each)
    first = next((str(row[c.name]) for c in table.columns if row.get(c.name) not in ('', None)), '') if table else ''
    return f'{base}: {re.split(r"[\\/]", first.rstrip("\\/"))[-1]}'[:80]


def _value(value: Any, values: dict, row: dict, made: dict[str, list[str]], n: int) -> Any:
    if isinstance(value, FromInput):
        return values.get(value.input)
    if isinstance(value, FromRow):
        return row.get(value.row)
    if isinstance(value, str):

        def spread(match: re.Match[str]) -> str:
            idents = made.get(match[1])
            if idents is None:
                return match[0]
            part = f'.{match[2]}' if match[2] else ''
            return '\n'.join(f'[[{i}{part}]]' for i in idents)

        return MENTION.sub(spread, value)
    return value


def _trigger(app: App, values: dict[str, Any]) -> Any:
    if app.trigger.kind == 'schedule':
        given = values.get(app.trigger.schedule) or {}
        if not given.get('on', True):
            return ManualTrigger()
        return ScheduleTrigger(cron=given.get('cron', ''), zone=given.get('zone', ''), missed=given.get('missed', 'run_once'))
    if app.trigger.kind == 'file':
        return FileTrigger(folder=str(values.get(app.trigger.folder) or ''), pattern=app.trigger.pattern, event=app.trigger.event)
    if app.trigger.kind == 'git':
        return GitTrigger(folder=str(values.get(app.trigger.folder) or ''), branch=str(values.get(app.trigger.branch) or ''))
    if app.trigger.kind == 'run':
        return RunTrigger(workflow=str(values.get(app.trigger.follows) or ''), result=app.trigger.result)
    if app.trigger.kind == 'record':
        return record_start(values.get(app.trigger.record))
    if app.trigger.kind == 'hook':
        return HookTrigger()
    if app.trigger.kind == 'system':
        return SystemTrigger()
    return ManualTrigger()


def record_start(value: Any) -> RecordTrigger:
    return RecordTrigger.model_validate(value) if isinstance(value, dict) else RecordTrigger()


class Gap(_Strict):
    """An answer that is still missing. The interface asks for exactly these."""

    input: str
    label: str
    row: int | None = None
    column: str = ''


def asked(app: App, values: dict[str, Any], item: Input) -> bool:
    """Whether a setting is of interest now. One that depends on a hidden one is hidden as well."""
    if item.show_if is None:
        return True
    other = app.input(item.show_if.input)
    return values.get(item.show_if.input) == item.show_if.equals and (other is None or other.show_if is None or asked(app, values, other))


def gaps(app: App, values: dict[str, Any]) -> list[Gap]:
    values = app.defaults() | values
    found = []
    needed = {s.each for s in app.steps if s.each}
    for item in app.inputs:
        value = values.get(item.name)
        if not asked(app, values, item):
            continue
        if item.kind == 'table':
            filled = rows(app, values, item.name)
            if not filled and item.name in needed:
                found.append(Gap(input=item.name, label=item.label))
            found += [
                Gap(input=item.name, label=f'{c.label}, row {n + 1}', row=n, column=c.name)
                for n, row in enumerate(value or []) if row in filled
                for c in item.columns if c.required and row.get(c.name, c.default) in ('', None)
            ]  # fmt: skip
        elif item.required and value in ('', None, []):
            found.append(Gap(input=item.name, label=item.label))
    return found


def clean_values(app: App, given: dict[str, Any]) -> dict[str, Any]:
    """Settings of the right kinds. What does not belong to the application is refused."""
    known = {i.name: i for i in app.inputs}
    if extra := given.keys() - known.keys():
        raise BadApp(f'Unknown settings: {", ".join(sorted(extra))}.')
    done = app.defaults()
    for name, value in given.items():
        item = known[name]
        if item.kind == 'table':
            if not isinstance(value, list) or len(value) > MOST_ROWS or not all(isinstance(r, dict) for r in value):
                raise BadApp(f'{item.label}: use at most {MOST_ROWS} rows.')
            columns = {c.name: c for c in item.columns}
            if any(r.keys() - columns.keys() - {'on'} for r in value):
                raise BadApp(f'{item.label} has an unknown column.')
            done[name] = [{'on': bool(r.get('on', True)), **{c: _single(columns[c], r.get(c, columns[c].default)) for c in columns}} for r in value]
        elif item.kind == 'schedule':
            if not isinstance(value, dict) or value.keys() - {'on', 'cron', 'zone', 'missed'}:
                raise BadApp(f'{item.label} is not a schedule.')
            done[name] = {'on': True, 'zone': '', 'missed': 'run_once'} | value
            calendar.fields(done[name].get('cron', ''))
            calendar.timezone_for(done[name]['zone'])
        elif item.kind == 'record':
            try:
                start = RecordTrigger.model_validate(value or {})
                if start.condition:
                    formula.parse(start.condition)
            except ValueError as error:
                text = str(error) if isinstance(error, formula.FormulaError) else 'this is not a choice of records.'
                raise BadApp(f'{item.label}: {text}') from error
            done[name] = start.model_dump(exclude={'kind'}, exclude_defaults=True) if start.app else ''
        else:
            done[name] = _single(item, value)
    return done


def _single(item: Column, value: Any) -> Any:
    if value is None:
        return item.default
    if item.kind == 'number':
        if type(value) is not int and not (isinstance(value, float) and value.is_integer()):
            raise BadApp(f'{item.label} must be a whole number.')
        return int(value)
    if item.kind == 'flag':
        if type(value) is not bool:
            raise BadApp(f'{item.label} must be yes or no.')
        return value
    if not isinstance(value, str):
        raise BadApp(f'{item.label} must be text.')
    if item.kind == 'folder' and re.match(r'~[/\\]', value):
        return str(Path.home() / value[2:])
    return value.strip() if item.kind != 'code' else value


# Making a definition from a plan. The assistant and the built-in composer say what should happen. What the user has to
# decide, and the interface for it, follow from the capabilities themselves, so no screen is made by hand.


class PlanStep(_Strict):
    id: str = Entry(default='', max_length=30)
    capability: str
    params: dict[str, Any] = Entry(default_factory=dict)
    # One set of settings for each thing to work on.
    items: tuple[dict[str, Any], ...] = Entry(default=(), max_length=MOST_ROWS)
    several: bool = False
    after: tuple[str, ...] | None = None
    when: When = 'success'
    over: str = ''
    most: int = Entry(default=0, ge=0, le=MOST_FOUND)
    title: str = Entry(default='', max_length=60)


class Plan(_Strict):
    name: str = Entry(default='New app', max_length=80)
    description: str = Entry(default='', max_length=2000)
    trigger: Trigger = Entry(default_factory=ManualTrigger)
    steps: tuple[PlanStep, ...] = Entry(min_length=1, max_length=20)
    # What the request wants to see besides the results.
    charts: tuple[str, ...] = ()
    failed_first: bool = False


def design(plan: Plan) -> tuple[App, dict[str, Any]]:
    """The application for a plan, and the settings that the plan already contains."""
    inputs: list[Input] = []
    values: dict[str, Any] = {}
    steps: list[AppStep] = []
    trigger = AppTrigger()
    files = ''  # The step or trigger whose files the next step can take.
    if isinstance(plan.trigger, ScheduleTrigger):
        inputs.append(Input(name='schedule', label='When it runs', kind='schedule', required=True))
        values['schedule'] = {'on': True, 'cron': plan.trigger.cron, 'zone': plan.trigger.zone, 'missed': plan.trigger.missed}
        trigger = AppTrigger(kind='schedule', schedule='schedule')
    elif isinstance(plan.trigger, FileTrigger):
        label = 'Folder where emails are saved as .eml files' if plan.trigger.pattern == '*.eml' else 'Folder to watch'
        inputs.append(Input(name='watched', label=label, kind='folder', required=True))
        values['watched'] = plan.trigger.folder
        trigger = AppTrigger(kind='file', folder='watched', pattern=plan.trigger.pattern, event=plan.trigger.event)
        files = FROM_TRIGGER if plan.trigger.event != 'Deleted file' else ''
    elif not isinstance(plan.trigger, ManualTrigger):
        trigger, more, given = _starts(plan.trigger)
        inputs += more
        values |= given
    used: set[str] = {i.name for i in inputs}

    def fresh(name: str, prefix: str) -> str:
        name = name if name not in used else f'{prefix}_{name}'[:40]
        while name in used:
            name = f'{name[:37]}_2'
        used.add(name)
        return name

    icon = 'bolt'
    shared: dict[str, str] = {}
    asked_by: dict[str, str] = {}
    needs: dict[str, str] = {}
    previous = ''
    for n, planned in enumerate(plan.steps, 1):
        capability = CATALOGUE.get(planned.capability)
        if capability is None:
            raise BadApp(UNAVAILABLE.get(planned.capability, f'There is no capability called {planned.capability}'))
        if n == 1:
            icon = capability.icon
        if capability.extension:
            needs[capability.extension] = capability.fingerprint.partition(' ')[0]
        ident = planned.id or re.sub(r'\W', '_', capability.id.split('.')[-1].split('/')[-1].lower())[:24]
        if any(s.id == ident for s in steps):
            ident = f'{ident[:20]}_{n}'
        many = planned.several or len(planned.items) > 1
        params: dict[str, Any] = {}
        lines = [dict(i) for i in planned.items]
        given = planned.params | (lines[0] if len(lines) == 1 and not many else {})
        if many:
            columns = [_column(p) for p in capability.params if not p.advanced]
            table = fresh(_table_name(capability), ident)
            inputs.append(Input(name=table, label=capability.many or 'Items', kind='table', required=True, columns=tuple(columns)))
            values[table] = [{'on': True, **{c.name: line.get(c.name, planned.params.get(c.name, c.default)) for c in columns}} for line in lines]
            params = {c.name: FromRow(row=c.name) for c in columns}
        else:
            table = ''
        for p in capability.params:
            if p.name in params:
                continue
            value = given.get(p.name, p.default)
            if isinstance(value, str) and (MENTION.search(value) or ROW.search(value)):
                params[p.name] = value  # How results travel is part of the workflow and not a question.
                continue
            # Steps of one extension that ask for the same folder mean the same one.
            twin = next((i for i in inputs if p.kind == 'folder' and i.label == p.label and shared.get(i.name) == capability.extension != ''), None)
            if twin:
                params[p.name] = FromInput(input=twin.name)
                continue
            name = fresh(p.name, ident)
            shared[name] = capability.extension
            asked_by[name] = planned.title or capability.title
            inputs.append(Input(**_column(p).model_dump(exclude={'name'}), name=name))
            values[name] = value
            params[p.name] = FromInput(input=name)
        after = planned.after if planned.after is not None else (previous,) if previous else ()
        source = ''
        if capability.needs_files and not planned.over:
            givers = [s.id for s in steps if s.id in after and CATALOGUE[s.capability].gives_files]
            source = givers[-1] if givers else files
            if not source:
                raise BadApp(f'{capability.title} needs files from an earlier step or from a file that arrives')
        limit = 14400 if capability.id in WAITING else 600
        steps.append(
            AppStep(
                id=ident, capability=capability.id, version=capability.version, title=planned.title, params=params, each=table, after=after,
                when=planned.when, files_from=source, timeout=limit, over=planned.over, most=planned.most or (USUAL_MOST if planned.over else 0),
            )
        )  # fmt: skip
        previous = ident
    several = any(s.each for s in steps)
    # Two fields with one name could not be told apart.
    labels = [i.label for i in inputs]
    inputs = [i.model_copy(update={'label': f'{i.label} ({asked_by[i.name]})'[:80]}) if labels.count(i.label) > 1 and i.name in asked_by else i for i in inputs]
    app = App(
        name=plan.name, description=plan.description, icon=icon, inputs=tuple(inputs), trigger=trigger, steps=tuple(steps),
        on_failure='continue' if several else 'stop', parallel=3 if several else 1, extensions=needs,
    )  # fmt: skip
    app = app.model_copy(update={'view': layout(app, plan)})
    check(app)
    return app, clean_values(app, values)


def _column(p: Param) -> Column:
    return Column(
        name=p.name, label=p.label, kind=p.kind, default=p.default, required=p.required, options=p.options, low=p.low, high=p.high, advanced=p.advanced
    )


def _table_name(capability: Capability) -> str:
    return re.sub(r'\W', '', (capability.many or 'items').lower()) or 'items'


def layout(app: App, plan: Plan | None = None) -> tuple[Tab, ...]:
    """An interface that fits what the application does."""
    from infinexa.domain.capabilities import Risk

    capabilities = [CATALOGUE[s.capability] for s in app.steps if s.capability in CATALOGUE]
    numbers = [o.name for c in capabilities for o in c.outputs if o.kind == 'number']
    shown = tuple(dict.fromkeys(o.name for c in capabilities for o in c.outputs if o.name not in ('text', 'key')))[:6]
    overview: list[Any] = [SummaryBlock()]
    overview.append(
        ResultsBlock(title='Results', filter=any(s.each for s in app.steps), values=shown, order='failed_first' if plan and plan.failed_first else 'steps')
    )
    charts = plan.charts if plan else ()
    if 'ms' in numbers and 'ms' not in charts:
        charts = ('ms', *charts)
    overview += [ChartBlock(title=_chart_title(app, c), value=c) for c in charts]
    if any(c.gives_files and c.risk is not Risk.READ for c in capabilities):
        overview.append(FilesBlock(title='Files'))
    first = [i.name for i in app.inputs if i.kind == 'table']
    when = trigger_inputs(app.trigger)
    plain = [i.name for i in app.inputs if i.name not in first and i.name not in when and not i.advanced]
    more = [i.name for i in app.inputs if i.advanced and i.name not in first]
    setup: list[Any] = [FormBlock(title=app.input(n).label, inputs=(n,)) for n in first]  # type: ignore[union-attr]
    if plain:
        setup.append(FormBlock(title='Settings', inputs=tuple(plain)))
    if when:
        setup.append(FormBlock(title='When it runs', inputs=tuple(when)))
    if more:
        setup.append(FormBlock(title='More options', inputs=tuple(more)))
    history = HistoryBlock(title='Failures' if 'ms' in numbers else 'Earlier runs', only='problems' if 'ms' in numbers else 'all')
    tabs = [Tab(title='Overview', blocks=tuple(overview))]
    if setup:
        tabs.append(Tab(title='Setup', blocks=tuple(setup)))
    return (*tabs, Tab(title='History', blocks=(history,)))


def _chart_title(app: App, value: str) -> str:
    if value == 'duration':
        return 'How long it took'
    for step in app.steps:
        for o in CATALOGUE[step.capability].outputs if step.capability in CATALOGUE else ():
            if o.name == value:
                return o.label
    return value


# Editing step by step. The technical view and the composer use the same functions, so both give a sound definition.


def trigger_inputs(trigger: AppTrigger) -> list[str]:
    return [n for n in (trigger.schedule, trigger.follows, trigger.record, trigger.folder, trigger.branch) if n]


def _starts(trigger: Any) -> tuple[AppTrigger, list[Input], dict[str, Any]]:
    """The settings that a start other than a schedule or a file needs."""
    if isinstance(trigger, GitTrigger):
        inputs = [
            Input(name='watched', label='Repository to watch', kind='folder', required=True),
            Input(name='watched_branch', label='Branch to watch', kind='branch', required=True, default='main'),
        ]
        return AppTrigger(kind='git', folder='watched', branch='watched_branch'), inputs, {'watched': trigger.folder, 'watched_branch': trigger.branch}
    if isinstance(trigger, RunTrigger):
        inputs = [Input(name='follows', label='App to follow', kind='automation', required=True)]
        return AppTrigger(kind='run', follows='follows', result=trigger.result), inputs, {'follows': trigger.workflow}
    if isinstance(trigger, RecordTrigger):
        inputs = [Input(name='records', label='What starts it', kind='record', required=True)]
        chosen = trigger.model_dump(exclude={'kind'}, exclude_defaults=True) if trigger.app else ''
        return AppTrigger(kind='record', record='records'), inputs, {'records': chosen}
    return AppTrigger(kind=trigger.kind), [], {}


STARTS: dict[str, Any] = {
    'manual': ManualTrigger(), 'schedule': ScheduleTrigger(cron='0 9 * * *'), 'file': FileTrigger(folder=''), 'run': RunTrigger(), 'hook': HookTrigger(),
    'git': GitTrigger(), 'system': SystemTrigger(), 'record': RecordTrigger(),
}  # fmt: skip


def with_trigger(app: App, values: dict[str, Any], start: Any) -> tuple[App, dict[str, Any]]:
    """The same application with another start. The settings of the old one go, those of the new one come."""
    if any(s.files_from == FROM_TRIGGER for s in app.steps) and not (isinstance(start, FileTrigger) and start.event != 'Deleted file'):
        raise BadApp('A step works with the files that arrive, so this app has to start with a file.')
    if app.trigger.kind == 'record' and start.kind != 'record' and any(s.over == FROM_TRIGGER for s in app.steps):
        raise BadApp('A step uses the values of the record that starts this app. Change that step first.')
    old = set(trigger_inputs(app.trigger))
    used = {v.input for s in app.steps for v in s.params.values() if isinstance(v, FromInput)}
    kept = tuple(i for i in app.inputs if i.name not in old - used)
    if isinstance(start, ScheduleTrigger):
        added = [Input(name='schedule', label='When it runs', kind='schedule', required=True)]
        given: dict[str, Any] = {'schedule': {'on': True, 'cron': start.cron, 'zone': start.zone, 'missed': start.missed}}
        trigger = AppTrigger(kind='schedule', schedule='schedule')
    elif isinstance(start, FileTrigger):
        added = [Input(name='watched', label='Folder to watch', kind='folder', required=True)]
        given = {'watched': start.folder}
        trigger = AppTrigger(kind='file', folder='watched', pattern=start.pattern, event=start.event)
    else:
        trigger, added, given = _starts(start)
    if clash := {i.name for i in added} & {i.name for i in kept}:
        raise BadApp(f'This app already has a setting called {sorted(clash)[0]}.')
    tabs = [_without(t, old - used) for t in app.view]
    if added:
        block = FormBlock(title='When it runs', inputs=tuple(i.name for i in added))
        at = next((n for n, t in enumerate(tabs) if t.title == 'Setup'), None)
        if at is None:
            tabs.insert(1, Tab(title='Setup', blocks=(block,)))
        else:
            tabs[at] = tabs[at].model_copy(update={'blocks': (*tabs[at].blocks, block)})
    made = app.model_copy(update={'inputs': (*added, *kept), 'trigger': trigger, 'view': tuple(t for t in tabs if t.blocks)})
    check(made)
    names = {i.name for i in made.inputs}
    return made, {k: v for k, v in values.items() if k in names} | given


def _without(tab: Tab, names: set[str]) -> Tab:
    blocks = []
    for block in tab.blocks:
        if isinstance(block, FormBlock) and names & set(block.inputs):
            left = tuple(n for n in block.inputs if n not in names)
            if not left:
                continue
            blocks.append(block.model_copy(update={'inputs': left}))
        else:
            blocks.append(block)
    return tab.model_copy(update={'blocks': tuple(blocks)})


def with_step(app: App, values: dict[str, Any], capability: str, after: tuple[str, ...], texts: str = '', limit: int = 600) -> tuple[App, dict[str, Any], str]:
    """One more step. texts is what a long text says at first, usually the results of earlier steps."""
    c = CATALOGUE.get(capability)
    if c is None:
        raise BadApp(UNAVAILABLE.get(capability, f'There is no capability called {capability}.'))
    base = re.sub(r'\W', '_', c.id.split('/')[-1].replace('.', '_').lower())[:24]
    ids = {s.id for s in app.steps}
    ident = next(i for i in (base, *(f'{base}_{n}' for n in range(2, 60))) if i not in ids)
    inputs, params, names = list(app.inputs), {}, {i.name for i in app.inputs}
    for p in c.params:
        if texts and p.kind == 'long_text' and (p.required or p.name in ('text', 'description')):
            params[p.name] = texts
            continue
        name = next(n for n in (p.name, f'{ident}_{p.name}'[:40], *(f'{ident}_{p.name}'[:37] + f'_{k}' for k in range(2, 60))) if n not in names)
        names.add(name)
        inputs.append(Input(**_column(p).model_dump(exclude={'name', 'label'}), name=name, label=f'{c.title}: {p.label}'[:80]))
        params[p.name] = FromInput(input=name)
    source = ''
    if c.needs_files:
        givers = [s.id for s in app.steps if s.id in after and s.capability in CATALOGUE and CATALOGUE[s.capability].gives_files and not s.each]
        source = givers[-1] if givers else FROM_TRIGGER if app.trigger.kind == 'file' and app.trigger.event != 'Deleted file' else ''
        if not source:
            raise BadApp(f'{c.title} needs files from the step before it or from a file that arrives.')
    limit = 14400 if c.id in WAITING else limit
    step = AppStep(id=ident, capability=c.id, version=c.version, params=params, after=after, files_from=source, timeout=limit)
    added = tuple(i.name for i in inputs[len(app.inputs) :])
    view = app.view
    if added:
        view = _shown(view, FormBlock(title=c.title, inputs=added))
    extensions = app.extensions | ({c.extension: c.fingerprint.partition(' ')[0]} if c.extension else {})
    made = app.model_copy(update={'inputs': tuple(inputs), 'steps': (*app.steps, step), 'extensions': extensions, 'view': view})
    check(made)
    return made, values, ident


def with_setting(app: App, values: dict[str, Any], step: str, param: str) -> tuple[App, dict[str, Any]]:
    """A value of a step becomes a field that the user fills in. What it was is the first answer."""
    found = next((s for s in app.steps if s.id == step), None)
    p = next((p for p in CATALOGUE[found.capability].params if p.name == param), None) if found and found.capability in CATALOGUE else None
    if found is None or p is None:
        raise BadApp('This setting does not exist.')
    if isinstance(found.params.get(param), FromInput):
        return app, values
    names, c = {i.name for i in app.inputs}, CATALOGUE[found.capability]
    name = next(n for n in (param, f'{step}_{param}'[:40], *(f'{step}_{param}'[:37] + f'_{k}' for k in range(2, 60))) if n not in names)
    made = Input(**_column(p).model_dump(exclude={'name', 'label'}), name=name, label=f'{found.title or c.title}: {p.label}'[:80])
    was = found.params.get(param)
    if was is not None and not isinstance(was, FromRow):
        values = values | {name: was}
    steps = tuple(s.model_copy(update={'params': s.params | {param: FromInput(input=name)}}) if s.id == step else s for s in app.steps)
    changed = app.model_copy(update={'inputs': (*app.inputs, made), 'steps': steps, 'view': _shown(app.view, FormBlock(title=c.title, inputs=(name,)))})
    check(changed)
    return changed, values


# What names a place or somebody, also in the middle of a text.
_PERSONAL_KINDS = frozenset({'folder', 'app', 'files', 'program', 'url', 'automation', 'table', 'record'})
_PERSONAL = re.compile(r'(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\\w|https?://|\w@\w')


def _personal(kind: str, value: Any) -> bool:
    return bool(value) and (kind in _PERSONAL_KINDS or (isinstance(value, str) and bool(_PERSONAL.search(value))))


def without_settings(app: App) -> App:
    """The same app for somebody else. What names a folder, an address or a person is asked again instead of being handed on."""
    for step in app.steps:
        kinds = {p.name: p.kind for p in CATALOGUE[step.capability].params} if step.capability in CATALOGUE else {}
        for name, value in step.params.items():
            # A mention of an earlier step is no setting.
            if isinstance(value, str) and name in kinds and not value.startswith('{{') and _personal(kinds[name], value):
                app, _ = with_setting(app, {}, step.id, name)
    blank = tuple(i.model_copy(update={'default': ''}) if _personal(i.kind, i.default) else i for i in app.inputs)
    return app.model_copy(update={'inputs': blank})


def _shown(view: tuple[Tab, ...], block: FormBlock) -> tuple[Tab, ...]:
    if any(t.title == 'Setup' for t in view):
        return tuple(t.model_copy(update={'blocks': (*t.blocks, block)}) if t.title == 'Setup' else t for t in view)
    return (*view, Tab(title='Setup', blocks=(block,)))


def without_step(app: App, values: dict[str, Any], ident: str) -> tuple[App, dict[str, Any]]:
    """The application without a step. What followed it follows the steps before it, and its own settings go with it."""
    gone = next((s for s in app.steps if s.id == ident), None)
    if gone is None:
        raise BadApp('This step does not exist.')
    if len(app.steps) == 1 and app.data is None:
        raise BadApp('An app needs at least one step.')
    if user := next(
        (s for s in app.steps if ident in (s.files_from, s.over) or any(isinstance(v, str) and ident in _mentioned(v) for v in s.params.values())), None
    ):
        raise BadApp(f'“{user.title or CATALOGUE[user.capability].title}” uses the result of this step. Change that first.')
    left = []
    for step in app.steps:
        if step.id != ident:
            after = tuple(dict.fromkeys(q for p in step.after for q in (gone.after if p == ident else (p,))))
            left.append(step.model_copy(update={'after': after}))
    still = {v.input for s in left for v in s.params.values() if isinstance(v, FromInput)} | {s.each for s in left} | set(trigger_inputs(app.trigger))
    own = {v.input for v in gone.params.values() if isinstance(v, FromInput)} | ({gone.each} if gone.each else set())
    lost = {n for n in own - still if not any(i.show_if and i.show_if.input == n for i in app.inputs)}
    made = app.model_copy(update={
        'steps': tuple(left), 'inputs': tuple(i for i in app.inputs if i.name not in lost),
        'view': tuple(t for t in (_without(t, lost) for t in app.view) if t.blocks),
    })  # fmt: skip
    check(made)
    return made, {k: v for k, v in values.items() if k not in lost}


def _mentioned(text: str) -> set[str]:
    return {name for name, _ in MENTION.findall(text)}


def differences(old: tuple[App, dict], new: tuple[App, dict]) -> list[str]:
    """What changed, in words."""
    a, b = old[0], new[0]
    found = []
    if a.name != b.name:
        found.append(f'Name: {a.name} → {b.name}')
    if a.data != b.data:
        if a.data is None or b.data is None:
            found.append('It now keeps records.' if b.data else 'It no longer keeps records.')
        else:
            found += records.migrate(a.data, b.data, [])[1].lines
    before, after = {s.id: s for s in a.steps}, {s.id: s for s in b.steps}

    def called(step: AppStep) -> str:
        return step.title or (CATALOGUE[step.capability].title if step.capability in CATALOGUE else step.capability)

    found += [f'New step: {called(after[i])}' for i in after if i not in before]
    found += [f'Removed step: {called(before[i])}' for i in before if i not in after]
    labels = {i.name: i.label for i in (*a.inputs, *b.inputs)}
    for i in after:
        if i in before and after[i] != before[i]:
            what = '; '.join(_changed_in(before[i], after[i], labels))
            found.append(f'Changed step: {called(after[i])}' + (f' ({what})' if what else ''))
    x, y = a.defaults() | old[1], b.defaults() | new[1]
    for name in dict.fromkeys((*x, *y)):
        if name in x and name in y and x[name] != y[name]:
            found.append(f'{labels[name]}: {_short(x[name])} → {_short(y[name])}')
        elif name in y and name not in x:
            found.append(f'New setting: {labels[name]}')
        elif name in x and name not in y:
            found.append(f'Removed setting: {labels[name]}')
    if a.view != b.view:
        one = [b2.model_dump() for t in a.view for b2 in t.blocks]
        two = [b2 for t in b.view for b2 in t.blocks]
        for block in two:
            if block.model_dump() not in one:
                found.append(f'Interface: {block.title or block.component} added or changed')
        if len(two) < len(one):
            found.append('Interface: a part was removed')
    if a.trigger != b.trigger:
        found.append('When it starts')
    if (a.on_failure, a.parallel) != (b.on_failure, b.parallel):
        found.append('How steps depend on each other')
    if remote(a.steps) != remote(b.steps):
        found.append('It runs in n8n now, and no longer on this computer.' if remote(b.steps) else 'It runs on this computer now, and no longer in n8n.')
    return found


def plan_from(workflow: Workflow) -> Plan:
    """A plan for a workflow that a model or a template wrote. Equal steps side by side become one step for several items."""
    groups: list[list[Step]] = []
    for step in workflow.steps:
        last = groups[-1] if groups else None
        if (
            last
            and last[0].capability == step.capability
            and last[0].after == step.after
            and last[0].when == step.when
            and not (last[0].over or step.over)
            and CATALOGUE[step.capability].many
        ):
            last.append(step)
        else:
            groups.append([step])
    head = {s.id: g[0].id for g in groups for s in g}
    steps = []
    for group in groups:
        first = group[0]
        known = {p.name for p in CATALOGUE[first.capability].params} if first.capability in CATALOGUE else set()
        items = tuple({k: v for k, v in s.params.items() if k in known} for s in group)
        steps.append(
            PlanStep(
                id=first.id[:30], capability=first.capability, params=items[0], items=items if len(items) > 1 else (), when=first.when,
                after=tuple(dict.fromkeys(head[p][:30] for p in first.after)), title=first.title[:60] if len(items) == 1 else '',
                over=head.get(first.over, first.over)[:30], most=first.most,
            )
        )  # fmt: skip
    return Plan(name=workflow.name[:80], description=workflow.description[:2000], trigger=workflow.trigger, steps=tuple(steps))


def patched(app: App, values: dict[str, Any], old: Workflow, new: Workflow) -> tuple[App, dict[str, Any]] | None:
    """The app with the settings that differ between two forms of its workflow, and nothing else touched.

    None when steps came, went or changed their kind, or when it starts otherwise. The app is then designed anew.
    """
    if any(s.each for s in app.steps) or [(s.id, s.capability) for s in old.steps] != [(s.id, s.capability) for s in new.steps]:
        return None
    if old.trigger != new.trigger:
        return None
    given = dict(values)
    asked: dict[str, Any] = {}
    steps = []
    for step, before, after in zip(app.steps, old.steps, new.steps, strict=True):
        params = dict(step.params)
        for name, value in after.params.items():
            if value == before.params.get(name):
                continue
            place = params.get(name)
            if not isinstance(place, FromInput):
                params[name] = value
            elif asked.setdefault(place.input, value) != value:
                return None  # Two steps share the field and would now need different values.
            else:
                given[place.input] = value
        # Only what the new form says. What it leaves out stays as it was.
        more = {k: getattr(after, k) for k in ('after', 'when', 'files_from', 'over', 'most', 'timeout', 'retries', 'title') if k in after.model_fields_set}
        # The title in a workflow is filled in, so an unchanged one stays empty here.
        if more.get('title') in ('', before.title):
            more.pop('title', None)
        steps.append(step.model_copy(update={'params': params, **more}))
    # A shared field changes for every step that uses it, so each of them must have asked for the same.
    for step, before, after in zip(app.steps, old.steps, new.steps, strict=True):
        for name, place in step.params.items():
            if isinstance(place, FromInput) and place.input in asked and after.params.get(name, before.params.get(name)) != asked[place.input]:
                return None
    how = {k: getattr(new, k) for k in ('name', 'description', 'on_failure', 'parallel') if k in new.model_fields_set}
    made = app.model_copy(update={'steps': tuple(steps), **how})
    check(made)
    return made, clean_values(made, given)


def _changed_in(old: AppStep, new: AppStep, labels: dict[str, str]) -> list[str]:
    """Which settings of a step differ, with both values where they are short."""

    def said(value: Any) -> str:
        if isinstance(value, FromInput):
            return f'“{labels.get(value.input, value.input)}”'
        if isinstance(value, FromRow):
            return f'column {value.row}'
        text = 'nothing' if value in ('', None) else ' '.join(_short(value).split())
        return text if len(text) <= 80 else text[:80] + '…'

    found = []
    if old.capability != new.capability:
        return ['does something else']
    if old.title != new.title:
        found.append(f'name: {said(old.title)} → {said(new.title)}')
    names = {p.name: p.label for p in CATALOGUE[new.capability].params} if new.capability in CATALOGUE else {}
    for name in dict.fromkeys((*old.params, *new.params)):
        x, y = old.params.get(name), new.params.get(name)
        if x != y:
            found.append(f'{names.get(name, name)}: {said(x)} → {said(y)}')
    if old.timeout != new.timeout:
        found.append(f'longest time: {old.timeout} → {new.timeout} seconds')
    if old.retries != new.retries:
        found.append(f'tries again: {old.retries} → {new.retries} times')
    if old.over == new.over and old.most != new.most:
        found.append(f'at most: {old.most} → {new.most} rows')
    if (old.after, old.when, old.files_from, old.each, old.over) != (new.after, new.when, new.files_from, new.each, new.over):
        found.append('when and for what it runs')
    return found


def _short(value: Any) -> str:
    if isinstance(value, list):
        return f'{len(value)} rows'
    if isinstance(value, dict) and 'entity' in value:
        return ' '.join(str(value[k]) for k in ('app', 'entity', 'event', 'state', 'field', 'condition') if value.get(k))
    if isinstance(value, dict):
        if not value.get('on', True):
            return 'off'
        try:
            return calendar.in_words(value.get('cron', ''))
        except ValueError:
            return str(value.get('cron', ''))
    # Hidden before it is cut, because a part of a password is not recognised.
    return clean(str(value))[:60] if value not in ('', None) else 'empty'
