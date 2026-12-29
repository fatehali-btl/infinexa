"""Decides whether a workflow is allowed. The only place that does, for people, the assistant and imports alike."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from infinexa.domain.capabilities import CATALOGUE, OTHER_APP, SEVERITY, UNAVAILABLE, Capability, Param, Risk
from infinexa.domain.engines import LIMITS, remote
from infinexa.domain.workflow import FROM_TRIGGER, FileTrigger, GitTrigger, Owner, RecordTrigger, RunTrigger, ScheduleTrigger, Step, Workflow
from infinexa.kernel.redaction import clean
from infinexa.scheduling import calendar

# [[step]] is the result text of an earlier step, [[step.value]] one of the values it hands on.
MENTION = re.compile(r'\[\[([a-z][a-z0-9_]{0,39})(?:\.([a-z][A-Za-z0-9_]{0,39}))?\]\]')

# [[row.Name]] is a value of the row or file that a step runs for.
ROW = re.compile(r'\[\[row\.([^\[\]\n]{1,60})\]\]')
OF_A_FILE = ('name', 'path', 'folder')


def valid_ref(name: str) -> bool:
    """True for a branch or remote name that Git cannot read as an option or a path."""
    return (
        bool(re.fullmatch(r'[\w][\w./-]*', name))
        and '..' not in name
        and not name.endswith('.')
        and not any(not part or part.startswith('.') or part.endswith('.lock') for part in name.split('/'))
    )


@dataclass(frozen=True)
class Problem:
    """Something to correct. step and param say where, so that a form can ask for exactly that."""

    text: str
    step: str = ''
    param: str = ''
    # An answer that is missing, as opposed to one that is wrong.
    missing: bool = False


class Invalid(ValueError):
    def __init__(self, problems: list[Problem]):
        super().__init__(' '.join(p.text for p in problems))
        self.problems = problems


def problems(workflow: Workflow, *, check_resources: bool = True) -> list[Problem]:
    """Everything that is wrong, not only the first thing."""
    found: list[Problem] = []
    ids = [s.id for s in workflow.steps]
    for ident in {i for i in ids if ids.count(i) > 1}:
        found.append(Problem(f'Two steps are called {ident}.', ident))
    try:
        workflow.ordered()
    except ValueError as error:
        found.append(Problem(str(error)))
    found += _trigger(workflow, check_resources)
    for step in workflow.steps:
        found += _step(workflow, step, check_resources)
    return found


def validate(workflow: Workflow, *, check_resources: bool = True) -> None:
    if found := problems(workflow, check_resources=check_resources):
        raise Invalid(found)


def risks(workflow: Workflow) -> list[Risk]:
    """What the workflow can do, the most serious first."""
    present = {CATALOGUE[s.capability].risk for s in workflow.steps if s.capability in CATALOGUE}
    return [risk for risk in SEVERITY if risk in present]


def owner_for(workflow: Workflow) -> Owner:
    """The engine that a workflow needs. Work on this computer alone never needs n8n."""
    return Owner.N8N if remote(workflow.steps) else workflow.owner


def _trigger(workflow: Workflow, check_resources: bool) -> list[Problem]:
    trigger = workflow.trigger
    if isinstance(trigger, ScheduleTrigger):
        try:
            calendar.fields(trigger.cron)
            calendar.timezone_for(trigger.zone)
        except ValueError as error:
            return [Problem(str(error), FROM_TRIGGER, 'cron')]
    if isinstance(trigger, RunTrigger) and not trigger.workflow:
        return [Problem('Choose the app to follow.', FROM_TRIGGER, 'workflow', missing=True)]
    if isinstance(trigger, RecordTrigger) and not (trigger.app and trigger.entity):
        return [Problem('Choose the records that start this app.', FROM_TRIGGER, 'record', missing=True)]
    if isinstance(trigger, GitTrigger):
        if not trigger.folder:
            return [Problem('Choose the repository to watch.', FROM_TRIGGER, 'folder', missing=True)]
        if not Path(trigger.folder).is_absolute() or (check_resources and not Path(trigger.folder, '.git').exists()):
            return [Problem(f'There is no repository in {trigger.folder}.', FROM_TRIGGER, 'folder')]
        if not valid_ref(trigger.branch):
            return [Problem('The branch to watch is not a valid Git name.', FROM_TRIGGER, 'branch')]
    if isinstance(trigger, FileTrigger):
        if not trigger.folder:
            return [Problem('Choose the folder to watch.', FROM_TRIGGER, 'folder', missing=True)]
        path = Path(trigger.folder)
        if not path.is_absolute() or (check_resources and not path.is_dir()):
            return [Problem(f'The folder to watch does not exist: {trigger.folder}', FROM_TRIGGER, 'folder')]
        if _bad_pattern(trigger.pattern):
            return [Problem('Enter a file name pattern, for example *.xlsx.', FROM_TRIGGER, 'pattern')]
        if trigger.event == 'Deleted file' and any(FROM_TRIGGER in (s.files_from, s.over) for s in workflow.steps):
            return [Problem('A deleted file is gone, so no step can work with it.', FROM_TRIGGER, 'event')]
        for step in workflow.steps:
            # A result that lands in the watched folder would start the workflow again and again.
            target = step.params.get('folder')
            capability = CATALOGUE.get(step.capability)
            if capability and capability.gives_files and capability.needs_files and target and _inside(path, target, trigger.subfolders):
                return [Problem('The destination is inside the watched folder, so it would start itself again.', step.id, 'folder')]
    return []


def _inside(watched: Path, target: str, subfolders: bool) -> bool:
    try:
        place = Path(target).resolve()
        root = watched.resolve()
    except OSError:
        return False
    return place.is_relative_to(root) if subfolders else place == root


def _step(workflow: Workflow, step: Step, check_resources: bool) -> list[Problem]:
    capability = CATALOGUE.get(step.capability)
    if capability is None:
        return [Problem(UNAVAILABLE.get(step.capability, f'“{step.capability}” is not something this application can do.'), step.id)]
    if step.version != capability.version:
        return [Problem(f'{capability.title}: version {step.version} is not supported.', step.id)]
    found = []
    if capability.runs_on == 'n8n' and workflow.owner is not Owner.N8N:
        found.append(Problem(f'{capability.title} needs a connection to n8n.', step.id))
    if step.when in ('found', 'empty'):
        found += _found(workflow, step)
    if not LIMITS[workflow.owner].several_before and len(step.after) > 1:
        found.append(Problem('In n8n a step can follow only one other step.', step.id))
    if step.retries and not capability.repeatable:
        found.append(Problem(f'{capability.title} changes something, so it is never repeated by itself.', step.id, 'retries'))
    found += _over(workflow, step, capability) if step.over else _files(workflow, step, capability)
    for name in step.params.keys() - {p.name for p in capability.params}:
        found.append(Problem(f'{capability.title} has no setting called {name}.', step.id, name))
    for param in capability.params:
        if problem := _value(step.id, capability, param, step.params.get(param.name, param.default), check_resources):
            found.append(problem)
    found += _mentions(workflow, step, capability)
    if not step.over and any(isinstance(v, str) and ROW.search(v) for v in step.params.values()) and not any(s.id == 'row' for s in workflow.steps):
        found.append(Problem(f'{capability.title}: a value of a row can be used only by a step that runs for each row.', step.id, 'over'))
    if not found and check_resources:
        found += _together(step)
    return found


def _found(workflow: Workflow, step: Step) -> list[Problem]:
    if not LIMITS[workflow.owner].on_found:
        return [Problem('In a workflow of n8n a step cannot depend on whether files were found.', step.id, 'when')]
    givers = [CATALOGUE[s.capability].gives_files for s in workflow.steps if s.id in step.after and s.capability in CATALOGUE]
    return [] if givers and all(givers) else [Problem('Only a step that finds or makes files can be asked whether there were any.', step.id, 'when')]


def hands_files(workflow: Workflow, source: str) -> bool:
    """Whether what a step finds are files. One that runs for each file hands on the files that it worked for."""
    if source == FROM_TRIGGER:
        return isinstance(workflow.trigger, FileTrigger)
    giver = next((s for s in workflow.steps if s.id == source), None)
    if giver is None or giver.capability not in CATALOGUE:
        return False
    return CATALOGUE[giver.capability].gives_files or (giver.over not in ('', source) and hands_files(workflow, giver.over))


def values_of(workflow: Workflow, source: str) -> set[str]:
    """The names of the values that each row or file from there has."""
    giver = next((s for s in workflow.steps if s.id == source), None)
    names: set[str] = {*OF_A_FILE} if hands_files(workflow, source) else set()
    if giver is None or giver.capability not in CATALOGUE:
        return names
    if CATALOGUE[giver.capability].gives_rows:
        names |= {c.strip() for c in str(giver.params.get('columns', '')).split(',') if c.strip()}
    if giver.over and giver.over != source:
        names |= values_of(workflow, giver.over) | {o.name for o in CATALOGUE[giver.capability].outputs}
    return names


def _over(workflow: Workflow, step: Step, capability: Capability) -> list[Problem]:
    """A step that runs for each row or file that was found."""
    limits = LIMITS[workflow.owner]
    if not limits.each_row or (capability.runs_on == 'n8n' and not limits.each_row_service):
        return [Problem('In a workflow of n8n a step cannot run for each row that was found.', step.id, 'over')]
    if workflow.owner is Owner.N8N and step.over == FROM_TRIGGER:
        return [Problem('In a workflow of n8n the rows come from a step before it, not from the trigger.', step.id, 'over')]
    if step.capability == OTHER_APP:
        return [Problem('Another app takes nothing from a row, so it cannot run for each of them.', step.id, 'over')]
    if step.over != FROM_TRIGGER and step.over not in step.after:
        return [Problem('A step can run for each row only of the step it follows.', step.id, 'over')]
    names = values_of(workflow, step.over)
    # What a record has is known only with the app that keeps it (persistence/record_starts.py).
    record = step.over == FROM_TRIGGER and isinstance(workflow.trigger, RecordTrigger)
    if not names and not record:
        return [Problem('This step does not find rows or files, so nothing can run for each of them.', step.id, 'over')]
    found = []
    if not step.most:
        found.append(Problem('Say for how many rows this step may run at most.', step.id, 'most', missing=True))
    if capability.needs_files and not hands_files(workflow, step.over):
        found.append(Problem(f'{capability.title} needs files, and these rows are no files.', step.id, 'over'))
    used = {n for v in step.params.values() if isinstance(v, str) for n in ROW.findall(v)}
    if record and not used:
        found.append(Problem(f'{capability.title} uses no value of the record. Insert one, or let it run once for everything.', step.id, 'over'))
    elif not used and not capability.needs_files:
        found.append(Problem(f'{capability.title} would do the same for each row. Use a value of the row, for example [[row.{min(names)}]].', step.id, 'over'))
    found += [Problem(f'{capability.title}: a row has no “{n}”. It has: {", ".join(sorted(names))}.', step.id) for n in sorted(used - names) if not record]
    return found


def _files(workflow: Workflow, step: Step, capability: Capability) -> list[Problem]:
    source = step.files_from
    if not source:
        if capability.needs_files:
            return [Problem(f'{capability.title} needs files from an earlier step or from the trigger.', step.id, 'files_from')]
        return []
    if source == FROM_TRIGGER:
        if not isinstance(workflow.trigger, FileTrigger):
            return [Problem('Only a file trigger hands on files.', step.id, 'files_from')]
        return []
    giver = next((s for s in workflow.steps if s.id == source), None)
    if giver is None or source not in step.after:
        return [Problem('A step can take files only from the step it follows.', step.id, 'files_from')]
    if giver.capability in CATALOGUE and not CATALOGUE[giver.capability].gives_files:
        return [Problem(f'{CATALOGUE[giver.capability].title} does not hand on files.', step.id, 'files_from')]
    return []


def _mentions(workflow: Workflow, step: Step, capability: Capability) -> list[Problem]:
    """A text may contain the result of an earlier step, written as [[step_id]] or [[step_id.value]]."""
    earlier, look = set(), list(step.after)
    known = {s.id: s for s in workflow.steps}
    while look:
        ident = look.pop()
        if ident in known and ident not in earlier:
            earlier.add(ident)
            look += known[ident].after
    found = []
    for name, value in sorted(references(step)):
        giver = CATALOGUE.get(known[name].capability) if name in earlier else None
        if giver is None or giver.runs_on != 'desktop':
            found.append(Problem(f'{capability.title}: [[{name}]] is not an earlier step on this computer.', step.id))
        elif value and (capability.runs_on == 'n8n' or value not in {o.name for o in giver.outputs}):
            found.append(Problem(f'{capability.title}: {giver.title} does not hand on “{value}”.', step.id))
    return found


def references(step: Step) -> set[tuple[str, str]]:
    texts = [v for v in step.params.values() if isinstance(v, str)]
    return {pair for text in texts for pair in MENTION.findall(ROW.sub('', text) if step.over else text)}


def mentions(step: Step) -> set[str]:
    return {name for name, _ in references(step)}


def _bad_pattern(value: str) -> bool:
    return not value.strip() or any(c in value for c in '/\\\0')


def _value(ident: str, capability: Capability, param: Param, value: Any, check_resources: bool) -> Problem | None:
    def wrong(text: str, missing: bool = False) -> Problem:
        return Problem(f'{capability.title}: {text}', ident, param.name, missing)

    if param.required and (value is None or value == '' or value == []):
        return wrong(f'{param.label} is missing.', True)
    match param.kind:
        case 'number':
            if type(value) is not int or not param.low <= value <= param.high:
                return wrong(f'{param.label} must be a whole number from {param.low} to {param.high}.')
        case 'flag':
            if type(value) is not bool:
                return wrong(f'{param.label} must be yes or no.')
        case 'choice':
            if value not in param.options:
                return wrong(f'{param.label} must be one of: {", ".join(param.options)}.')
        case _ if not isinstance(value, str):
            return wrong(f'{param.label} must be text.')
        case _ if '\0' in value or len(value) > 256_000:
            return wrong(f'{param.label} cannot be used.')
        case 'folder':
            path = Path(value)
            if not path.is_absolute() or '..' in path.parts:
                return wrong(f'{param.label} must be a full path.')
            if check_resources and not path.is_dir():
                return wrong(f'{param.label} does not exist: {value}')
        case 'app' | 'program':
            path = Path(value)
            if not path.is_absolute() or path.suffix.lower() in ('.bat', '.cmd') or (check_resources and not path.exists()):
                return wrong(f'{param.label} is not an installed program.')
        case 'pattern' if _bad_pattern(value):
            return wrong('Enter a file name pattern, for example *.pdf.')
        case 'branch':
            if not valid_ref(value):
                return wrong(f'{param.label} is not a valid Git name.')
        case 'url':
            url = urlsplit(value)
            local = url.scheme == 'http' and url.hostname in ('127.0.0.1', 'localhost')
            if not (url.scheme == 'https' or local) or not url.hostname or url.username or url.password:
                return wrong('Use an HTTPS address without a user name or password.')
    # n8n reads text that starts with = or holds {{ }} as code.
    if capability.runs_on == 'n8n' and isinstance(value, str) and (value.startswith('=') or re.search(r'\{\{|\}\}', value)):
        return wrong(f'{param.label} must be plain text. Expressions are not allowed.')
    if param.kind != 'code' and isinstance(value, str) and param.kind not in ('text', 'long_text') and (MENTION.search(value) or ROW.search(value)):
        return wrong(f'{param.label} cannot contain the result of another step.')
    if param.kind != 'code' and isinstance(value, str) and clean(value) != value:
        return wrong(f'{param.label} looks like it contains a password or key. Keep those in Credentials.')
    return None


def _together(step: Step) -> list[Problem]:
    """Rules that look at more than one setting."""
    p = step.params
    if step.capability == 'files.backup' and Path(p['destination']).resolve().is_relative_to(Path(p['folder']).resolve()):
        return [Problem('Keep the copies outside the folder that is copied.', step.id, 'destination')]
    if step.capability == 'git.reverse_merge' and p.get('source', 'main') == p.get('target'):
        return [Problem('Choose two different branches.', step.id, 'target')]
    return []
