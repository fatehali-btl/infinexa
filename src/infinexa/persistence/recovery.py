"""Going on with a run that did not finish, also after its app was changed.

A plan says for each step of the app as it is now what becomes of it, and why. It is worked out when it is shown and again when
the run starts, from what the ledger knows and never from a guess. Three things it never does: repeat an effect that took place,
go on while the outcome of something is unknown, and use a result for something it was not made for. Where one of them would
follow, the plan is not possible and says why.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

from infinexa.domain.capabilities import CATALOGUE, OTHER_APP
from infinexa.domain.validation import MENTION
from infinexa.domain.workflow import FROM_TRIGGER, Owner, Step, Workflow
from infinexa.kernel.encoding import digest, encode
from infinexa.kernel.status import DONE, SUCCESS, Status
from infinexa.persistence.runs import Run, RunRow, Runs, RunState
from infinexa.persistence.workflows import Saved, Workflows

APPROVE = 'person.approve'
# Done again without harm although an operation that failed is not repeated by itself: a question, and a message on this screen.
HARMLESS = frozenset({APPROVE, 'notify.show'})
# These change how long and how often a step works, and not what it does.
_ROOM = {'id', 'title', 'timeout', 'retries', 'most', 'after'}
WORKED = SUCCESS - {Status.NOT_APPLICABLE}
NOTHING_YET = frozenset({Status.PENDING, Status.CANCELLED, Status.SKIPPED, Status.NOT_APPLICABLE})


class Fate(StrEnum):
    KEEP = 'keep'  # Its result is taken over.
    REST = 'rest'  # The rows that worked are taken over and the others are done.
    RUN = 'run'  # It did not work or was not reached.
    AGAIN = 'again'  # It worked, and is done again for a reason. Never something with an effect.
    NEW = 'new'
    STOP = 'stop'  # It stands in the way.


@dataclass(frozen=True)
class Past:
    """What an earlier attempt left of a step."""

    step: Step
    run: Run
    state: Status
    rows: list[RunRow]
    bindings: dict[str, str] | None
    # Whether anything took place that must not be repeated.
    effect: bool
    inner: Run | None

    @property
    def done(self) -> bool:
        return self.state in WORKED

    @property
    def rows_done(self) -> list[RunRow]:
        return [r for r in self.rows if r.state in DONE]


@dataclass(frozen=True)
class Item:
    step: str
    title: str
    fate: Fate
    why: str = ''
    # The step whose result is taken over. Another name when the steps were numbered anew.
    source: str = ''
    kept: int = 0
    # Whether something of it took place already that must not be repeated.
    effect: bool = False
    capability: str = ''


@dataclass(frozen=True)
class Plan:
    run: str
    version: int
    items: tuple[Item, ...] = ()
    # Why nothing can go on, besides what the steps say.
    stops: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    # Steps, or rows of them, for which an earlier result must not be used any more.
    anew: dict[str, list[int] | None] = field(default_factory=dict)
    past: dict[str, Past] = field(default_factory=dict, compare=False, repr=False)

    @property
    def possible(self) -> bool:
        return not self.stops and all(i.fate is not Fate.STOP for i in self.items)

    @property
    def useful(self) -> bool:
        """Whether anything is kept. Otherwise it is the same as a new run."""
        return any(i.fate in (Fate.KEEP, Fate.REST) for i in self.items)

    @property
    def reasons(self) -> list[str]:
        return [*self.stops, *(f'“{i.title}” {i.why}' for i in self.items if i.fate is Fate.STOP)]

    @property
    def token(self) -> str:
        """What a person saw. A start with another plan than that is refused."""
        return digest(encode([self.run, self.version, [[i.step, i.fate, i.source, i.kept] for i in self.items], list(self.stops), self.anew]))[:32]


def title_of(step: Step) -> str:
    capability = CATALOGUE.get(step.capability)
    return step.title or (capability.title if capability else step.capability)


def _harmless(step: Step) -> bool:
    capability = CATALOGUE.get(step.capability)
    return bool(capability) and (capability.repeatable or step.capability in HARMLESS)


def _does(step: Step) -> str:
    """What a step does, apart from its name and the time it may take."""
    capability = CATALOGUE.get(step.capability)
    body = {k: v for k, v in step.model_dump(mode='json').items() if k not in _ROOM}
    body['params'] = (capability.defaults() if capability else {}) | body['params']
    return encode(body)


def _uses(step: Step) -> set[str]:
    """The steps whose results it works with."""
    said = {name for v in step.params.values() if isinstance(v, str) for name, _ in MENTION.findall(v)}
    return (said | {step.over, step.files_from}) - {'', FROM_TRIGGER}


class Recovery:
    def __init__(self, workflows: Workflows, runs: Runs):
        self._workflows, self._runs = workflows, runs

    # What there is.

    def past(self, run: Run) -> dict[str, Past]:
        """The latest attempt that got to each step. A step keeps rows that worked, also when a later attempt did not reach it."""
        found: dict[str, Past] = {}
        ended: set[str] = set()
        redo: dict[str, set[int]] = {}
        for ident in (run.id, *self._runs.earlier(run.id)):
            one = run if ident == run.id else self._runs.get(ident)
            for past in self._of_run(one):
                name, before = past.step.id, found.get(past.step.id)
                if name not in ended and (before is None or (before.state in NOTHING_YET and not before.rows and (past.effect or past.rows_done))):
                    found[name] = _without(past, redo.get(name))
            for name, rows in self._runs.anew(ident).items():
                if rows is None:
                    ended.add(name)
                else:
                    redo.setdefault(name, set()).update(rows)
        return found

    def _of_run(self, run: Run) -> Iterator[Past]:
        flow = self._workflows.version(run.workflow, run.version)
        approved = self._workflows.bindings_at(run.workflow, run.version, run.started)
        rows = self._runs.rows(run.id)
        for done in self._runs.steps(run.id):
            step, own = flow.step(done.step), rows.get(done.step, [])
            inner = self._runs.inner(run.id, step.id) if step.capability == OTHER_APP else None
            some = done.state in WORKED or any(r.state in WORKED for r in own)
            inside = any(p.effect for p in self.past(inner).values()) if inner else some
            effect = inside if step.capability == OTHER_APP else some and not _harmless(step)
            yield Past(step, run, done.state, own, None if approved is None else approved.get(step.id, {}), effect, inner)

    def effects(self, run: Run) -> list[str]:
        """What took place, or may have, and would take place once more in a run from the beginning."""
        said = []
        for past in self.past(run).values():
            number = sum(r.state in WORKED for r in past.rows)
            if past.state is Status.UNKNOWN:
                said.append(f'{title_of(past.step)}: nobody knows yet whether it took effect')
            elif past.effect:
                said.append(title_of(past.step) + (f': {number} of {len(past.rows)}' if past.rows else ''))
        return said

    # What becomes of it.

    def plan(self, run: Run, saved: Saved) -> Plan:
        stops, notes = self._outside(run, saved)
        past, flow = self.past(run), saved.workflow
        approval = self._workflows.approval(saved.id, saved.version)
        now = approval.bindings if approval else None
        sources = self._match(flow, past, now)
        # Steps of an app may name each other in any order, so each one is looked at after those it follows or uses.
        fates: dict[str, Item] = {}
        above: dict[str, set[str]] = {}
        for step in _in_order(flow):
            direct = {*step.after, *_uses(step)} & above.keys()
            above[step.id] = direct.union(*(above[d] for d in direct))
            source = sources.get(step.id)
            fates[step.id] = self._fate(step, past.get(source) if source else None, now, fates, above[step.id])
        anew: dict[str, list[int] | None] = {}
        self._ask_again(flow, past, fates, above, now, anew)
        self._look_again(flow, past, fates, above)
        self._trigger(run, flow, fates, stops)
        self._gone(flow, past, sources, fates, stops, notes)
        for name, item in fates.items():
            if item.fate in (Fate.AGAIN, Fate.NEW) or (item.fate is Fate.RUN and item.source and past[item.source].rows_done):
                anew[name] = None
        return Plan(run.id, saved.version, tuple(fates[s.id] for s in flow.steps), tuple(stops), tuple(notes), anew, past)

    def _outside(self, run: Run, saved: Saved) -> tuple[list[str], list[str]]:
        """What does not depend on a single step."""
        stops, notes = [], []
        if run.workflow != saved.id:
            stops.append('This run belongs to another app.')
        if run.finished is None:
            stops.append('This run is still going on.')
        if run.state is RunState.UNKNOWN or any(s.state is Status.UNKNOWN for s in self._runs.steps(run.id)):
            stops.append('Nobody knows yet whether a step took effect. Look at the service or folder and say it in this run first.')
        # The results of the runs that this one repeats are taken over as well.
        if any(self._runs.without_files(r) for r in (run.id, *self._runs.earlier(run.id))):
            stops.append('This run came with a backup, and the files that it made are not known on this computer. Start the app from its beginning.')
        if Owner.N8N in (run.owner, saved.workflow.owner):
            stops.append('n8n runs an app from its beginning and cannot go on in the middle.')
        if later := self._runs.continued(run.id):
            stops.append(f'A later run went on from here already ({later.state.lower()}). Go on from that one.')
        elif not run.files and not self._runs.given(run.id) and self._runs.started_after(run):
            notes.append('The app ran again since then. What that run did is not known to this one and could be done a second time.')
        return stops, notes

    @staticmethod
    def _match(flow: Workflow, past: dict[str, Past], now: dict[str, dict[str, str]] | None) -> dict[str, str]:
        """Which earlier step each step continues. Steps that are made for the rows of a table are numbered, so they may have moved."""

        def same(step: Step, before: Past) -> bool:
            return _does(step) == _does(before.step) and (now is None or before.bindings == now.get(step.id, {}))

        found = {s.id: s.id for s in flow.steps if s.id in past and same(s, past[s.id])}
        for step in flow.steps:
            if step.id not in found:
                free = [n for n, p in past.items() if n not in found.values() and p.done and not p.rows and same(step, p)]
                if free:
                    found[step.id] = free[0]
        for step in flow.steps:
            if step.id not in found and step.id in past and step.id not in found.values() and step.capability == past[step.id].step.capability:
                found[step.id] = step.id
        return found

    def _fate(
        self, step: Step, before: Past | None, now: dict[str, dict[str, str]] | None, fates: dict[str, Item], above: set[str]
    ) -> Item:  # fmt: skip
        title = title_of(step)
        if before is None:
            return Item(step.id, title, Fate.NEW, 'is new.', capability=step.capability)

        def item(fate: Fate, why: str = '', kept: int = 0) -> Item:
            return Item(step.id, title, fate, why, before.step.id, kept, before.effect, step.capability)

        changed = _does(step) != _does(before.step) or (now is not None and before.bindings != now.get(step.id, {}))
        cause = next((fates[a] for a in sorted(above) if fates[a].fate in (Fate.AGAIN, Fate.NEW) and fates[a].capability != APPROVE), None)
        some = len(before.rows_done)
        if step.capability == OTHER_APP and before.inner and not before.done:
            return self._inside(step, before, before.inner, cause, item)
        if cause:
            if before.effect:
                reason = 'is new' if cause.fate is Fate.NEW else 'has to be done again'
                return item(Fate.STOP, f'took effect already and follows “{cause.title}”, which {reason}. It would have to be repeated for the new result.')
            return item(Fate.AGAIN, f'follows “{cause.title}”.') if before.done else item(Fate.RUN)
        if changed:
            if before.done or (some and step.over != before.step.over):
                if before.effect:
                    return item(Fate.STOP, 'took effect with the earlier settings. The changed ones would mean doing it once more.')
                return item(Fate.AGAIN, 'was changed.')
            if some and before.effect:
                return item(Fate.REST, 'was changed. What worked stays as it is, the changed settings count for the rest.', some)
            return item(Fate.RUN, 'was changed.')
        if before.done:
            # More rows may come from the step before it now.
            if step.over in fates and fates[step.over].fate in (Fate.RUN, Fate.REST):
                return item(Fate.REST, '', some)
            return item(Fate.KEEP, '', some)
        return item(Fate.REST, '', some) if some else item(Fate.RUN)

    def _inside(self, step: Step, before: Past, inner: Run, cause: Item | None, item: Any) -> Item:
        """An app inside this one goes on by the same rules."""
        if not before.effect and inner.finished is not None and inner.state is not RunState.UNKNOWN:
            return item(Fate.RUN)
        if step.params.get('app') != inner.workflow or cause:
            return item(Fate.STOP, f'did a part of its work already in “{inner.name}”, and something else would run now.')
        try:
            plan = self.plan(inner, self._workflows.get(inner.workflow))
        except ValueError as error:
            return item(Fate.STOP, f'cannot go on: {error}')
        return item(Fate.REST, 'goes on inside.') if plan.possible else item(Fate.STOP, f'cannot go on: {" ".join(plan.reasons)}')

    @staticmethod
    def _ask_again(
        flow: Workflow, past: dict[str, Past], fates: dict[str, Item], above: dict[str, set[str]], now: Any, anew: dict[str, list[int] | None]
    ) -> None:  # fmt: skip
        """A yes was given for what the steps after it did then. When one of those is another one now, it is asked for again."""

        def another(name: str) -> bool:
            item = fates[name]
            if item.fate is Fate.NEW:
                return not _harmless(flow.step(name))
            if item.fate not in (Fate.RUN, Fate.REST) or _harmless(flow.step(name)):
                return False
            old = past[item.source]
            return _does(flow.step(name)) != _does(old.step) or (now is not None and old.bindings != now.get(name, {}))

        for step in flow.steps:
            item = fates[step.id]
            if step.capability != APPROVE or item.fate not in (Fate.KEEP, Fate.REST):
                continue
            after = [n for n, names in above.items() if step.id in names and another(n)]
            if not after:
                continue
            why = f'is asked again, because “{fates[after[0]].title}” was changed.'
            rows = past[item.source].rows
            if not rows:
                fates[step.id] = replace(item, fate=Fate.AGAIN, why=why, kept=0)
                continue
            # A row whose effect took place needs no second yes. The others do.
            handled = [r for n in after if flow.step(n).over == step.id for r in past[fates[n].source].rows_done] if all(fates[n].source for n in after) else []
            again = []
            for row in rows:
                match = next((h for h in handled if _comes_from(h, row)), None)
                if match:
                    handled.remove(match)
                elif row.state in DONE:
                    again.append(row.n)
            left = len([r for r in rows if r.state in DONE]) - len(again)
            fates[step.id] = replace(item, fate=Fate.REST if left else Fate.AGAIN, why=why, kept=left)
            if left:
                anew[step.id] = again

    @staticmethod
    def _look_again(flow: Workflow, past: dict[str, Past], fates: dict[str, Item], above: dict[str, set[str]]) -> None:
        """What only reads and followed something that failed may find something else now. Unless an effect was made from what it found."""
        for step in flow.steps:
            item, capability = fates[step.id], CATALOGUE.get(step.capability)
            if item.fate is not Fate.KEEP or not capability or not capability.repeatable:
                continue
            before = next((fates[a] for a in sorted(above[step.id]) if fates[a].fate in (Fate.RUN, Fate.REST)), None)
            built = any(step.id in names and fates[n].effect for n, names in above.items())
            if before and not built:
                fates[step.id] = replace(item, fate=Fate.AGAIN, why=f'follows “{before.title}”.', kept=0)

    def _trigger(self, run: Run, flow: Workflow, fates: dict[str, Item], stops: list[str]) -> None:
        """The files or the record that started the run are used again, so they have to be of the same kind."""
        if not run.files and not self._runs.given(run.id):
            return
        then = self._workflows.version(run.workflow, run.version).trigger
        uses = any(FROM_TRIGGER in (s.over, s.files_from) and fates[s.id].fate is not Fate.KEEP for s in flow.steps)
        if uses and then != flow.trigger:
            stops.append('What starts the app was changed, and steps that are left work with what started this run.')

    @staticmethod
    def _could_repeat(gone: Step, item: Item, flow: Workflow, past: dict[str, Past]) -> bool:
        if item.fate is Fate.NEW:
            return not _harmless(flow.step(item.step))
        return (
            item.fate in (Fate.RUN, Fate.REST)
            and past[item.source].step.capability == gone.capability
            and _does(flow.step(item.step)) != _does(past[item.source].step)
        )

    def _gone(self, flow: Workflow, past: dict[str, Past], sources: dict[str, str], fates: dict[str, Item], stops: list[str], notes: list[str]) -> None:
        """Steps that took effect and are no longer there. Something that came in their place could do the same once more."""
        left = [p for n, p in past.items() if p.effect and n not in sources.values()]
        for before in left:
            title = title_of(before.step)
            twin = next((i for i in fates.values() if self._could_repeat(before.step, i, flow, past)), None)
            if twin:
                stops.append(f'“{title}” took effect and is not in the app any more. “{twin.title}” could do the same a second time.')
            else:
                notes.append(f'“{title}” took effect and is not in the app any more. What it did stays.')


def _without(past: Past, rows: set[int] | None) -> Past:
    """Without the rows that a later attempt wanted to do again and did not get to."""
    if not rows:
        return past
    left = [replace(r, state=Status.CANCELLED) if r.n in rows else r for r in past.rows]
    return replace(past, rows=left, state=Status.CANCELLED)


def _comes_from(later: RunRow, row: RunRow) -> bool:
    """Whether a row was made from the one of the step before: it has all its values, and perhaps more."""
    has, wanted = later.value.get('values', {}), row.value.get('values', {})
    return later.value.get('file') == row.value.get('file') and all(has.get(k) == v for k, v in wanted.items())


def _in_order(flow: Workflow) -> list[Step]:
    try:
        return flow.ordered()
    except ValueError:
        return list(flow.steps)
