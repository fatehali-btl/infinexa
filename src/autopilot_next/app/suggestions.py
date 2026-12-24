"""Ideas from the runs of the user's own apps. Nothing else is looked at, and nothing happens before the user says yes.

Each idea is a sentence that goes into a chat about the app, where it becomes an ordinary change with review and approval.
"""

import time
from collections import Counter
from typing import Any

from autopilot_next.app.studio import Studio
from autopilot_next.persistence.runs import RunState

SNOOZE = 7 * 86400
_DAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
_LOOK_BACK = 28 * 86400
STATES = ('accepted', 'dismissed', 'snoozed')


def ideas(studio: Studio, workspace: str, now: float | None = None) -> list[dict[str, Any]]:
    found, now = [], now or time.time()
    for saved in studio.store.all(workspace):
        if saved.archived or not saved.workflow:
            continue
        runs = [r for r in studio.services.runs.recent(60, saved.workflow) if now - r.started < _LOOK_BACK and r.finished]
        kinds = {s.capability for s in saved.app.steps}
        idea = {'app': saved.id, 'name': saved.app.name}
        if saved.app.trigger.kind == 'manual':
            starts = {time.strftime('%Y-%m-%d', time.localtime(r.started)): time.localtime(r.started) for r in runs if r.reason == 'Started by you'}
            hours = Counter(t.tm_hour for t in starts.values()).most_common(1)
            if hours and hours[0][1] >= 3:
                hour, times = hours[0]
                days = {t.tm_wday for t in starts.values() if t.tm_hour == hour}
                often = f'every {_DAYS[next(iter(days))]}' if len(days) == 1 else 'every weekday' if max(days) < 5 else 'every day'
                found.append(idea | {
                    'key': f'schedule:{saved.id}', 'title': f'Run it {often} at {hour}:00?',
                    'why': f'You started it on {times} days at about {hour}:00.', 'ask': f'Run it {often} at {hour}:00.',
                })  # fmt: skip
        failed = 0
        for run in runs:
            if run.state is not RunState.ATTENTION:
                break
            failed += 1
        if failed >= 3 and 'notify.show' not in kinds:
            found.append(idea | {
                'key': f'notify:{saved.id}', 'title': 'Get a message when it fails?', 'why': f'The last {failed} runs did not work.',
                'ask': 'Notify me with a message about the result.',
            })  # fmt: skip
    return found


def current(studio: Studio, workspace: str, user: str) -> list[dict[str, Any]]:
    """Ideas that this person has not answered."""
    rows = studio.services.database.read('select key,state,until from suggestions where user=?', user)
    hidden = {r['key'] for r in rows if r['state'] != 'snoozed' or (r['until'] or 0) > time.time()}
    return [i for i in ideas(studio, workspace) if i['key'] not in hidden]


def answer(studio: Studio, user: str, key: str, state: str) -> None:
    if state not in STATES or len(key) > 100:
        raise ValueError('This answer is not possible.')
    with studio.services.database.write() as c:
        c.execute('insert or replace into suggestions values(?,?,?,?)', (user, key, state, time.time() + SNOOZE if state == 'snoozed' else None))
