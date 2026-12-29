"""Makes and changes applications from ordinary words without any AI.

It knows no use case. It cuts a request into parts and looks up which installed capabilities say that they do what a
part asks for. A capability of a new extension takes part at once, because it brings its own words. It understands
simple sentences only; a model does better, and both hand over the same Plan, which is checked in the same way.
"""

import re
from dataclasses import dataclass, field
from typing import Any

from infinexa.ai.guide import paths, schedule
from infinexa.domain.apps import App, BadApp, ChartBlock, Input, Plan, PlanStep, ResultsBlock, SummaryBlock, Tab, check, design, with_step, with_trigger
from infinexa.domain.capabilities import CATALOGUE, Capability, Risk
from infinexa.domain.workflow import FileTrigger, GitTrigger, HookTrigger, ManualTrigger, RecordTrigger, RunTrigger, ScheduleTrigger, SystemTrigger

_COUNTED = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'
_NUMBERS = {w: n for n, w in enumerate(_COUNTED.split(), 1)}
_WORD = re.compile(r'[a-z\u0900-\u097f][a-z\u0900-\u097f-]*')
_PART = re.compile(r'[.;,!?]+(?:\s+|$)|\s+(?:and then|then|and also|and|aur|phir)\s+', re.IGNORECASE)
_RIGHT_AFTER = re.compile(r'\s*(?:(?:in|into|to|at|inside|from)\s+)?(?:the\s+)?(?:folder\s+)?["“]((?:[A-Za-z]:|~)?[\\/][^"“”]*)["”]', re.IGNORECASE)
_HOW_OFTEN = re.compile(r'\b(?:each|days? a week|month)\b', re.IGNORECASE)
_STANDS_IN = re.compile(r'C:\\(?:application\\)?placea+(?:\.\w+)?')
_EVERY = re.compile(r'\bevery\s+(\d+|[a-z]+)?\s*(minute|hour)s?\b', re.IGNORECASE)
_ARRIVES = re.compile(r'\b(?:when(?:ever)?|if|jab)\b[^.,;]*?\b(arrives?|appears?|comes in|is added|is saved|lands|received?|aaye|aata)\b', re.IGNORECASE)
_UNITS = {
    'ms': {'ms': 1, 'millisecond': 1, 'second': 1000, 'sec': 1000, 's': 1000, 'minute': 60_000},
    'MB': {'mb': 1, 'megabyte': 1, 'gb': 1000, 'gigabyte': 1000},
    'GB': {'gb': 1, 'gigabyte': 1, 'tb': 1000},
    'days': {'day': 1, 'week': 7, 'month': 30},
}
_FILE_KINDS = ((r'excel|xlsx|spreadsheet', '*.xlsx'), (r'\bcsv', '*.csv'), (r'\bpdf', '*.pdf'), (r'e-?mail|\bmail', '*.eml'), (r'image|photo|picture', '*.jpg'))
# A wish to decide during the run. It can stand anywhere in the request.
_ASK_FIRST = re.compile(
    r'\b(?:after|with|without|needs?|until|once|when|if|before|wait for|get|ask(?: me)? for)\b[^.,;]{0,25}'
    r'\b(?:approv\w*|permission|confirm\w*|consent|agree|say yes)\b'
    r'|\b(?:ask|check with|let) me\b[^.;]{0,25}\b(?:first|before|approve|decide|confirm)\b|\bprepare\b|\bdraft\b',
    re.IGNORECASE,
)
_PLURAL = re.compile(
    r'\b(repositories|repos|projects|apis|urls|websites|services|servers|folders|drives|applications|apps|programs|addresses)\b', re.IGNORECASE
)


@dataclass
class Composed:
    app: App
    values: dict[str, Any]
    # Parts of the request that no capability covers. They are told to the user instead of being passed over.
    unclear: list[str]
    # What works differently than the words may suggest.
    notes: list[str] = field(default_factory=list)


def _words(text: str) -> set[str]:
    return set(_WORD.findall(text.casefold()))


def _number(text: str) -> int | None:
    return int(text) if text.isdigit() else _NUMBERS.get(text.casefold())


def _numbers_as_digits(text: str) -> str:
    return re.sub(r'[A-Za-z]+', lambda m: str(_NUMBERS[m[0].casefold()]) if m[0].casefold() in _NUMBERS else m[0], text)


# Words of Hindi, in Latin and Devanagari letters, and other ways to say something, with what they mean here. Longer ones stand first.
_HINDI = tuple(
    (re.compile(rf'(?<![\w\u0900-\u097f])(?:{old})(?![\w\u0900-\u097f])', re.IGNORECASE), new)
    for old, new in (
        (r'(?:show|give) (?:me )?(?:a )?(?:message|notification|pop-?up)', 'notify me'),
        (r'(?:subah|सुबह)\s+(?:ke\s+|के\s+)?(\d{1,2}(?::\d\d)?)\s*(?:baje|बजे)', r'at \1 AM'),
        (r'(?:dopahar|दोपहर|sham|shaam|शाम|raat|रात)\s+(?:ko\s+|ke\s+|को\s+|के\s+)?(\d{1,2}(?::\d\d)?)\s*(?:baje|बजे)', r'at \1 PM'),
        (r'har subah|हर सुबह|roz subah|रोज़? सुबह', 'every morning'), (r'har (?:shaam|sham)|हर शाम', 'every evening'), (r'har raat|हर रात', 'every night'),
        (r'har din|हर दिन|roz(?:ana|aana)?|रोज़?|रोज़ाना|रोजाना', 'every day'), (r'har ghante|हर घंटे|har ghanta', 'every hour'),
        (r'har (?:hafte|hafta)|हर हफ्ते|हर सप्ताह', 'every monday'), (r'har|हर', 'every'), (r'minat|मिनट', 'minutes'), (r'ghante|घंटे', 'hours'),
        (r'somvar|सोमवार', 'monday'), (r'mangalvar|मंगलवार', 'tuesday'), (r'budhvar|बुधवार', 'wednesday'), (r'guruvar|गुरुवार', 'thursday'),
        (r'shukravar|शुक्रवार', 'friday'), (r'shanivar|शनिवार', 'saturday'), (r'ravivar|रविवार', 'sunday'),
        (r'mujhe (?:bata(?:o|na|dena| do| dena)?|suchit karo)|bata(?:o|na| do| dena)|मुझे बता(?:ओ|ना| दो| देना)|बता(?:ओ|ना| दो| देना)', 'notify me'),
        (r'dikha(?:o|na| do)|दिखा(?:ओ|ना| दो)', 'show me'), (r'dh(?:oo|u)ndh?(?:o|na)?|khoj(?:o|na)|ढूंढ(?:ो|ना)|ढूँढ(?:ो|ना)|खोज(?:ो|ना)', 'find'),
        (r'khol(?:o|na| do)|खोल(?:ो|ना| दो)', 'open'), (r'bhej(?:o|na| do)|भेज(?:ो|ना| दो)', 'send'),
        (r'(?:check|jaa?nch) (?:karo|karna|kar do)|jaa?ncho|जाँच(?:ो|ना)?(?: करो| करना)?|जांच(?:ो|ना)?(?: करो| करना)?|देखो|चेक करो', 'check'),
        (r'back ?up (?:lo|lena|le lo|karo|karna|banao)|बैकअप (?:लो|लेना|करो|बनाओ)', 'back up'),
        (r'copy (?:karo|karna|kar do)|नकल करो|कॉपी करो', 'copy'), (r'merge (?:karo|karna|kar do)|मर्ज करो', 'merge'),
        (r'(?:saaf|organi[sz]e|vyavasthit) (?:karo|karna|kar do)|साफ करो|साफ़ करो|व्यवस्थित करो', 'organise'),
        (r'band(?:h)? ho(?: jaye| gaya)?|fail ho(?: jaye| gaya)?|बंद हो(?: जाए)?|फेल हो(?: जाए)?', 'fails'),
        (r'agar|अगर|yadi|यदि', 'if'), (r'jab|जब', 'when'), (r'aur|और', 'and'), (r'phir|fir|फिर', 'then'), (r'badi|bade|bada|बड़ी|बड़े', 'large'),
        (r'nayi|naya|naye|नई|नया|नए', 'new'), (r'aaye|aata hai|aati hai|aa jaye|आए|आये|आता है|आती है', 'arrives'),
        (r'meri|mera|mere|मेरी|मेरा|मेरे', 'my'), (r'sabhi|saare|saari|सभी|सारे', 'all'),
        (r'फ़ाइलें|फाइलें|फ़ाइल|फाइल|failen', 'files'), (r'फ़ोल्डर|फोल्डर', 'folder'), (r'वेबसाइटें?|वेबसाइट', 'website'), (r'रिपोर्ट', 'report'),
        (r'\bcopy (this|that|the|my|a) folder\b', r'back up \1 folder'), (r'\bweb address(es)?\b', r'website'),
        (r'(?:mein|main|me|में) se', 'from'), (r'(?:mein|में) (?=copy|move|back)', ''),
    )
)  # fmt: skip


def plain(text: str) -> str:
    """Known wordings of Hindi and Hinglish that the built-in guide turns into the English words it looks for.

    Paths and quoted texts stay as they are. Other wordings may still be guessed at (BUG-116).
    """
    kept: list[str] = []

    def hide(m: re.Match[str]) -> str:
        kept.append(m[0])
        return f' \ue000{len(kept) - 1}\ue001 '

    found = re.sub(r'["“][^"”]*["”]|(?:[A-Za-z]:|~)?[\\/][^\s,;]*', hide, text)
    before = found
    for old, new in _HINDI:
        found = old.sub(new, found)
    if found == before:
        return text
    return ' '.join(re.sub(r'\ue000(\d+)\ue001', lambda m: kept[int(m[1])], found).split())


_IN = r'(?:\s+(?:in|from|on)\s+(?:the\s+)?(?:["“][^"”]*["”]|[^\s,;]+)(?:\s+folder)?)?'
_CHANGES = re.compile(r'\bwhen(?:ever)?\b[^.,;]*?\bfiles?\b[^.,;]*?\b(changes?|is changed|is modified|deleted|removed|renamed)\b' + _IN, re.IGNORECASE)
_COMMITS = re.compile(
    r'\b(?:when(?:ever)?|on|after|for)\b[^.,;]*?\b(?:new commits?|commits?|is pushed|push(?:es)?)\b(?:[^.,;]*?\b(?:on|to|in)\s+(?:the\s+)?(?:branch\s+)?'
    r'(?P<branch>main|master|develop|[\w-]+/[\w./-]+))?' + _IN, re.IGNORECASE)  # fmt: skip
_FOLLOWS = re.compile(
    r'\b(?:when(?:ever)?|after|once)\b[^.,;]*?\b(?:another|other|my|the)\b[^.,;]*?\b(?:app|automation)\b[^.,;]*?'
    r'\b(finish\w*|complete\w*|succeed\w*|runs?|ran|ends?|done|fails?|failed)\b', re.IGNORECASE)  # fmt: skip
_SIGN_IN = re.compile(
    r'\b(?:when(?:ever)?|after|once|every time|each time)\b[^.,;]*?'
    r'\b(?:(?:sign|log)(?:ged)? ?(?:in|on)|(?:computer|pc|laptop|windows) (?:starts?|boots?|is on))\b', re.IGNORECASE)  # fmt: skip
_RECORDS = re.compile(
    r'\b(?:when(?:ever)?|after|once|each time|every time)\b[^.,;]*?\b(?:records?|requests?|entry|entries|orders?|claims?)\b[^.,;]*?'
    r'\b(?:added|created|entered|submitted|approved|rejected|reach(?:es|ed)?)\b[^.,;]*', re.IGNORECASE)  # fmt: skip
_ASKED = re.compile(
    r'\b(?:when|if|whenever)\b[^.,;]*?\b(?:webhook|another program|other program|external (?:system|program))\b[^.,;]*', re.IGNORECASE)  # fmt: skip


def _event(text: str) -> tuple[Any, re.Match[str]] | None:
    """A start by something that happens, and the words that say so."""
    if m := _CHANGES.search(text):
        event = 'Deleted file' if re.match('delete|remove', m[1], re.IGNORECASE) else 'Renamed file' if m[1].lower() == 'renamed' else 'Changed file'
        pattern = next((p for words, p in _FILE_KINDS if re.search(words, m[0], re.IGNORECASE)), '*')
        return FileTrigger(folder=next(iter(paths(m[0])), ''), pattern=pattern, event=event), m
    if m := _COMMITS.search(text):
        return GitTrigger(folder=next(iter(paths(m[0])), ''), branch=m['branch'] or 'main'), m
    if m := _ARRIVES.search(text):
        pattern = next((p for words, p in _FILE_KINDS if re.search(words, m[0], re.IGNORECASE)), '*')
        return FileTrigger(folder=next(iter(paths(m[0])), ''), pattern=pattern), m
    if m := _FOLLOWS.search(text):
        return RunTrigger(result='failure' if m[1].lower().startswith('fail') else 'success'), m
    if m := _SIGN_IN.search(text):
        return SystemTrigger(), m
    if m := _ASKED.search(text):
        return HookTrigger(), m
    if m := _RECORDS.search(text):
        return RecordTrigger(), m
    return None


def trigger(text: str) -> Any:
    found = _event(text)
    if found:
        return found[0]
    if every := _EVERY.search(text):
        n = _number(every[1] or '1') or 1
        if every[2].casefold() == 'minute' and 1 <= n <= 59:
            return ScheduleTrigger(cron=f'*/{n} * * * *', missed='skip')
        if every[2].casefold() == 'hour' and 1 <= n <= 23:
            return ScheduleTrigger(cron='0 * * * *' if n == 1 else f'0 */{n} * * *', missed='skip')
    cron = schedule(text)
    if not cron and re.search(r'\bevery morning\b|\bhar subah\b', text, re.IGNORECASE):
        cron = '0 9 * * *'
    return ScheduleTrigger(cron=cron) if cron else ManualTrigger()


def _fits(c: Capability, words: set[str]) -> int:
    """How well one part of a request asks for this capability. 0 unless it names both an action and its object."""
    acts, things = _words(c.verbs) & words, _words(c.objects) & words
    if not acts or not things - acts:
        return 0
    return 3 * len(acts) + 2 * len(things - acts) + len(_words(f'{c.title} {c.words}') & words)


def _matching(part: str, usable: list[Capability]) -> Capability | None:
    words = _words(part)
    ranked = sorted(((_fits(c, words), bool(c.extension), -i, c) for i, c in enumerate(usable)), key=lambda x: x[:3], reverse=True)
    return ranked[0][3] if ranked and ranked[0][0] else None


def suggested(parts: list[str], available: list[Capability]) -> list[Capability]:
    """Capabilities of extensions that are not installed and would cover what is left over."""
    found = [_matching(p, available) for p in parts]
    return list({c.id: c for c in found if c}.values())


def parts_of(text: str) -> list[str]:
    return [p.strip() for p in _PART.split(_ARRIVES.sub(' ', plain(text))) if p.strip()]


def _said(c: Capability, part: str, whole: str) -> dict[str, Any]:
    """Settings that the words contain: a number before a unit, or the word after “by” or “into”."""
    found: dict[str, Any] = {}
    digits = _numbers_as_digits(whole)
    for p in c.params:
        if p.unit in _UNITS:
            for amount, unit in re.findall(r'(\d+(?:\.\d+)?)\s*([A-Za-z]+)', _EVERY.sub(' ', digits)):
                factor = _UNITS[p.unit].get(unit.casefold()) or _UNITS[p.unit].get(unit.casefold().rstrip('s'))
                if factor:
                    found[p.name] = int(float(amount) * factor)
        for before in p.follows:
            if p.kind == 'number':
                if after := re.search(rf'\b{re.escape(before)}\s+(\d+)\b', _numbers_as_digits(part), re.IGNORECASE):
                    found.setdefault(p.name, max(p.low, min(p.high, int(after[1]))))
            elif after := re.search(rf'\b{re.escape(before)}\s+(?:the\s+)?["“]?([\w./-]+)', part, re.IGNORECASE):
                found[p.name] = after[1].rstrip('.').capitalize() if p.kind == 'text' else after[1].rstrip('.')
    return found


def _refined(step: PlanStep, part: str) -> PlanStep | None:
    """The step with a number that a later part of the sentence gives, as “and keep the newest 7 copies”. None when the part asks for more than that."""
    c = CATALOGUE[step.capability]
    said = _said(c, part, part)
    if not said:
        return None
    known = {'the', 'only', 'just', 'always'} | {w for p in c.params if p.name in said for w in (*_words(p.label), *p.follows)}
    if {w for w in _words(_numbers_as_digits(part)) if not w.isdigit()} - known:
        return None
    return step.model_copy(update={'params': step.params | said, 'items': tuple(i | said for i in step.items)})


def _text_for(c: Capability, earlier: list[PlanStep]) -> dict[str, Any]:
    """Texts that are about the result of earlier steps."""
    givers = [s for s in earlier if CATALOGUE[s.capability].runs_on == 'desktop' and CATALOGUE[s.capability].id not in ('history.first_time', 'person.approve')]
    if not givers:
        return {}
    last = givers[-1]
    # n8n knows only the whole result of a step.
    outputs = {o.name for o in CATALOGUE[last.capability].outputs} if c.runs_on == 'desktop' else set()
    found: dict[str, Any] = {}
    for p in c.params:
        if p.kind not in ('text', 'long_text') or p.default:
            continue
        if c.id == 'history.first_time' and 'key' in outputs:
            found[p.name] = f'[[{last.id}.key]]'
        elif p.name in ('summary', 'title', 'subject', 'name') and p.required and 'subject' in outputs:
            found[p.name] = f'[[{last.id}.subject]]'
        elif p.name in ('text', 'description', 'body', 'details', 'message', 'note'):
            found[p.name] = f'[[{last.id}.subject]]\n\n[[{last.id}.text]]' if 'subject' in outputs else f'[[{last.id}]]'
    return found


def compose(text: str) -> Composed | None:
    """An application for a request, or None when nothing that is installed fits it."""
    # The name of a folder can hold words that would mean something, as “work and play” or “every monday”. They are never read as the request.
    places: dict[str, str] = {}

    def stand_in(m: re.Match[str]) -> str:
        ending = re.search(r'\.\w{1,5}$', m[1])
        # A program is something to open.
        kind = 'application\\' if ending and ending[0].lower() in ('.exe', '.lnk') else ''
        name = f'C:\\{kind}place{"a" * (len(places) + 1)}{ending[0] if ending else ""}'
        places[name] = m[1]
        return f'"{name}"'

    def real(value: Any) -> Any:
        if isinstance(value, str):
            return _STANDS_IN.sub(lambda m: places.get(m[0], m[0]), value)
        if isinstance(value, dict):
            return {k: real(v) for k, v in value.items()}
        return [real(v) for v in value] if isinstance(value, list | tuple) else value

    made = _compose(re.sub(r'["“]((?:[A-Za-z]:|~)?[\\/][^"“”]*)["”]', stand_in, text))
    if made is None or not places:
        return made
    shown = f'{made.app.model_dump(exclude={"description"})}{made.values}{made.unclear}'
    # A folder that was named and that nothing uses is said, never dropped.
    left = [f'"{name}"' for name in places if name.replace('\\', '\\\\') not in shown]
    app = App.model_validate(real(made.app.model_dump(mode='json')) | {'description': text.strip()[:2000]})
    return Composed(app, real(made.values), real(made.unclear + left), real(made.notes))


def _compose(text: str) -> Composed | None:
    written, text = text, plain(text)
    usable = [c for c in CATALOGUE.values() if c.verbs]
    starts = trigger(text)
    event = _event(text)
    # What names the start is not work to do.
    rest = text.replace(event[1][0], ' ', 1) if event else text
    if event and isinstance(starts, FileTrigger | GitTrigger) and not starts.folder and (at := _RIGHT_AFTER.match(text, event[1].end())):
        # The folder right after these words is the one to watch, and not one that a step works with.
        starts = starts.model_copy(update={'folder': at[1]})
        rest = text[: event[1].start()] + ' ' + text[at.end() :]
    rest = _EVERY.sub(' ', rest)
    steps: list[PlanStep] = []
    unclear: list[str] = []
    notes: list[str] = []
    name = ''
    found_paths = paths(rest)
    for part in (p.strip() for p in _PART.split(rest)):
        if not part:
            continue
        c = _matching(part, usable)
        if c is None:
            if steps and (better := _refined(steps[-1], part)):
                steps[-1] = better
                continue
            if len(_words(part)) > 2 and not _about_presentation(part) and not _ASK_FIRST.search(part):
                unclear.append(part)
            continue
        if c.needs_files and not isinstance(starts, FileTrigger) and not any(CATALOGUE[s.capability].gives_files for s in steps):
            unclear.append(part)
            continue
        if any(s.capability == c.id for s in steps):
            continue
        ident = re.sub(r'\W', '_', c.id.split('.')[-1].split('/')[-1].lower())[:24]
        if c.id == 'history.first_time' and (place := re.search(r'\b(?:in |check )(jira|github|gitlab)\b', part, re.IGNORECASE)):
            notes.append(f'Duplicates are found among what this app has handled itself. It does not search {place[1].capitalize()}.')
        name = name or _name(part, c, rest)
        params = _said(c, part, text)
        folders = [p.name for p in c.params if p.kind == 'folder']
        several = bool(c.many) and _about_several(c, part, rest)
        items: list[dict[str, Any]] = []
        if several:
            count = next((n for m in _PLURAL.finditer(rest) for w in reversed(rest[: m.start()].split()[-3:]) if (n := _number(w))), None)
            items = [{folders[0]: p, **params} for p in found_paths] if folders and found_paths else []
            items += [dict(params)] * (min(count or 1, 40) - len(items))
        else:
            # “When a file appears in A, back up the folder to B” is about A as well.
            watched = starts.folder if isinstance(starts, FileTrigger | GitTrigger) else ''
            if watched and not c.needs_files and len(found_paths) < len(folders) and watched not in found_paths:
                found_paths = [watched, *found_paths]
            params |= dict(zip(folders, found_paths, strict=False))
            found_paths = found_paths[len(folders) :]
        tells = c.id == 'notify.show' or c.runs_on == 'n8n' or c.extension
        params |= _text_for(c, steps) if tells or c.id in ('history.first_time', 'person.approve') else {}
        watches = any(CATALOGUE[s.capability].category == 'Monitoring' or s.capability == 'system.disk_space' for s in steps)
        fails = c.id == 'notify.show' and (watches or re.search(r'\b(fails?|failure|error|problem)\b', part, re.IGNORECASE))
        steps.append(PlanStep(id=ident, capability=c.id, params=params, items=tuple(items), several=several, when='failure' if fails else 'success'))
    if not steps:
        return None
    if _ASK_FIRST.search(text):
        steps = _with_question(steps)
    # A notice that follows nothing has only the title to say.
    steps = [s.model_copy(update={'params': {'text': name} | s.params}) if s.capability == 'notify.show' else s for s in steps]
    plan = Plan(name=name, description=written.strip()[:2000], trigger=starts, steps=tuple(steps), charts=_charts(text), failed_first=False)
    app, values = design(plan)
    return Composed(app, values, unclear, notes)


def _with_question(steps: list[PlanStep]) -> list[PlanStep]:
    """A person decides before the first step that reaches others, or else before the first one that changes something."""
    if any(s.capability == 'person.approve' for s in steps):
        return steps
    risks = [CATALOGUE[s.capability].risk for s in steps]
    own = ('history.first_time', 'notify.show')
    at = next((n for n, r in enumerate(risks) if r is Risk.EXTERNAL), None)
    if at is None:
        at = next((n for n, r in enumerate(risks) if r is not Risk.READ and steps[n].capability not in own), None)
    if at is None:
        return steps
    text = {'text': f'{CATALOGUE[steps[at].capability].title}?'} | _text_for(CATALOGUE['person.approve'], steps[:at])
    return [*steps[:at], PlanStep(id='ask', capability='person.approve', params=text), *steps[at:]]


def _about_several(c: Capability, part: str, whole: str) -> bool:
    """“Merge them” is about the repositories that an earlier sentence named."""
    own = {w for w in _words(f'{c.objects} {c.many}') if _PLURAL.fullmatch(w)}
    own |= {'repos'} if 'repositories' in own else set()
    named = {m[1].casefold() for m in _PLURAL.finditer(part)}
    if not named and re.search(r'\b(them|these|those|all)\b', part, re.IGNORECASE):
        named = {m[1].casefold() for m in _PLURAL.finditer(whole)}
    return bool(own & named)


def _about_presentation(part: str) -> bool:
    return bool(re.search(r'\b(i have|we have|there are|report|show me|dashboard|chart|table|skip|every|morning|daily|weekday|at \d)', part, re.IGNORECASE))


def _charts(text: str) -> tuple[str, ...]:
    return ('duration',) if re.search(r'\b(chart|graph|dashboard)\b.*\b(duration|long|time)\b', text, re.IGNORECASE) else ()


def _name(part: str, c: Capability, whole: str) -> str:
    """A short title from the first thing that is asked for."""
    plain = re.sub(r'["“”]|(?:[A-Za-z]:|~)?[\\/][^\s,;]*', '', part)
    if several := next((m[1] for m in _PLURAL.finditer(whole)), ''):
        plain = re.sub(r'\b(them|these|those)\b', several.lower(), plain, flags=re.IGNORECASE)
    drop = r'\b(please|i want to|can you|my|me|it|the|a|an|to|from|every (?:\w*day|morning|evening|week)|daily|at \d+(?::\d\d)?(?:\s*[ap]m)?)\b'
    title = ' '.join(re.sub(drop, ' ', _EVERY.sub(' ', plain), flags=re.IGNORECASE).split())[:60].strip(' .')
    title = re.sub(r'(?:\s+(?:in|into|for|at|of|on|from|with|and))+$', '', title, flags=re.IGNORECASE)
    return title[:1].upper() + title[1:] if len(title.split()) > 1 else c.title


# Changes to an application that exists.


# What a wish about nothing but the time is made of.
_ABOUT_TIME = frozenset(
    [
        'a',
        'an',
        'and',
        'at',
        'am',
        'as',
        'by',
        'change',
        'daily',
        'day',
        'days',
        'do',
        'each',
        'every',
        'evening',
        'everyday',
        'first',
        'for',
        'from',
        'hour',
        'hourly',
        'hours',
        'i',
        'in',
        'instead',
        'it',
        'its',
        'just',
        'let',
        'lets',
        'make',
        'midnight',
        'minute',
        'minutes',
        'month',
        'monthly',
        'morning',
        'my',
        'night',
        'nightly',
        'noon',
        'now',
        'o',
        'clock',
        'of',
        'on',
        'once',
        'one',
        'only',
        'or',
        'please',
        'pm',
        'put',
        'run',
        'running',
        'runs',
        'schedule',
        'scheduled',
        'set',
        'should',
        'start',
        'starting',
        'starts',
        'that',
        'the',
        'then',
        'this',
        'time',
        'times',
        'to',
        'twice',
        'until',
        'want',
        'week',
        'weekday',
        'weekdays',
        'weekend',
        'weekends',
        'weekly',
        'will',
        'with',
        'would',
        'you',
        'app',
        'automation',
        'can',
        'monday',
        'mondays',
        'tuesday',
        'tuesdays',
        'wednesday',
        'wednesdays',
        'thursday',
        'thursdays',
        'friday',
        'fridays',
        'saturday',
        'saturdays',
        'sunday',
        'sundays',
        'also',
        'but',
        'not',
        'be',
        'is',
        'switch',
        'move',
        'after',
        'before',
        'roz',
    ]
)


def _beyond_time(text: str) -> list[str]:
    """The parts of a wish that ask for more than another time, so that they are never dropped in silence."""
    return [p for p in parts_of(text) if {w for w in _words(p) if not w.isdigit()} - _ABOUT_TIME]


def change(app: App, values: dict[str, Any], text: str) -> Composed | None:
    """The same application with one wish carried out. Everything else stays as it is. None when the wish is not understood."""
    text = plain(text)
    low = text.casefold()
    new, given, done = app, dict(values), False
    # A chart, a filter and an order concern only the interface.
    if re.search(r'\b(chart|graph)\b', low):
        value = next(
            (
                o.name
                for s in app.steps
                if s.capability in CATALOGUE
                for o in CATALOGUE[s.capability].outputs
                if o.kind == 'number' and _words(o.label) & _words(low) - {'time'}
            ),
            'duration',
        )
        title = 'How long it took' if value == 'duration' else next(o.label for s in app.steps for o in CATALOGUE[s.capability].outputs if o.name == value)
        new, done = _add(new, ChartBlock(title=title, value=value, kind='bar' if 'bar' in low else 'line')), True
    results: dict[str, Any] = {}
    if re.search(r'\bfilter|search\b', low):
        results['filter'] = True
    if re.search(r'\b(fail\w*|problem\w*|error\w*)\b.*\b(top|first)\b|\b(top|first)\b.*\bfail\w*', low):
        results['order'] = 'failed_first'
    if results:
        new, done = _results(new, results), True
    if done:
        check(new)
        return Composed(new, given, [])
    starts = trigger(text)
    if _event(text) and re.search(r'\b(start|run|trigger)', low):
        try:
            new, given = with_trigger(app, given, starts)
        except BadApp:
            return None
        return Composed(new, given, [])
    if not isinstance(starts, ScheduleTrigger) and re.search(r'\bweekdays?\b', low):
        starts = ScheduleTrigger(cron='0 9 * * 1-5')
    if isinstance(starts, ScheduleTrigger) and re.search(r'schedul|every|daily|weekday|\bat \d|day\b|minutes?|hour|roz|\d\s*(?:am|pm|baje)\b|\d:\d\d', low):
        if app.trigger.kind == 'schedule':
            old = given.get(app.trigger.schedule) or {}
            cron = starts.cron
            if not re.search(r'\d', text) and len(old.get('cron', '').split()) == 5:
                cron = ' '.join([*old['cron'].split()[:2], *cron.split()[2:]])  # Only the days were named, so the time stays.
            elif len(old.get('cron', '').split()) == 5 and not _EVERY.search(text) and not schedule(re.sub(r'\d', '', text)) and not _HOW_OFTEN.search(text):
                cron = ' '.join([*cron.split()[:2], *old['cron'].split()[2:]])  # And here only the time, as in “make it 8 am”.
            given[app.trigger.schedule] = {**old, 'on': True, 'cron': cron}
        elif app.trigger.kind == 'manual':
            block = Tab(title='Schedule', blocks=({'component': 'form', 'title': 'When it runs', 'inputs': ('schedule',)},))  # type: ignore[arg-type]
            new = app.model_copy(update={
                'inputs': (*app.inputs, Input(name='schedule', label='When it runs', kind='schedule', required=True)),
                'trigger': app.trigger.model_copy(update={'kind': 'schedule', 'schedule': 'schedule'}), 'view': (*app.view, block),
            })  # fmt: skip
            given['schedule'] = {'on': True, 'cron': starts.cron, 'zone': '', 'missed': 'run_once'}
        else:
            return None
        check(new)
        return Composed(new, given, _beyond_time(text))
    if renamed := re.search(r'\b(?:rename|call) (?:it|this|the app)(?: to)? ["“]?([^"”]+)', text, re.IGNORECASE):
        return Composed(app.model_copy(update={'name': renamed[1].strip(' .')[:80]}), given, [])
    return _extended(app, given, text)


def _extended(app: App, values: dict[str, Any], text: str) -> Composed | None:
    """One more step at the end, when the wish names a capability that is not there yet."""
    present = {s.capability for s in app.steps}
    words = _words(text)
    named = [c for c in CATALOGUE.values() if c.id not in present and c.id != 'script.run']
    ranked = sorted(
        ((_fits(c, words) or (4 if c.risk is Risk.EXTERNAL and _words(c.id) - {'send', 'create'} & words else 0), c.id) for c in named), reverse=True
    )
    if not ranked or not ranked[0][0]:
        return None
    last = [s for s in app.steps if s.capability not in ('notify.show', 'person.approve')] or list(app.steps)
    everything = '\n'.join(f'[[{s.id}]]' for s in last)
    try:
        new, values, ident = with_step(app, values, ranked[0][1], tuple(s.id for s in last), everything)
    except BadApp:
        return None
    # A message says how it went, also when something failed.
    new = new.model_copy(update={'steps': tuple(s.model_copy(update={'when': 'always'}) if s.id == ident else s for s in new.steps)})
    return Composed(new, values, [])


def _add(app: App, block: Any) -> App:
    first, *others = app.view or (Tab(title='Overview', blocks=(SummaryBlock(),)),)
    return app.model_copy(update={'view': (first.model_copy(update={'blocks': (*first.blocks, block)}), *others)})


def _results(app: App, update: dict[str, Any]) -> App:
    view = [t.model_copy(update={'blocks': tuple(b.model_copy(update=update) if isinstance(b, ResultsBlock) else b for b in t.blocks)}) for t in app.view]
    return app.model_copy(update={'view': tuple(view)})
