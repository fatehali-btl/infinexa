"""Results of an automation that become records of its app."""

import datetime as dt
import hashlib
from typing import Any

from infinexa.domain import data
from infinexa.domain.apps import App
from infinexa.domain.data import DataModel, Entity
from infinexa.domain.validation import ROW
from infinexa.persistence.database import Database
from infinexa.persistence.records import Records
from infinexa.persistence.runs import TAKEN_OVER, RunRow, Runs, RunStep
from infinexa.persistence.workflows import Workflows


class Feeds:
    def __init__(self, database: Database):
        self._database = database
        self._records, self._runs, self._workflows = Records(database), Runs(database), Workflows(database)
        self._seen: dict[str, tuple] = {}

    def collect(self, app: str) -> None:
        """The same, asked often: it looks only when a run has ended or the app was changed since the last time."""
        rows = self._database.read(
            """select a.workflow,a.version,(select max(finished) from runs r where r.workflow=a.workflow) from apps a
            where a.id=? and a.removed is null and a.workflow<>''""",
            app,
        )
        if not rows or rows[0][2] is None or self._seen.get(app) == tuple(rows[0]):
            return
        definition = self._database.read('select definition from app_versions where app=? and version=?', app, rows[0][1])[0][0]
        model = App.model_validate_json(definition).data
        if model and model.feeds:
            self.add(app, rows[0][0], model)
        self._seen[app] = tuple(rows[0])

    def add(self, app: str, workflow: str, model: DataModel) -> None:
        """Add a record for each finished step that a feed names. Each result is added once, whoever reads first."""
        known = self._records.known(app)
        new: list[tuple[str, str, dict[str, Any], str]] = []
        for run in reversed(self._runs.recent(100, workflow)):
            if run.finished is None:
                continue
            flow = rows = None
            for step in self._runs.steps(run.id):
                for feed in model.feeds:
                    if step.step != feed.step and not (step.step.startswith(feed.step + '_') and step.step[len(feed.step) + 1 :].isdigit()):
                        continue
                    entity = model.entity(feed.entity)
                    if entity is None or str(step.state) == 'skipped':
                        continue
                    flow = flow or self._workflows.version(run.workflow, run.version)
                    params = flow.step(step.step).params
                    rows = rows if rows is not None else self._runs.rows(run.id)
                    for result in rows.get(step.step) or [step]:
                        # The run that did it has added it.
                        if result.detail.startswith(TAKEN_OVER) or (isinstance(result, RunRow) and result.started is None):
                            continue
                        place = f'{step.step}.{result.n}' if isinstance(result, RunRow) else step.step
                        ident = hashlib.sha256(f'{run.id}/{place}/{feed.entity}'.encode()).hexdigest()[:32]
                        if ident not in known:
                            values = _fed(feed.values, entity, result, params, result.finished or run.finished)
                            new.append((ident, entity.name, values, entity.flow.first if entity.flow else ''))
        if new:
            with self._records.write() as c:
                for ident, entity_name, values, status in new:
                    if not c.execute('select 1 from records where id=?', (ident,)).fetchone():
                        self._records.add(c, app, entity_name, values, status, 'automation', ident)


def _fed(wanted: dict[str, str], entity: Entity, result: RunStep | RunRow, params: dict[str, Any], at: float) -> dict[str, Any]:
    """The fields of a record from one result."""
    own = result.value['values'] if isinstance(result, RunRow) else {}
    values: dict[str, Any] = {}
    for name, source in wanted.items():
        field = entity.field(name)
        if not field or field.formula:
            continue
        kind, _, key = source.partition('.')
        match kind:
            case 'output':
                raw = result.data.get(key, own.get(key))
            case 'param':
                raw = params.get(key)
                raw = ROW.sub(lambda m: own.get(m[1], ''), raw) if own and isinstance(raw, str) else raw
            case 'status':
                raw = str(result.state)
            case _:
                raw = dt.datetime.fromtimestamp(at).astimezone().isoformat()
        try:
            values[name] = data.convert(field, raw)
        except ValueError:
            values[name] = None
    return values
