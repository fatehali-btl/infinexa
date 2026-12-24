"""Steps that decide whether a run goes on, and that tell a person something."""

import re
import time
from email import message_from_binary_file, policy

from autopilot_next.agent.operations.files import incoming
from autopilot_next.agent.task import Task
from autopilot_next.kernel.encoding import digest
from autopilot_next.kernel.outcomes import Cancelled
from autopilot_next.kernel.redaction import clean
from autopilot_next.kernel.status import Status

_LARGEST_MAIL = 10_000_000
# Parts of a report that differ each time the same problem happens.
_CHANGING = re.compile(r'\b0x[0-9a-f]+\b|\b[0-9a-f]{8}-[0-9a-f-]{27}\b|\d+', re.IGNORECASE)
_EXCEPTION = re.compile(r'\b([A-Za-z_][\w.]{2,80}(?:Exception|Error))\b')


def notify(task: Task, a: dict, dry: bool) -> None:
    if dry:
        task.log(f'Would show: {a["text"]}')
        return
    assert task.database  # noqa: S101  Only a preview has none.
    with task.database.write() as c:
        c.execute('insert into notices(at,run,text) values(?,?,?)', (time.time(), task.run, clean(a['text'])[:2000]))
    task.log(a['text'][:2000])


def read_mail(task: Task, a: dict, dry: bool) -> None:
    """The words of an email are data. Nothing in them is ever carried out."""
    if task.files is None:
        task.log('The email is known only when the automation runs.')
        return
    files = incoming(task)
    if len(files) != 1:
        raise ValueError('This step reads one email at a time.')
    if files[0].stat().st_size > _LARGEST_MAIL:
        raise ValueError(f'{files[0].name} is larger than 10 MB.')
    with files[0].open('rb') as file:
        mail = message_from_binary_file(file, policy=policy.default)
    body = mail.get_body(('plain',))
    text = str(body.get_content()) if body else ''
    subject = str(mail.get('subject', ''))
    marks = [w.strip().casefold() for w in a['words'].split(',') if w.strip()]
    whole = f'{subject}\n{text}'
    if marks and not any(m in whole.casefold() for m in marks):
        task.log(f'“{subject}” reports no exception.')
        raise Cancelled('This email does not contain any of the words, so nothing follows.')
    named = _EXCEPTION.search(whole)
    kind = named[1] if named else subject
    first = next((line for line in text.splitlines() if named and named[1] in line), subject)
    task.data.update(subject=subject, sender=str(mail.get('from', '')), text=text[:8000], kind=kind, key=digest(_CHANGING.sub('#', f'{kind}|{first}'))[:16])
    task.output = files
    task.log(f'“{subject}” reports {kind}')


def first_time(task: Task, a: dict, dry: bool) -> Status | None:
    if dry:
        task.log('Would compare with what was handled before.')
        return None
    assert task.database  # noqa: S101
    key, now = digest(a['text'].strip().casefold()), time.time()
    with task.database.write() as c:
        c.execute('delete from remembered where app=? and at<?', (task.workflow, now - a['days'] * 86400))
        new = c.execute('insert or ignore into remembered values(?,?,?)', (task.workflow, key, now)).rowcount == 1
    task.data['new'] = new
    task.log('This is new.' if new else 'This was handled before, so nothing follows.')
    return None if new else Status.KNOWN


def fits(value: str, how: str, expected: str) -> bool:
    """Numbers are compared as numbers. Something that is no number is an error and not a silent no."""
    a, b = value.strip().casefold(), expected.strip().casefold()
    match how:
        case 'contains' | 'does not contain':
            if not b:
                raise ValueError('Enter what to compare with.')
            return (b in a) is (how == 'contains')
        case 'is' | 'is not':
            return (a == b) is (how == 'is')
        case 'is empty' | 'is not empty':
            return (not a) is (how == 'is empty')
    try:
        x, y = float(a), float(b)
    except ValueError:
        raise ValueError(f'“{value.strip()[:60]}” and “{expected.strip()[:60]}” must both be numbers for “{how}”.') from None
    return x > y if how == 'is more than' else x < y


def check(task: Task, a: dict, dry: bool) -> Status | None:
    if dry:
        task.log(f'Would go on only if “{a["value"]}” {a["how"]} “{a["expected"]}”.')
        return None
    good = fits(a['value'], a['how'], a['expected'])
    task.data['fits'] = good
    task.log(f'“{a["value"].strip()[:200]}” {a["how"]} “{a["expected"]}”: {"yes, so it goes on." if good else "no, so nothing follows."}')
    return None if good else Status.KNOWN


def ask(task: Task, a: dict, dry: bool) -> None:
    """Wait for a person. The time limit of the step is the time they have."""
    if dry:
        task.log(f'Would ask: {a["text"]}')
        return
    database = task.database
    assert database  # noqa: S101
    with database.write() as c:
        c.execute('insert into decisions(run,step,text,asked) values(?,?,?,?)', (task.run, task.step, clean(a['text'])[:20_000], time.time()))
    task.log('Waiting for a decision.')
    while True:
        answer = database.read('select answer from decisions where run=? and step=?', task.run, task.step)[0][0]
        if answer:
            break
        task.check()
        task.stop.wait(0.3)
    if answer != 'yes':
        raise Cancelled('Declined. Nothing was sent.')
    task.log('Agreed.')
