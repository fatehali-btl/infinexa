"""Applications as people use them: make, change, review, run and share. The web server calls only this and Services."""

import json
import re
import time
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from infinexa import brand
from infinexa.app.data import DataApps
from infinexa.app.services import Review, Services
from infinexa.domain import apps, preferences, validation
from infinexa.domain.apps import App, BadApp
from infinexa.domain.capabilities import CATALOGUE, OTHER_APP, UNAVAILABLE
from infinexa.domain.validation import MENTION
from infinexa.domain.workflow import ManualTrigger
from infinexa.kernel.status import SUCCESS, Status
from infinexa.persistence.apps import Apps, SavedApp
from infinexa.persistence.people import People
from infinexa.persistence.record_starts import low_balances, values_of
from infinexa.persistence.recovery import Recovery
from infinexa.persistence.runs import Run, RunRow, RunState
from infinexa.persistence.templates import Templates

FILE = 'infinexa-app-file/1'
# Written up to version 0.4. The content is the same.
_EARLIER_FILE = 'autopilot-app-file/1'


class Studio:
    def __init__(self, services: Services):
        self.services = services
        self.store = Apps(services.database)
        self.recovery = Recovery(services.workflows, services.runs)
        self.templates = Templates(services.database)
        self.data = DataApps(services.database, People(services.database), services.runs, services.workflows)

    # Making and changing.

    def save(self, workspace: str, app: App, values: dict[str, Any], author: str, note: str = '', ident: str = '', project: str = '') -> SavedApp:
        """Keep a new version. When the settings are complete, the automation behind it changes as well and may need approval."""
        apps.check(app)
        values = apps.clean_values(app, values)
        old = self.store.get(workspace, ident) if ident else None
        workflow, version = old.workflow if old else '', None
        followed = values.get(app.trigger.follows) if app.trigger.kind == 'run' else ''
        if followed and self.store.of_workflow(workspace, followed) is None:
            raise ValueError('The app to follow does not exist in this workspace.')
        if app.trigger.kind == 'record' and (chosen := apps.record_start(values.get(app.trigger.record))).app:
            # Asked in the name of the person, so nobody gets values out of an app that is hidden from them.
            try:
                self.store.get(workspace, chosen.app)
            except ValueError:
                raise ValueError('The app whose records start this one does not exist in this workspace.') from None
            self.services.records.source(chosen)
        # Asked first, so that a definition that the records do not fit leaves the automation alone as well.
        also = self.data.adapt(old, app, author) if old else None
        if not app.steps:
            if old and old.workflow:
                self.services.remove(old.workflow)
            workflow = ''
        elif missing := apps.gaps(app, values):
            if old and old.workflow_version is not None:
                raise ValueError(f'Fill in “{missing[0].label}” first. The app keeps its earlier settings until then.')
        else:
            flow = apps.build(app, values)
            if any(s.capability == OTHER_APP and self.store.of_workflow(workspace, s.params['app']) is None for s in flow.steps):
                raise ValueError('The app to run does not exist in this workspace.')
            self.services.no_circle(flow, workflow, (ident, app.data))
            made = self.services.save(flow, workflow, origin='app')
            workflow, version = made.id, made.version
        return self.store.save(workspace, app, values, author, note, ident=ident, workflow=workflow, workflow_version=version, project=project, also=also)

    def rename(self, workspace: str, ident: str, name: str, author: str) -> SavedApp:
        saved = self.store.get(workspace, ident)
        if not name.strip():
            raise ValueError('Enter a name.')
        return self.save(workspace, saved.app.model_copy(update={'name': name.strip()[:80]}), saved.values, author, 'Renamed', ident)

    def duplicate(self, workspace: str, ident: str, author: str, project: str | None = None) -> SavedApp:
        """The copy is in the same project unless another one is named. It needs its own approval."""
        saved = self.store.get(workspace, ident)
        app = saved.app if project else saved.app.model_copy(update={'name': f'{saved.app.name[:70]} (copy)'})
        made = self.save(workspace, app, saved.values, author, f'Copy of {saved.app.name}', project=saved.project if project is None else project)
        self.store.mark(workspace, made.id, category=saved.category)
        return self.store.get(workspace, made.id)

    def restore(self, workspace: str, ident: str, version: int, author: str) -> SavedApp:
        """An earlier version becomes the newest one. Nothing in between is lost."""
        app, values = self.store.version(workspace, ident, version)
        return self.save(workspace, app, values, author, f'Restored version {version}', ident)

    def compare(self, workspace: str, ident: str, old: int, new: int) -> list[str]:
        return self.differences(workspace, self.store.version(workspace, ident, old), self.store.version(workspace, ident, new))

    def differences(self, workspace: str, old: tuple[App, dict[str, Any]], new: tuple[App, dict[str, Any]]) -> list[str]:
        """What changed in words, with the names of other apps in place of their numbers."""
        found = apps.differences(old, new)
        names = {s.id: s.workflow.name for s in self.services.workflows.all()} | {a.id: a.app.name for a in self.store.all(workspace)}
        return [re.sub(r'\b[0-9a-f]{32}\b', lambda m: names.get(m[0], 'an app that was removed'), line) for line in found]

    def archive(self, workspace: str, ident: str, archived: bool) -> None:
        """An archived application does not run. After it is taken out again, somebody has to switch it on."""
        saved = self.store.get(workspace, ident)
        if archived and saved.workflow:
            self._unused(saved)
            self.services.switch(saved.workflow, False)
        self.store.mark(workspace, ident, archived=archived)

    def _unused(self, saved: SavedApp) -> None:
        if users := self.services.users(saved.workflow):
            raise ValueError(f'“{users[0]}” runs this app as a step. Take that step out first.')

    def remove(self, workspace: str, ident: str) -> None:
        saved = self.store.get(workspace, ident)
        if saved.workflow:
            self._unused(saved)
            self.services.remove(saved.workflow)
        self.store.remove(workspace, ident)

    def record_starts(self, workspace: str) -> list[dict[str, Any]]:
        """What can start an app: each kind of record that the person may see, with its states and values."""
        return [
            {'app': a.id, 'name': a.app.name, 'entity': e.name, 'label': e.label,
             'values': {kind: values_of(e, event) for kind, event in (('now', 'added'), ('compared', 'changed'), ('low', 'low'))},
             'fields': [{'name': f.name, 'label': f.label, 'kind': f.kind, 'options': list(f.options)} for f in e.fields],
             'balances': [{'name': t.name, 'label': t.label} for t in low_balances(a.app.data, e.name)],
             'states': [{'name': s.name, 'label': s.label} for s in e.flow.states] if e.flow else []}
            for a in self.store.all(workspace) if a.app.data and not a.archived for e in a.app.data.entities
        ]  # fmt: skip

    # From automations of the earlier window, which have no interface of their own.

    def loose(self) -> list[dict[str, Any]]:
        """Automations without an application."""
        rows = self.services.database.read("select workflow from apps where removed is null and workflow<>''")
        known = {r[0] for r in rows}
        return [{'id': s.id, 'name': s.workflow.name, 'when': self.services.when(s.workflow), 'steps': len(s.workflow.steps)}
                for s in self.services.workflows.all() if s.id not in known]  # fmt: skip

    def adopt(self, workspace: str, workflow: str, author: str) -> SavedApp:
        """An application made from an automation. It is a copy, so the original goes on as it is until somebody switches it off."""
        if workflow not in {x['id'] for x in self.loose()}:
            raise ValueError('This automation does not exist, or an app has it already.')
        app, values = apps.design(apps.plan_from(self.services.workflows.get(workflow).workflow))
        return self.save(workspace, app, values, author, 'Made from an automation')

    def share(self, workspace: str, ident: str, target: str, author: str) -> SavedApp:
        """A copy for another workspace. Settings name folders and people, so they stay here, and the copy needs its own approval."""
        if target == workspace:
            raise ValueError('Choose another workspace.')
        return self.save(target, apps.without_settings(self.store.get(workspace, ident).app), {}, author, 'Shared from another workspace')

    # Changing a draft in the technical view. Nothing is saved.

    def edit(self, workspace: str, app: App, values: dict[str, Any], change: dict[str, Any], limit: int = 600) -> dict[str, Any]:
        apps.check(app)
        match change:
            case {'do': 'add', 'capability': str(capability), 'after': list(after)}:
                app, values, _ = apps.with_step(app, values, capability, tuple(map(str, after)), limit=limit)
            case {'do': 'remove', 'step': str(step)}:
                app, values = apps.without_step(app, values, step)
            case {'do': 'ask', 'step': str(step), 'param': str(param)}:
                app, values = apps.with_setting(app, values, step, param)
            case {'do': 'trigger', 'kind': str(kind)} if kind in apps.STARTS:
                more = {k: v for k, v in change.items() if k in ('event', 'result', 'pattern')}
                app, values = apps.with_trigger(app, values, type(apps.STARTS[kind]).model_validate(apps.STARTS[kind].model_dump() | more))
            case _:
                raise ValueError('This change is not known.')
        return {'definition': app.model_dump(mode='json'), 'values': values}

    def try_step(self, app: App, values: dict[str, Any], step: str) -> dict[str, Any]:
        """One step without its effect, before anything is saved."""
        apps.check(app)
        values = apps.clean_values(app, values)
        flow = self.services.with_owner(apps.build(app, values))
        chosen = [s for s in flow.steps if s.id == step or re.fullmatch(rf'{re.escape(step)}_\d+', s.id)]
        if not chosen:
            raise ValueError('This step does not exist, or its table is empty.')
        found = []
        for one in chosen[:20]:
            lines: list[str] = []
            alone = flow.model_copy(
                update={
                    'steps': (one.model_copy(update={'after': (), 'when': 'success', 'files_from': '', 'over': '', 'most': 0}),),
                    'trigger': ManualTrigger(),
                }
            )
            if one.files_from or one.over or MENTION.search(' '.join(str(v) for v in one.params.values())):
                lines.append('This step works with the result of an earlier one, which is known only in a run. Its other settings are fine.')
                good = not [p for p in validation.problems(flow) if p.step == one.id]
            else:
                try:
                    good = self.services.preview(alone, lambda _, text, lines=lines: lines.append(text))
                except validation.Invalid as error:
                    good = False
                    lines += [p.text for p in error.problems]
            found.append({'id': one.id, 'title': one.title, 'good': good, 'lines': lines})
        return {'good': all(f['good'] for f in found), 'steps': found}

    # Own starting points.

    def keep_template(self, workspace: str, ident: str, name: str, author: str) -> str:
        """The app as it is now, for making more of the same. It stays in the project of the app, and nothing of its settings is in it."""
        saved = self.store.get(workspace, ident)
        made = apps.without_settings(saved.app)
        if name.strip():
            made = made.model_copy(update={'name': name.strip()[:80]})
        apps.check(made)
        return self.templates.keep(workspace, made, author, saved.project)

    # Files to give to others.

    def export(self, workspace: str, ident: str) -> str:
        """The application without its settings, because those name folders and people."""
        saved = self.store.get(workspace, ident)
        return json.dumps({'format': FILE, 'app': apps.without_settings(saved.app).model_dump(mode='json')}, indent=2, ensure_ascii=False)

    def read_file(self, workspace: str, text: str, author: str) -> SavedApp:
        """A file from somebody else is a proposal. It starts without settings and without approval."""
        try:
            body = json.loads(text)
            if not isinstance(body, dict) or body.get('format') not in (FILE, _EARLIER_FILE):
                raise ValueError
            app = App.model_validate(body['app'])
        except (ValueError, KeyError) as error:
            raise ValueError(f'This file is not an app of {brand.NAME}, or it was damaged.') from error
        # Folders, addresses and texts that its author entered as defaults are not taken over as answers.
        return self.save(workspace, app, {}, author, 'Imported')

    # Looking at one.

    def status(self, saved: SavedApp) -> tuple[str, str]:
        """One word for the interface and a sentence for people."""
        if saved.archived:
            return 'archived', 'Archived. It does not run.'
        lacking = [UNAVAILABLE.get(s.capability, f'“{s.capability}” is not available.') for s in saved.app.steps if s.capability not in CATALOGUE]
        if lacking:
            return 'blocked', lacking[0]
        if not saved.app.steps:
            return 'ready', 'Keeps records. Open it to work with them.'
        if saved.workflow_version is None:
            missing = apps.gaps(saved.app, saved.values)
            return 'incomplete', f'Still missing: {", ".join(g.label for g in missing[:3])}' if missing else 'Open Setup and save.'
        flow = self.services.workflows.get(saved.workflow)
        if flow.rejected:
            return 'rejected', 'It was not approved.'
        if not flow.approved:
            return 'review', 'Needs your approval before it can run.'
        if self.services.changed(flow):
            return 'review', 'Something that it uses has changed, an extension or another app. Approve it again.'
        if problem := self.services.workflows.problem(flow.id):
            return 'problem', problem
        if flow.workflow.trigger.kind == 'manual':
            return 'ready', 'Runs when you start it.'
        return ('on', self.services.when(flow.workflow)) if flow.active else ('off', 'Switched off.')

    def card(self, saved: SavedApp) -> dict[str, Any]:
        """What a list shows."""
        state, text = self.status(saved)
        last = self.services.runs.recent(1, saved.workflow) if saved.workflow else []
        return {
            'id': saved.id, 'name': saved.app.name, 'description': saved.app.description, 'icon': saved.app.icon, 'version': saved.version,
            'pinned': saved.pinned, 'archived': saved.archived, 'category': saved.category, 'project': saved.project,
            'trigger': saved.app.trigger.kind, 'workflow_id': saved.workflow, 'updated': saved.updated, 'state': state, 'text': text,
            'last': run_card(last[0]) if last else None,
        }  # fmt: skip

    def detail(self, saved: SavedApp) -> dict[str, Any]:
        found = self.card(saved) | {
            'definition': saved.app.model_dump(mode='json'), 'values': saved.values, 'workflow': None, 'review': None,
            'gaps': [g.model_dump() for g in apps.gaps(saved.app, saved.values)],
            'preferences': preferences.of_project(self.services.settings.get('preferences'), saved.project),
        }  # fmt: skip
        if saved.workflow_version is not None:
            flow = self.services.workflows.get(saved.workflow)
            found['workflow'] = flow.workflow.model_dump(mode='json') | {
                'id': flow.id,
                'version': flow.version,
                'active': flow.active,
                'approved': flow.approved,
            }
            found['review'] = self.review(self.services.review(flow.id))
        return found

    @staticmethod
    def review(review: Review) -> dict[str, Any]:
        ids = [s.id for s in review.saved.workflow.steps if s.capability in CATALOGUE]
        lines = [(*x, n > 0) for i, own in zip(ids, review.lines, strict=True) for n, x in enumerate((own, *review.inside.get(i, [])))]
        return {
            'version': review.saved.version, 'when': review.when, 'risks': [str(r) for r in review.risks],
            'lines': [{'title': t, 'settings': s, 'access': a, 'inside': i} for t, s, a, i in lines], 'problems': [asdict(p) for p in review.problems],
        }  # fmt: skip

    def draft_steps(self, app: App, values: dict[str, Any]) -> dict[str, Any]:
        """The workflow that a draft means, for the technical view. Works before anything is saved."""
        apps.check(app)
        values = apps.clean_values(app, values)
        missing = [g.model_dump() for g in apps.gaps(app, values)]
        if not app.steps:
            return {'workflow': None, 'gaps': [], 'problems': [], 'lines': []}
        try:
            flow = self.services.with_owner(apps.build(app, values))
        except (BadApp, ValueError) as error:
            return {'workflow': None, 'gaps': missing, 'problems': [] if missing else [str(error)], 'lines': []}
        lines = [{'id': s.id, 'title': s.title, 'settings': self.services.settings_of(flow, s.id)} for s in flow.steps if s.capability in CATALOGUE]
        found = [] if missing else [p.text for p in self.services.problems(flow)]
        return {'workflow': flow.model_dump(mode='json'), 'gaps': missing, 'problems': found, 'lines': lines, 'when': self.services.when(flow)}

    # Approval and runs.

    def approve(self, workspace: str, ident: str, version: int) -> None:
        """version is the one that was on the screen."""
        saved = self._complete(workspace, ident)
        review = self.services.review(saved.workflow)
        if saved.version != version:
            raise ValueError('This app changed while you reviewed it. Review it again.')
        if review.problems:
            raise ValueError(review.problems[0].text)
        self.services.approve(review)

    def _complete(self, workspace: str, ident: str) -> SavedApp:
        saved = self.store.get(workspace, ident)
        if saved.workflow_version is None:
            raise ValueError(self.status(saved)[1])
        return saved

    def reject(self, workspace: str, ident: str) -> None:
        self.services.reject(self._complete(workspace, ident).workflow)

    def switch(self, workspace: str, ident: str, active: bool) -> None:
        saved = self._complete(workspace, ident)
        if active and saved.archived:
            raise ValueError('Take it out of the archive first.')
        self.services.switch(saved.workflow, active)

    def start(self, workspace: str, ident: str, retry: str = '', plan: str = '', again: bool = False) -> str:
        """again: the person knows what took effect in the last run and would take effect a second time."""
        saved = self._complete(workspace, ident)
        state, text = self.status(saved)
        if state in ('archived', 'blocked', 'review', 'rejected'):
            raise ValueError(text)
        if not retry and not again and (last := self.services.runs.recent(1, saved.workflow)) and (done := self._would_repeat(last[0])):
            raise ValueError(
                f'The last run did not finish. A new one would do this once more: {"; ".join(done)}. Say that you want it, or go on with that run.'
            )
        # Right after the start of the program it may still be on its way. Nothing was asked of it yet, so this repeats nothing.
        self.services.agent.ensure()
        return self.services.start(saved.workflow, retry, plan)

    def _would_repeat(self, run: Run) -> list[str]:
        if run.finished is None or run.state is RunState.COMPLETED:
            return []
        return self.recovery.effects(run)

    def going_on(self, workspace: str, ident: str) -> dict[str, Any]:
        """What becomes of each step when a run goes on with the app as it is now, and what a new run would repeat."""
        run, app = self._run_of(workspace, ident)
        saved = self.services.workflows.get(run.workflow)
        plan = self.recovery.plan(run, saved)
        return {
            'run': run.id, 'app': app.id, 'name': app.app.name, 'changed': run.version != saved.version, 'approved': saved.approved,
            'possible': plan.possible, 'useful': plan.useful, 'token': plan.token, 'reasons': plan.reasons, 'notes': list(plan.notes),
            'steps': [{'id': i.step, 'title': i.title, 'fate': i.fate, 'why': i.why, 'kept': i.kept} for i in plan.items],
            'repeats': self._would_repeat(run),
        }  # fmt: skip

    def _run_of(self, workspace: str, ident: str) -> tuple[Run, Any]:
        run = self.services.runs.get(ident)
        app = self.store.of_workflow(workspace, run.workflow)
        if app is None:
            raise ValueError('This run is not in the history.')
        return run, app

    def ran(self, workspace: str, run: str) -> tuple[str, int | None]:
        """The app of a run, and the version of it that ran."""
        found, app = self._run_of(workspace, run)
        return app.id, self.store.ran(workspace, app.id, found.version, found.started)

    def preview(self, workspace: str, ident: str) -> dict[str, Any]:
        """Try every step without its effect."""
        flow = self.services.workflows.get(self._complete(workspace, ident).workflow).workflow
        lines: dict[str, list[str]] = {s.id: [] for s in flow.steps}
        good = self.services.preview(flow, lambda step, text: lines[step].append(text))
        return {'good': good, 'steps': [{'id': s.id, 'title': s.title, 'lines': lines[s.id]} for s in flow.steps]}

    def run(self, workspace: str, ident: str) -> dict[str, Any]:
        run, app = self._run_of(workspace, ident)
        flow = self.services.workflows.version(run.workflow, run.version)
        steps = self.services.runs.steps(run.id)
        titles = {s.id: (s.title or s.capability, s.capability) for s in flow.steps}
        others = {s.id: self.services.runs.inner(run.id, s.id) for s in flow.steps if s.capability == OTHER_APP}
        for i, o in others.items():
            if o and titles[i][0] == CATALOGUE[OTHER_APP].title:
                titles[i] = f'{titles[i][0]}: {o.name}', OTHER_APP
        rows = self.services.runs.rows(run.id)
        ended = run.state in (RunState.ATTENTION, RunState.CANCELLED) and not app.archived
        now = self.services.workflows.get(run.workflow)
        plan = self.recovery.plan(run, now) if ended else None
        return run_card(run) | {
            'app': app.id, 'explanation': self.services.explain(run, steps) if run.finished and run.state is not RunState.COMPLETED else '',
            # Only when it is certain that something did not work. A merge conflict is solved in the files, and an unknown result by looking.
            'correct': run.state is RunState.ATTENTION and not app.archived and any(s.state == 'Failed' for s in steps),
            'retry': bool(plan and plan.possible and plan.useful), 'changed': run.version != now.version,
            'repeats': self._would_repeat(run), 'started_files': run.files,
            'steps': [
                {
                    'id': s.step, 'title': titles.get(s.step, (s.step, ''))[0], 'capability': titles.get(s.step, ('', ''))[1], 'state': str(s.state),
                    'group': group(s.state), 'detail': s.detail, 'files': s.files,
                    'data': {k: v for k, v in s.data.items() if k != 'rows'}, 'started': s.started, 'finished': s.finished,
                    'other': {'run': o.id, 'name': o.name, 'state': str(o.state)} if (o := others.get(s.step)) else None,
                    'rows': [_row(r, titles.get(s.step, ('', ''))[1]) for r in rows.get(s.step, [])],
                }
                for s in steps
            ],
        }  # fmt: skip

    def settle(self, workspace: str, run: str, step: str, worked: bool, who: str, row: int = 0) -> None:
        self.run(workspace, run)
        self.services.runs.settle(run, step, worked, who, row)
        self.services.database.audit(
            'Unknown result settled', f'{run} {step}{f" row {row}" if row else ""}: {"took effect" if worked else "did not take effect"}, by {who}'
        )

    def runs(self, workspace: str, ident: str, limit: int = 50) -> list[dict[str, Any]]:
        saved = self.store.get(workspace, ident)
        return [run_card(r) for r in self.services.runs.recent(limit, saved.workflow)] if saved.workflow else []

    def series(self, workspace: str, ident: str, value: str, limit: int = 40) -> list[dict[str, Any]]:
        """Points for a chart, oldest first. One line for each step, or one for the duration of the runs."""
        saved = self.store.get(workspace, ident)
        lines: dict[str, list[dict[str, float]]] = {}
        for run in reversed(self.services.runs.recent(limit, saved.workflow) if saved.workflow else []):
            if run.finished is None:
                continue
            if value == 'duration':
                lines.setdefault('All steps', []).append({'at': run.started, 'value': round(run.finished - run.started, 2)})
                continue
            flow = self.services.workflows.version(run.workflow, run.version)
            for step in self.services.runs.steps(run.id):
                number = step.data.get(value)
                if isinstance(number, int | float) and not isinstance(number, bool):
                    lines.setdefault(flow.step(step.step).title or step.step, []).append({'at': run.started, 'value': number})
        return [{'name': n, 'points': p} for n, p in lines.items()]

    def file(self, workspace: str, run: str, step: str, number: int) -> str:
        """The path of a file that a run made. Nothing else can be asked for."""
        found = next((s for s in self.run(workspace, run)['steps'] if s['id'] == step), None)
        if found is None or not 0 <= number < len(found['files']):
            raise ValueError('This file is not part of the run.')
        return found['files'][number]

    # Decisions that a run waits for.

    def decisions(self, workspace: str) -> list[dict[str, Any]]:
        rows = self.services.database.read(
            """select d.run,d.step,d.text,d.asked,r.workflow from decisions d join runs r on r.id=d.run
            where d.answer is null and r.finished is null order by d.asked"""
        )
        found = []
        for row in rows:
            app = self.store.of_workflow(workspace, row['workflow'])
            if app:
                found.append({'run': row['run'], 'step': row['step'], 'text': row['text'], 'asked': row['asked'], 'app': app.id, 'name': app.app.name})
        return found

    def decide(self, workspace: str, run: str, step: str, yes: bool) -> None:
        if not any(d['run'] == run and d['step'] == step for d in self.decisions(workspace)):
            raise ValueError('This question was answered already, or its run has ended.')
        with self.services.database.write() as c:
            c.execute('update decisions set answer=? where run=? and step=? and answer is null', ('yes' if yes else 'no', run, step))
        self.services.database.audit('Agreed' if yes else 'Declined', f'Question of run {run[:8]}')

    def notices(self, workspace: str, after: int = 0) -> list[dict[str, Any]]:
        rows = self.services.database.read(
            'select n.id,n.at,n.text,n.run,r.workflow from notices n join runs r on r.id=n.run where n.id>? order by n.id desc limit 100', after
        )
        found = []
        for row in rows:
            app = self.store.of_workflow(workspace, row['workflow'])
            if app:
                found.append({'id': row['id'], 'at': row['at'], 'text': row['text'], 'run': row['run'], 'app': app.id, 'name': app.app.name})
        return found


def _row(row: RunRow, capability: str) -> dict[str, Any]:
    """A row in the report. A no of a person is called what it was."""
    state = 'Declined' if capability == 'person.approve' and row.state is Status.KNOWN else str(row.state)
    return {
        'n': row.n, 'title': row.title, 'state': state, 'group': group(row.state), 'detail': row.detail, 'data': row.data,
        'started': row.started, 'finished': row.finished,
    }  # fmt: skip


def group(state: Status | str) -> str:
    """How a result looks: good, bad, busy, waiting or neutral."""
    if state in SUCCESS:
        return 'neutral' if state == Status.NOT_APPLICABLE else 'good'
    if state in (Status.FAILED, Status.CONFLICT, Status.UNKNOWN):
        return 'bad'
    return {Status.RUNNING: 'busy', Status.PENDING: 'waiting', Status.SKIPPED: 'warning'}.get(Status(state), 'neutral')


def run_card(run: Run) -> dict[str, Any]:
    looks = {RunState.COMPLETED: 'good', RunState.ATTENTION: 'bad', RunState.UNKNOWN: 'bad', RunState.RUNNING: 'busy'}
    return {
        'id': run.id, 'workflow': run.workflow, 'name': run.name, 'state': str(run.state), 'group': looks.get(run.state, 'neutral'), 'reason': run.reason,
        'started': run.started, 'finished': run.finished, 'seconds': round((run.finished or time.time()) - run.started, 1), 'seen': run.seen,
    }  # fmt: skip


type Tell = Callable[[str], None]
