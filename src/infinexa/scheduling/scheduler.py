"""Starts what is due on this computer.

Schedules of workflows that n8n owns are not looked at here, because n8n keeps them. Watched folders are always
watched here, because n8n cannot see this computer.
"""

import contextlib
import logging
import time
from collections.abc import Callable
from typing import Any

from infinexa.domain.workflow import FileTrigger, GitTrigger, Owner, RecordTrigger, RunTrigger, ScheduleTrigger, SystemTrigger
from infinexa.engine.port import Engine
from infinexa.kernel.encoding import digest, encode
from infinexa.persistence.record_starts import FOUND, MOST, RecordStarts
from infinexa.persistence.runs import AlreadyStarted, StillRunning
from infinexa.persistence.settings import Settings
from infinexa.persistence.workflows import Saved, Workflows
from infinexa.scheduling import calendar
from infinexa.scheduling.watch import Watch

log = logging.getLogger(__name__)
# A start this late still counts as on time for a workflow that skips missed ones.
LATE = 180
# Seconds between looks at a repository.
GIT_EVERY = 10
_RESULTS = {'success': ('Completed',), 'failure': ('Needs attention', 'Unknown'), 'any': ('Completed', 'Needs attention', 'Unknown')}
_HAPPENED = {'New file': 'new', 'Changed file': 'changed', 'Renamed file': 'renamed', 'Deleted file': 'deleted'}


class Scheduler:
    def __init__(
        self,
        workflows: Workflows,
        settings: Settings,
        engines: dict[Owner, Engine],
        clock: Callable[[], float] = time.time,
        *,
        head: Callable[[str, str], str] | None = None,
        signed_in: Callable[[], float] | None = None,
        records: RecordStarts | None = None,
    ):
        """head gives the newest commit of a branch, signed_in the time at which the person came to this computer."""
        self._workflows, self._settings, self._engines, self._clock = workflows, settings, engines, clock
        self._head, self._signed_in, self._records = head, signed_in, records
        self._looked: dict[str, float] = {}
        self._watches: dict[str, tuple[tuple[int, float], Watch]] = {}

    def tick(self) -> None:
        if self._settings.get('paused'):
            return
        for owner in Owner:
            for saved in self._workflows.active(owner):
                trigger = saved.workflow.trigger
                try:
                    if isinstance(trigger, ScheduleTrigger) and owner is Owner.LOCAL:
                        self._schedule(saved, trigger)
                    elif isinstance(trigger, FileTrigger):
                        self._files(saved, trigger)
                    elif isinstance(trigger, RunTrigger):
                        self._runs(saved, trigger)
                    elif isinstance(trigger, GitTrigger) and self._head:
                        self._commits(saved, trigger, self._head)
                    elif isinstance(trigger, SystemTrigger) and self._signed_in:
                        self._sign_in(saved, self._signed_in())
                    elif isinstance(trigger, RecordTrigger) and self._records:
                        self._recorded(saved, trigger, self._records)
                except (ValueError, OSError) as error:
                    self._problem(saved.id, str(error))
                except Exception:
                    log.exception('Automation %s could not be checked', saved.id)

    def _problem(self, ident: str, text: str) -> None:
        if self._workflows.problem(ident) != text:
            self._workflows.set_problem(ident, text or None)

    def _schedule(self, saved: Saved, trigger: ScheduleTrigger) -> None:
        now = self._clock()
        cursor, _ = self._workflows.watching(saved.id)
        planned = calendar.latest(trigger.cron, trigger.zone, cursor, now)
        if planned is None:
            return
        if trigger.missed == 'skip' and now - planned > LATE:
            self._workflows.set_cursor(saved.id, planned)
            return
        late = now - planned > LATE
        try:
            self._engines[Owner.LOCAL].start(saved, 'Schedule, after a missed start' if late else 'Schedule', f'schedule:{saved.id}:{planned:.0f}', [])
        except AlreadyStarted:
            pass
        except ValueError as error:
            # Also moves on, so that one refused start is not tried again every second.
            self._workflows.set_cursor(saved.id, planned)
            self._problem(saved.id, f'The start at {time.strftime("%H:%M", time.localtime(planned))} was left out. {error}')
            return
        self._workflows.set_cursor(saved.id, planned)
        self._problem(saved.id, '')

    def _begin(self, saved: Saved, reason: str, key: str, files: list[str], given: dict[str, Any] | None = None) -> None:
        with contextlib.suppress(AlreadyStarted):
            self._engines[saved.workflow.owner].start(saved, reason, key, files, '', given)
        self._problem(saved.id, '')

    def _runs(self, saved: Saved, trigger: RunTrigger) -> None:
        """Runs that ended since the last look. A stopped one is no result, so nothing follows it."""
        since, _ = self._workflows.watching(saved.id)
        for run, name, finished in self._workflows.ended(trigger.workflow, since, _RESULTS[trigger.result]):
            self._begin(saved, f'After {name}', f'run:{saved.id}:{run}', [])
            self._workflows.set_cursor(saved.id, finished)

    def _commits(self, saved: Saved, trigger: GitTrigger, head: Callable[[str, str], str]) -> None:
        now = self._clock()
        if now - self._looked.get(saved.id, 0) < GIT_EVERY:
            return
        self._looked[saved.id] = now
        try:
            commit = head(trigger.folder, trigger.branch)
        except RuntimeError as error:
            raise ValueError(f'{trigger.folder} could not be read. {error}') from error
        if not commit:
            raise ValueError(f'There is no branch {trigger.branch} in {trigger.folder}.')
        _, handled = self._workflows.watching(saved.id)
        if handled is None:
            # The state at the first look is no event.
            self._workflows.set_handled(saved.id, {'commit': commit})
        elif handled.get('commit') != commit:
            self._begin(saved, f'New commit {commit[:8]} on {trigger.branch}', f'git:{saved.id}:{handled.get("commit", "")[:12]}:{commit}', [])
            self._workflows.set_handled(saved.id, {'commit': commit})

    def _sign_in(self, saved: Saved, at: float) -> None:
        since, _ = self._workflows.watching(saved.id)
        if at > since:
            self._begin(saved, 'After you signed in', f'system:{saved.id}:{at:.0f}', [])
            self._workflows.set_cursor(saved.id, max(at, self._clock()))

    def _recorded(self, saved: Saved, trigger: RecordTrigger, records: RecordStarts) -> None:
        """One run for each record, one after the other. The key holds the number of the entry, so a loss between the two writes starts nothing twice."""
        _, handled = self._workflows.watching(saved.id)
        if handled is None:
            # What was there at the first look is no event.
            self._workflows.set_handled(saved.id, records.begin(trigger))
            return
        records.collect(trigger.app)
        if trigger.event in FOUND:
            self._began(saved, trigger, records, handled)
            return
        done = handled['entry']
        # Asked every second, so the records are read only when something is new and it could start.
        if (newest := records.newest(trigger.app)) <= done or self._workflows.busy(saved.id):
            return
        source = records.check(saved.workflow)
        assert source  # noqa: S101 - the trigger is one of a record
        entries = records.since(trigger, source, done)
        for number, event in entries:
            if event:
                given = {'title': event.title, 'values': event.values}
                try:
                    self._begin(saved, source.happens(trigger), f'record:{saved.id}:{number}', [], given)
                except StillRunning:
                    return  # The next one waits for its turn.
                self._workflows.set_handled(saved.id, {'entry': number})
        # When it was cut off, the next look goes on from there.
        self._workflows.set_handled(saved.id, {'entry': max(newest, entries[-1][0]) if len(entries) < MOST else entries[-1][0]})
        self._problem(saved.id, '')

    def _began(self, saved: Saved, trigger: RecordTrigger, records: RecordStarts, handled: dict[str, Any]) -> None:
        """Records that began to meet a condition. They are put in line first, together with who meets it now, and leave it when their run is there."""
        if records.quiet(trigger, handled):
            return
        source = records.check(saved.workflow)
        assert source  # noqa: S101 - the trigger is one of a record
        now = records.look(trigger, source, handled)
        if now != handled:
            self._workflows.set_handled(saved.id, now)
        while now['waiting'] and not self._workflows.busy(saved.id):
            (ident, number, day), *rest = now['waiting']
            if event := records.waited(trigger, source, ident, number):
                given = {'title': event.title, 'values': event.values}
                try:
                    self._begin(saved, source.happens(trigger), f'record:{saved.id}:{number}:{day}:{ident}', [], given)
                except StillRunning:
                    return
            now = {**now, 'waiting': rest}
            self._workflows.set_handled(saved.id, now)
        self._problem(saved.id, '')

    def _files_starting(self, ident: str, state: dict | None) -> None:
        others = {k: v for k, v in self._settings.get('files_starting').items() if k != ident}
        self._settings.set('files_starting', others | ({ident: state} if state else {}))

    def _after_a_loss(self, ident: str, since: float, handled: dict | None) -> dict | None:
        """What was handled, with the files of a run that began just before the process was lost. Otherwise they would start a second one."""
        left = self._settings.get('files_starting').get(ident)
        if not left:
            return handled
        if left['since'] == since and self._workflows.begun(left['key']):
            handled = left['handled']
            self._workflows.set_handled(ident, handled or {})
        self._files_starting(ident, None)
        return handled

    def _files(self, saved: Saved, trigger: FileTrigger) -> None:
        now = self._clock()
        since, handled = self._workflows.watching(saved.id)
        # Approving or switching on again begins anew, also for the same version.
        mark, watch = self._watches.get(saved.id, (None, None))
        if watch is None or mark != (saved.version, since):
            spec = {'kind': trigger.event, 'folder': trigger.folder, 'pattern': trigger.pattern, 'subfolders': trigger.subfolders}
            watch = Watch(spec, self._after_a_loss(saved.id, since, handled))
            self._watches[saved.id] = ((saved.version, since), watch)
        if watch.look(now):
            self._workflows.set_handled(saved.id, watch.handled or {})
        if not (names := watch.ready(now)):
            return
        # What is gone has no state of its own any more, so its last one tells two events apart.
        entries = {name: watch.current.get(name) or (watch.handled or {}).get(name) for name in names}
        key = f'files:{saved.id}:{digest(encode(entries))}'
        reason = f'{len(names)} {_HAPPENED[trigger.event]} file{"" if len(names) == 1 else "s"}'
        # The run and what was handled are two writes. When this process is lost between them, the next one has to know that they belong together.
        self._files_starting(saved.id, {'since': since, 'key': key, 'handled': watch.after(names)})
        try:
            self._engines[saved.workflow.owner].start(saved, reason, key, [str(p) for p in watch.paths(names)])
        except AlreadyStarted:
            log.info('Files of %s were handled before', saved.id)
        watch.done(names)
        self._workflows.set_handled(saved.id, watch.handled or {})
        self._files_starting(saved.id, None)
        self._problem(saved.id, '')
