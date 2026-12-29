"""What the screens may ask for. They reach data, engines and secrets only through this."""

import secrets
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from infinexa.agent.review import branches as branches_of
from infinexa.agent.review import head, of_workflow
from infinexa.agent.review import preview as preview_step
from infinexa.app.agent_client import AgentClient
from infinexa.app.assistant import Assistant
from infinexa.domain import validation
from infinexa.domain.apps import App
from infinexa.domain.capabilities import CATALOGUE, OTHER_APP, SEVERITY, Risk
from infinexa.domain.data import DataModel
from infinexa.domain.workflow import (
    FROM_TRIGGER,
    FileTrigger,
    GitTrigger,
    HookTrigger,
    Owner,
    RecordTrigger,
    RunTrigger,
    ScheduleTrigger,
    Step,
    SystemTrigger,
    Workflow,
)
from infinexa.extensions.registry import Registry
from infinexa.kernel import places
from infinexa.kernel.link import HEADER, HOST, N8N_KEY, hook_key
from infinexa.kernel.vault import Vault
from infinexa.persistence.conversations import Conversations
from infinexa.persistence.database import FILE, Database
from infinexa.persistence.memories import Memories
from infinexa.persistence.record_starts import FOUND, RecordStarts
from infinexa.persistence.runs import Run, Runs, RunState, RunStep
from infinexa.persistence.settings import Settings
from infinexa.persistence.workflows import Saved, Workflows
from infinexa.scheduling import calendar
from infinexa.scheduling.watch import present


@dataclass(frozen=True)
class Review:
    """Everything a person needs to decide. Approval covers exactly this version."""

    saved: Saved
    risks: list[Risk]
    lines: list[tuple[str, str, str]]
    when: str
    problems: list[validation.Problem]
    # What the apps do that steps run, by the step: title, settings and access of each of their steps.
    inside: dict[str, list[tuple[str, str, str]]] = field(default_factory=dict)


_EVENTS = {
    'added': 'When a record is added', 'changed': 'When a record is changed', 'deleted': 'When a record is deleted', 'state': 'When a record reaches a state',
    'field': 'When a field of a record changes', 'condition': 'When a record begins to meet a condition', 'low': 'When a balance gets low',
}  # fmt: skip


def _there(workflow: Workflow, records: RecordStarts) -> dict | None:
    """The files and records that are no event, noted now, because one can arrive before the scheduler looks for the first time."""
    t = workflow.trigger
    if isinstance(t, RecordTrigger):
        try:
            return records.begin(t)
        except ValueError:
            return None
    if isinstance(t, GitTrigger):
        try:
            return {'commit': head(t.folder, t.branch)}
        except (OSError, RuntimeError, ValueError):
            return None
    return present(t.folder, t.pattern, t.subfolders) if isinstance(t, FileTrigger) else None


class Services:
    def __init__(self, root: Path, vault: Vault | None = None):
        self.root = root
        self._database = self.database = Database(root / FILE)
        self.workflows, self.runs, self.settings = Workflows(self._database), Runs(self._database), Settings(self._database)
        self.conversations, self.memories = Conversations(self._database), Memories(self._database)
        self.records = RecordStarts(self._database)
        self.vault = vault or places.vault(root)
        self.agent = AgentClient(root)
        self.registry = Registry(self._database, root, self.vault)
        self.registry.refresh()
        self.assistant = Assistant(self.conversations, self.settings, self.vault)

    def pulse(self) -> tuple[int, ...]:
        """Changes whenever anything was written. Cheap enough to ask for all the time."""
        found = []
        for name in (self._database.path, self._database.path.with_name(self._database.path.name + '-wal')):
            try:
                state = name.stat()
                found += [state.st_mtime_ns, state.st_size]
            except OSError:
                found.append(0)
        return tuple(found)

    # Drafts and approval.

    @staticmethod
    def with_owner(workflow: Workflow) -> Workflow:
        return workflow.model_copy(update={'owner': validation.owner_for(workflow)})

    def save(self, workflow: Workflow, ident: str = '', origin: str = 'editor') -> Saved:
        """Save a draft, complete or not. Nothing runs before approval."""
        workflow = self.with_owner(workflow)
        before = self.workflows.get(ident) if ident else None
        saved = self.workflows.save(workflow, ident, origin)
        if before and before.active and before.workflow.owner is Owner.N8N and not saved.active:
            self.agent.withdraw(ident)
        return saved

    def review(self, ident: str) -> Review:
        saved = self.workflows.get(ident)
        lines = []
        for step in saved.workflow.steps:
            capability = CATALOGUE.get(step.capability)
            if capability:
                lines.append((step.title or capability.title, self.settings_of(saved.workflow, step.id), capability.access))
        inside = {s.id: self._inside(s) for s in saved.workflow.steps if s.capability == OTHER_APP}
        return Review(saved, self.risks(saved.workflow), lines, self.when(saved.workflow), self.problems(saved.workflow), inside)

    def when(self, workflow: Workflow) -> str:
        """When it starts, with the names of what it waits for."""
        if isinstance(workflow.trigger, RecordTrigger) and workflow.trigger.app:
            try:
                return f'When this happens: {self.records.source(workflow.trigger).happens(workflow.trigger)}'
            except ValueError:
                pass
        return when(workflow)

    # Apps that run other apps.

    def _other(self, step: Step) -> Saved | None:
        """The app that a step runs. None when it is not chosen or no longer there."""
        try:
            return self.workflows.get(step.params.get('app') or '')
        except ValueError:
            return None

    def _inside(self, step: Step, seen: frozenset[str] = frozenset()) -> list[tuple[str, str, str]]:
        other = self._other(step)
        if other is None or other.id in seen:
            return []
        found = []
        for s in other.workflow.steps:
            capability = CATALOGUE.get(s.capability)
            if capability:
                found.append((f'{other.workflow.name}: {s.title or capability.title}', self.settings_of(other.workflow, s.id), capability.access))
            if s.capability == OTHER_APP:
                found += self._inside(s, seen | {other.id})
        return found

    def settings_of(self, workflow: Workflow, ident: str) -> str:
        """One line about the settings of a step, with the name of the app that it runs."""
        step = workflow.step(ident)
        if step.over:
            giver = None if step.over == FROM_TRIGGER else workflow.step(step.over)
            source = (giver.title or CATALOGUE[giver.capability].title) if giver and giver.capability in CATALOGUE else 'the start'
            own = describe(workflow, ident)
            if step.over == FROM_TRIGGER and isinstance(workflow.trigger, RecordTrigger):
                return 'With the record that starts it' + (f': {own}' if own else '')
            return f'For each one found by “{source}”, {step.most} at most' + (f': {own}' if own else '')
        if step.capability != OTHER_APP:
            return describe(workflow, ident)
        other = self._other(step)
        return other.workflow.name if other else 'An app that is not chosen yet'

    def risks(self, workflow: Workflow) -> list[Risk]:
        """What it can do, with everything that the apps can do that it runs."""
        found, look, seen = set(validation.risks(workflow)), list(workflow.steps), set()
        while look:
            step = look.pop()
            other = self._other(step) if step.capability == OTHER_APP else None
            if other and other.id not in seen:
                seen.add(other.id)
                found |= set(validation.risks(other.workflow))
                look += other.workflow.steps
        return [r for r in SEVERITY if r in found]

    def problems(self, workflow: Workflow) -> list[validation.Problem]:
        """Everything that is wrong, also with the apps that its steps run."""
        found = validation.problems(workflow)
        if isinstance(workflow.trigger, RecordTrigger) and workflow.trigger.app:
            try:
                self.records.check(workflow)
            except ValueError as error:
                found.append(validation.Problem(str(error), FROM_TRIGGER, 'record'))
        for step in workflow.steps:
            if step.capability != OTHER_APP or not step.params.get('app'):
                continue
            other = self._other(step)
            if other is None:
                found.append(validation.Problem('The app to run no longer exists.', step.id, 'app'))
            elif any(FROM_TRIGGER in (s.files_from, s.over) for s in other.workflow.steps):
                what = 'record that starts' if isinstance(other.workflow.trigger, RecordTrigger) else 'files that start'
                text = f'“{other.workflow.name}” works with the {what} it, so it cannot be a step.'
                found.append(validation.Problem(text, step.id, 'app'))
            elif self.changed(other):
                found.append(validation.Problem(f'“{other.workflow.name}” has to be approved first.', step.id, 'app'))
        return found

    def _validate(self, workflow: Workflow) -> None:
        if found := self.problems(workflow):
            raise validation.Invalid(found)

    def changed(self, saved: Saved) -> bool:
        """Whether it has no approval, or something it uses does now something else than what was approved: an extension or another app."""
        approval = self.workflows.approval(saved.id, saved.version)
        if approval is None or approval.behaviour != saved.workflow.behaviour():
            return True
        for step in saved.workflow.steps:
            capability, bound = CATALOGUE.get(step.capability), approval.bindings.get(step.id, {})
            if capability and capability.fingerprint and bound.get('definition') != capability.fingerprint.partition(' ')[2]:
                return True
            if step.capability == OTHER_APP:
                other = self._other(step)
                if other is None or self.changed(other) or self.workflows.covered(other) != bound.get('content'):
                    return True
        return False

    def users(self, ident: str) -> list[str]:
        """The names of the apps that run this one as a step."""
        return [s.workflow.name for s in self.workflows.all() if s.id != ident and any(self._runs(step, ident) for step in s.workflow.steps)]

    @staticmethod
    def _runs(step: Step, ident: str) -> bool:
        return step.capability == OTHER_APP and step.params.get('app') == ident

    def preview(self, workflow: Workflow, report: Callable[[str, str], None], stop: threading.Event | None = None) -> bool:
        """Try every step without its effect. report gets the id of a step and a line. False when one would fail."""
        self._validate(self.with_owner(workflow))
        good = True
        for step in workflow.ordered():
            try:
                if (other := self._other(step) if step.capability == OTHER_APP else None) is not None:
                    name = other.workflow.name
                    good &= self.preview(other.workflow, lambda _, text, ident=step.id, name=name: report(ident, f'{name}: {text}'), stop)
                    continue
                preview_step(step, lambda text, ident=step.id: report(ident, str(text)), stop)
            except (ValueError, OSError, RuntimeError) as error:
                good = False
                report(step.id, f'Would not work: {error}')
            except Exception as error:  # noqa: BLE001  Outcome is not a ValueError. Its text is meant for the user.
                good = False
                report(step.id, f'Would be skipped: {error}')
        return good

    def approve(self, review: Review) -> Saved:
        """Approve what was shown. Fails when it changed in the meantime."""
        saved = review.saved
        self._validate(saved.workflow)
        self.no_circle(saved.workflow, saved.id)
        bound, risks = of_workflow(saved.workflow, self.workflows), [str(r) for r in review.risks]
        self.workflows.approve(saved.id, saved.version, saved.workflow.behaviour(), bound, risks, _there(saved.workflow, self.records))
        self._database.audit('Approved', f'{saved.workflow.name}, version {saved.version}')
        if saved.workflow.owner is Owner.N8N:
            try:
                self.agent.publish(saved.id)
            except ValueError:
                self.workflows.switch(saved.id, False)
                raise
        return self.workflows.get(saved.id)

    def no_circle(self, workflow: Workflow, ident: str, keeps: tuple[str, DataModel | None] | None = None) -> None:
        """Apps that start each other in a circle would never stop, whether as a step, because one follows the other or by the records that it adds.

        keeps is an app with the records that it is about to have.
        """
        flows = {s.id: s.workflow for s in self.workflows.all()} | {ident: workflow}
        if isinstance(workflow.trigger, RunTrigger) and workflow.trigger.workflow not in flows:
            raise ValueError('The app to follow no longer exists.')
        if not ident:
            return  # Nothing can start what is new.
        starts: dict[str, set[str]] = {i: {s.params['app'] for s in f.steps if s.capability == OTHER_APP and s.params.get('app')} for i, f in flows.items()}
        for i, f in flows.items():
            if isinstance(f.trigger, RunTrigger) and f.trigger.workflow in starts:
                starts[f.trigger.workflow].add(i)
            if isinstance(f.trigger, RecordTrigger) and (maker := self._adds(f.trigger, keeps)) in starts:
                starts[maker].add(i)
        look, seen = [ident], set()
        while look:
            for other in starts.get(look.pop(), set()):
                if other == ident:
                    raise ValueError('These apps would start each other for ever. Choose another app.')
                if other not in seen:
                    seen.add(other)
                    look.append(other)

    def _adds(self, trigger: RecordTrigger, keeps: tuple[str, DataModel | None] | None) -> str:
        """The automation whose results become the records that start something, or ''. Whatever people enter is no circle.

        Results are only ever added, so they change and delete nothing. A condition or balance can depend on any of them.
        """
        if trigger.event in ('changed', 'deleted', 'field'):
            return ''
        rows = self._database.read(
            'select a.workflow,v.definition from apps a join app_versions v on v.app=a.id and v.version=a.version where a.id=? and a.removed is null',
            trigger.app,
        )
        if not rows or not rows[0]['workflow']:
            return ''
        model = keeps[1] if keeps and keeps[0] == trigger.app else App.model_validate_json(rows[0]['definition']).data
        return rows[0]['workflow'] if model and any(trigger.event in FOUND or f.entity == trigger.entity for f in model.feeds) else ''

    def new_hook_key(self, ident: str) -> dict[str, str]:
        """A fresh key for the program that starts this app. The earlier one stops working. It is shown once."""
        if self.workflows.get(ident).workflow.trigger.kind != 'hook':
            raise ValueError('This app does not start this way.')
        key = secrets.token_urlsafe(32)
        self.vault.set(hook_key(ident), key)
        self._database.audit('Key for another program made', self.workflows.get(ident).workflow.name)
        return {'address': f'http://{HOST}:{self.settings.get("agent_port")}/hook/{ident}', 'header': HEADER, 'key': key}

    def tidy(self, runs: int, chats: int) -> int:
        """Delete what is older than so many days. 0 keeps everything. What nobody has cleared up stays."""
        gone = 0
        with self._database.write() as c:
            if runs:
                old = "finished is not null and finished<? and state<>'Unknown'"
                limit = time.time() - runs * 86400
                for table in ('run_steps', 'run_rows', 'decisions', 'notices'):
                    c.execute(f'delete from {table} where run in (select id from runs where {old})', (limit,))
                gone += c.execute(f'delete from runs where {old}', (limit,)).rowcount
            if chats:
                old, limit = 'pinned=0 and updated<?', time.time() - chats * 86400
                c.execute(f'delete from messages where conversation in (select id from conversations where {old})', (limit,))
                gone += c.execute(f'delete from conversations where {old}', (limit,)).rowcount
        if gone:
            self._database.audit('Old entries deleted', f'{gone} runs and chats')
        return gone

    def reject(self, ident: str) -> None:
        saved = self.workflows.get(ident)
        self.workflows.reject(ident, saved.version)
        self._database.audit('Rejected', saved.workflow.name)

    def revoke(self, ident: str) -> None:
        saved = self.workflows.get(ident)
        self.workflows.revoke(ident)
        self._database.audit('Approval withdrawn', saved.workflow.name)
        if saved.workflow.owner is Owner.N8N:
            self.agent.withdraw(ident)

    def switch(self, ident: str, active: bool) -> None:
        saved = self.workflows.get(ident)
        self.workflows.switch(ident, active, _there(saved.workflow, self.records) if active else None)
        if saved.workflow.owner is Owner.N8N:
            (self.agent.publish if active else self.agent.withdraw)(ident)

    def remove(self, ident: str) -> None:
        saved = self.workflows.get(ident)
        self.workflows.remove(ident)
        self.vault.remove(hook_key(ident))
        if saved.workflow.owner is Owner.N8N:
            self.agent.withdraw(ident)

    @staticmethod
    def branches(folders: list[str], stopped: Callable[[], bool] = lambda: False, seconds: float = 10) -> dict[str, dict[str, Any]]:
        """The branches of several repositories, looked at together. One that does not answer within the time is left out."""
        end, stop = time.monotonic() + seconds, threading.Event()

        def look(folder: str) -> dict[str, Any] | None:
            # Git would otherwise answer for a repository around this folder.
            return branches_of(folder, stop, max(0.1, end - time.monotonic())) if (Path(folder) / '.git').exists() else None

        pool = ThreadPoolExecutor(8, 'branches')
        work = {pool.submit(look, f): f for f in dict.fromkeys(folders)}
        waiting = set(work)
        while waiting and time.monotonic() < end and not stopped():
            waiting = wait(waiting, 0.1).not_done
        stop.set()
        pool.shutdown(wait=False, cancel_futures=True)
        return {folder: found for f, folder in work.items() if f.done() and not f.cancelled() and not f.exception() and (found := f.result())}

    def next_start(self, ident: str, days: int) -> float | None:
        """When an automation starts by itself, if that is within the next days. Only a schedule can say that ahead."""
        saved = self.workflows.get(ident)
        if not saved.active or not saved.approved or not isinstance(saved.workflow.trigger, ScheduleTrigger) or self.settings.get('paused'):
            return None
        return calendar.upcoming(saved.workflow.trigger.cron, saved.workflow.trigger.zone, time.time(), days)

    def upcoming(self, limit: int = 5) -> list[tuple[float, Saved]]:
        """The next planned starts."""
        if self.settings.get('paused'):
            return []
        now, found = time.time(), []
        for saved in self.workflows.all():
            if saved.active and saved.approved and isinstance(saved.workflow.trigger, ScheduleTrigger):
                at = calendar.upcoming(saved.workflow.trigger.cron, saved.workflow.trigger.zone, now)
                if at:
                    found.append((at, saved))
        return sorted(found, key=lambda x: x[0])[:limit]

    def waiting(self) -> list[Saved]:
        """Automations that need a decision."""
        return [s for s in self.workflows.all() if not s.approved and not s.rejected]

    # Runs.

    def start(self, ident: str, retry: str = '', plan: str = '') -> str:
        """retry is an earlier run. What worked in it is not done again. plan is the token of what the person saw (persistence/recovery.py)."""
        return self.agent.start(ident, retry, plan)

    def explain(self, run: Run, steps: list[RunStep]) -> str:
        """A failure in plain words, with what to do next."""
        workflow = self.workflows.version(run.workflow, run.version)
        if run.state is RunState.UNKNOWN:
            for step in steps:
                other = self.runs.inner(run.id, step.step) if step.state == 'Unknown' else None
                if other and other.state is RunState.UNKNOWN:
                    return f'Nobody knows whether everything in “{other.name}” took effect. Open its run and say there what you found.'
            return 'It was cut off, so nobody knows whether the last step took effect. Look at the result yourself, then say below what you found.'
        bad = next((s for s in steps if s.state in ('Failed', 'Conflict')), None)
        if bad is None:
            return run.problem
        title = workflow.step(bad.step).title or CATALOGUE[workflow.step(bad.step).capability].title
        if bad.state == 'Conflict':
            return f'“{title}” stopped, because both branches changed the same lines. Your branch is unchanged. Merge it by hand, then run this again.'
        rows = self.runs.rows(run.id, bad.step).get(bad.step, [])
        if failed := [r for r in rows if r.state in ('Failed', 'Conflict')]:
            why = failed[0].detail.strip().splitlines()[-1] if failed[0].detail.strip() else 'No reason was given.'
            return f'“{title}” did not work for {len(failed)} of {len(rows)}. {failed[0].title}: {why}'
        reason = bad.detail.strip().splitlines()[-1] if bad.detail.strip() else 'No reason was given.'
        return f'“{title}” did not work. {reason}'

    # Connections.

    def connect_n8n(self, address: str, key: str = '') -> tuple[bool, str]:
        self.settings.set('n8n_address', address.strip().rstrip('/'))
        if key:
            self.vault.set(N8N_KEY, key.strip())
        return self.agent.check_n8n()

    def disconnect_n8n(self) -> None:
        self.vault.remove(N8N_KEY)
        self.settings.set('n8n_address', '')
        self.agent.check_n8n()

    def n8n_known(self) -> bool:
        return bool(self.settings.get('n8n_address') and self.vault.get(N8N_KEY))

    def integrity(self) -> str:
        """What is wrong with the data file, or ''."""
        found = self._database.read('pragma quick_check')[0][0]
        return '' if found == 'ok' else str(found)

    def audit(self, limit: int = 200) -> list[tuple[float, str, str]]:
        return [tuple(r) for r in self._database.read('select at,event,detail from audit order by id desc limit ?', limit)]


def when(workflow: Workflow) -> str:
    trigger = workflow.trigger
    if isinstance(trigger, ScheduleTrigger):
        return calendar.in_words(trigger.cron) + (f' ({trigger.zone})' if trigger.zone else '')
    if isinstance(trigger, FileTrigger):
        does = {'New file': 'arrives', 'Changed file': 'changes', 'Renamed file': 'gets another name', 'Deleted file': 'is deleted'}[trigger.event]
        return f'When {trigger.pattern} {does} in {trigger.folder or "a folder you choose"}'
    if isinstance(trigger, GitTrigger):
        return f'When {trigger.branch or "a branch"} gets a new commit in {trigger.folder or "a repository you choose"}'
    if isinstance(trigger, RunTrigger):
        return {'success': 'After another app has worked', 'failure': 'After another app had a problem', 'any': 'After another app has finished'}[
            trigger.result
        ]
    if isinstance(trigger, RecordTrigger):
        return _EVENTS[trigger.event]
    if isinstance(trigger, HookTrigger):
        return 'When another program on this computer asks for it'
    if isinstance(trigger, SystemTrigger):
        return 'After you sign in to this computer'
    return 'When you start it'


def describe(workflow: Workflow, ident: str) -> str:
    """One line about the settings of a step."""
    step = workflow.step(ident)
    p = {**CATALOGUE[step.capability].defaults(), **step.params}
    match step.capability:
        case 'app.run':
            return 'Another app'
        case 'files.backup':
            keep = f', keep the newest {p["keep"]}' if p['keep'] else ', keep all'
            return f'{p["folder"] or "(folder)"} → {p["destination"] or "(where?)"}{keep}'
        case 'git.reverse_merge':
            return f'{p["folder"]}: {p["remote"]}/{p["source"]} into {p["target"]}' + (', then push' if p['push'] else '')
        case 'files.find':
            return f'{p["pattern"]} in {p["folder"]}'
        case 'script.run':
            return f'{p["language"]} in {p["folder"]}'
        case 'apps.open':
            return p['app']
        case 'files.check_table':
            return f'Columns: {p["columns"]}' if p['columns'] else 'Opens and has a first row'
    shown = [str(p[x.name]) for x in CATALOGUE[step.capability].params if x.kind != 'long_text' and p[x.name] not in ('', None)]
    if not shown:
        # What a person agrees to is then only the text itself.
        texts = [' '.join(str(p[x.name]).split()) for x in CATALOGUE[step.capability].params if x.kind == 'long_text' and p[x.name]]
        shown = [t if len(t) <= 300 else t[:300] + '…' for t in texts]
    return ', '.join(shown[:3])
