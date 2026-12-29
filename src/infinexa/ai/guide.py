"""Answers without any AI: it matches words to templates and reads paths and times. Works offline and costs nothing."""

import json
import re
from collections.abc import Iterator

from infinexa.ai.providers import Billing, Ready, Stop, Turn
from infinexa.domain.capabilities import CATALOGUE, relevant
from infinexa.domain.templates import TEMPLATES
from infinexa.domain.workflow import Step, Workflow

# Stands before the draft in what every provider is told.
DRAFT = 'The current draft. Answer with the whole changed automation when the user wants a change:'

_QUOTED = re.compile(r'["“”\']((?:[A-Za-z]:[\\/]|~[\\/]|\\\\)[^"“”\']+)["“”\']')
_PLAIN = re.compile(r'(?<![\w"“\'])((?:[A-Za-z]:[\\/]|~[\\/]|\\\\)[^\s"“”\',;]+)')
_KNOWN = re.compile(r'\b(downloads|documents|desktop|pictures|videos|music)\b', re.IGNORECASE)
_CLOCK = re.compile(r'\b([01]?\d|2[0-3])(?::([0-5]\d))?\s*(am|pm|baje|बजे)|\b([01]?\d|2[0-3]):([0-5]\d)\b', re.IGNORECASE)
# “every morning at 8” names an hour without saying so. “at 10 copies” does not.
_HOUR = re.compile(r'\b(?:at|um)\s+([01]?\d|2[0-3])(?=\s*(?:[.,;!?]|$|and\b|on\b|in\b|every\b|daily\b|instead\b|o.clock\b))', re.IGNORECASE)
# The part of the day that a time belongs to. The night shift, a nightly report or a folder of that name say nothing about it.
_LATE = re.compile(
    r'\b(?:every|each|in\s+the|at)\s+(evening|afternoon|night)\b|\b(evenings?|afternoons?|nights?)\s+(?:at\s+)?\d'
    r'|\d\s*(?:o.clock\s+)?(?:at|in\s+the)\s+(evening|afternoon|night)\b|\b(shaam|raat|dopahar)\b'
)
_EARLY = re.compile(r'\b(?:mornings?|subah|savere)\b')
_DAYS = {
    'sunday': 0, 'monday': 1, 'tuesday': 2, 'wednesday': 3, 'thursday': 4, 'friday': 5, 'saturday': 6,
    'ravivar': 0, 'somvar': 1, 'mangalvar': 2, 'budhvar': 3, 'guruvar': 4, 'shukravar': 5, 'shanivar': 6,
}  # fmt: skip
_DAILY = re.compile(r'\b(every ?day|daily|each day|every (?:evening|night|morning)|nightly|har din|roz|rozana)\b|रोज|हर दिन', re.IGNORECASE)
_WORKDAY = re.compile(r'\b(weekdays?|working days?|work days?)\b', re.IGNORECASE)
_ARRIVES = re.compile(r'\b(arrives?|appears?|new file|comes in|aaye|aati|aata)\b', re.IGNORECASE)
_FAILS = re.compile(r'\b(fails?|failure|error)\b', re.IGNORECASE)


def paths(text: str) -> list[str]:
    found = _QUOTED.findall(text)
    rest = _QUOTED.sub(' ', text)
    found += [p.rstrip('.') for p in _PLAIN.findall(rest)]
    found += [f'~/{name.capitalize()}' for name in _KNOWN.findall(_PLAIN.sub(' ', rest))]
    # In the order in which they were written: from where, to where.
    return sorted(dict.fromkeys(found), key=lambda p: text.casefold().find(p.removeprefix('~/').casefold()))


def schedule(text: str) -> str:
    """A cron expression for the usual ways to name a time, or ''."""
    low = text.casefold()
    minute, hour = 0, 9
    clock = _CLOCK.search(low)
    bare = _HOUR.search(low)
    part = None if _EARLY.search(low) else _LATE.search(re.sub(r'[a-z]:[\\/]\S*', ' ', low))
    word = next((w for w in part.groups() if w), '') if part else ''
    if found := clock or bare:
        hour, minute = (int(clock[1] or clock[4]), int(clock[2] or clock[5] or 0)) if clock else (int(found[1]), 0)
        half = clock[3] if clock else ''
        # “07:00” and “18:30” say it exactly.
        written = bool(clock and clock[4] and (clock[4].startswith('0') or hour > 12))
        if half == 'am' or (half != 'pm' and word.startswith(('night', 'raat')) and not written):
            # “12 at night” is midnight, and “2 at night” is before the morning.
            hour = 0 if hour == 12 else hour + 12 if half != 'am' and 6 <= hour < 12 else hour
        elif hour < 12 and (half == 'pm' or (word and not written)):
            hour += 12
    elif re.search(r'evening|night|shaam|raat', low):
        hour = 20
    days = [n for name, n in _DAYS.items() if re.search(rf'\b{name}s?\b', low)]
    if days:
        return f'{minute} {hour} * * {",".join(map(str, sorted(set(days))))}'
    if _WORKDAY.search(low):
        return f'{minute} {hour} * * 1-5'
    return f'{minute} {hour} * * *' if _DAILY.search(low) or clock else ''


def adjusted(system: str, text: str) -> Workflow | None:
    """The draft of the conversation at another time, for a follow-up such as “every day at 7 pm”."""
    cron = schedule(text)
    _, found, rest = system.rpartition(DRAFT)
    if not cron or not found:
        return None
    body, _ = json.JSONDecoder().raw_decode(rest[rest.index('{') :])
    return Workflow.model_validate(body | {'trigger': {'kind': 'schedule', 'cron': cron}})


def propose(text: str) -> Workflow | None:
    """The nearest template with what the text says about folders and time."""
    fitting = relevant(text)
    if not fitting:
        return None
    first = next((c for c in fitting if c.runs_on == 'desktop' and c.id != 'script.run'), None)
    if first is None:
        return None
    found = paths(text)
    arrives = bool(_ARRIVES.search(text))
    wanted = 'check_and_move' if arrives and any(c.id in ('files.check_table', 'files.move') for c in fitting) else ''
    template = next((t for t in TEMPLATES if t.id == wanted), None) or next((t for t in TEMPLATES if t.workflow.steps[0].capability == first.id), None)
    if template is None:
        return None
    body = template.workflow.model_dump(mode='json', exclude={'schema_version', 'owner'})
    if body['trigger']['kind'] == 'file':
        body['trigger']['folder'] = found[0] if found else ''
        if len(found) > 1:
            body['steps'][-1]['params']['folder'] = found[1]
        return Workflow.model_validate(body)
    cron = schedule(text)
    body['trigger'] = {'kind': 'schedule', 'cron': cron} if cron else {'kind': 'manual'}
    step = body['steps'][0]
    if first.id == 'files.backup':
        step['params'].update(zip(('folder', 'destination'), found, strict=False))
        if keep := re.search(r'(?:keep|latest|last|newest)\D{0,25}?(\d{1,3})\b|\b(\d{1,3})\s+(?:copies|backups|versions)', text, re.IGNORECASE):
            step['params']['keep'] = int(keep[1] or keep[2])
    elif first.param('folder') and first.id != 'script.run':
        step['params']['folder'] = found[0] if found else ''
    if first.id == 'git.reverse_merge' and found:
        merges = [Step(id=f'merge_{n}', capability=first.id, params={**step['params'], 'folder': p}) for n, p in enumerate(found, 1)]
        body['steps'] = [m.model_dump(mode='json') for m in merges]
        body['on_failure'] = 'continue'
    elif len(body['steps']) == 1 and _FAILS.search(text):
        teller = next((c for c in fitting if c.runs_on == 'n8n'), None)
        if teller:
            message = next(p.name for p in teller.params if p.name in ('text', 'description', 'body'))
            body['steps'].append(
                Step(id='tell', capability=teller.id, after=(step['id'],), when='failure', params={message: f'[[{step["id"]}]]'}).model_dump(mode='json')
            )
    return Workflow.model_validate(body)


class Guide:
    name, title, key_name = 'guide', 'Built-in guide (no AI)', ''
    # It reads and answers at once, so there is nothing to show in parts.
    billing, streams = Billing.NONE, False

    def ready(self) -> Ready:
        return Ready(True, 'Always available')

    def models(self) -> list[str]:
        return []

    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]:
        workflow = propose(turns[-1].text)
        said = 'This is the nearest template'
        if workflow is None and (workflow := adjusted(system, turns[-1].text)):
            said = 'I changed when it starts'
        if workflow is None:
            able = ', '.join(c.title.lower() for c in CATALOGUE.values() if c.runs_on == 'desktop')
            yield (
                f'I work without AI, so I only understand simple requests. I can: {able}.\n\n'
                'Try “Back up D:\\Work to E:\\Backup every day at 8 pm”, open Templates, or connect an AI in Settings.'
            )
            return
        body = workflow.model_dump(mode='json', exclude={'schema_version', 'owner'})
        yield f'{said}: **{workflow.name}**. Check the details below.\n\n'
        yield f'```automation\n{json.dumps(body, ensure_ascii=False)}\n```'
