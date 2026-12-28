"""The assistant of the web interface: a request becomes an application, and a wish changes it.

Without AI the built-in composer answers. With a provider the planner writes a workflow, which becomes an application in
the same way. Either result is a draft. Only the user saves, approves and runs it.
"""

import contextlib
import re
from pathlib import Path
from typing import Any

from autopilot_next.ai import composer
from autopilot_next.ai.composer import Composed
from autopilot_next.ai.guide import paths
from autopilot_next.ai.providers import Billing, ConsentNeeded, Stop, Turn
from autopilot_next.app.assistant import with_files
from autopilot_next.app.services import when
from autopilot_next.app.studio import Studio, Tell
from autopilot_next.domain import apps, data, preferences
from autopilot_next.domain.apps import App, BadApp, ChartBlock, ResultsBlock
from autopilot_next.domain.capabilities import CATALOGUE

QUOTES = '"“” '
_REMEMBER = re.compile(
    r'(?:please\s+)?(?:remember|note|yaad rakh\w*|याद रख\w*)(?:\s+that|\s+ki)?[\s:,]+(?:my\s+|the\s+|meri\s+|mera\s+|mere\s+)?'
    r'(.{2,60}?)\s+(?:is|are|means|=|hai)\s+(.+)', re.IGNORECASE | re.DOTALL)  # fmt: skip
CATALOG = 'https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json'


class Conversation:
    def __init__(self, studio: Studio):
        self.studio, self.services = studio, studio.services
        self._planner: Any = None

    # The draft that a conversation is about.

    def draft(self, ident: str) -> tuple[App, dict[str, Any], str] | None:
        body = self.services.conversations.draft(ident)
        if not body or 'app' not in body:
            return None
        return App.model_validate(body['app']), body['values'], body.get('ident', '')

    def keep(self, ident: str, app: App, values: dict[str, Any], saved: str) -> None:
        self.services.conversations.set_draft(ident, {'app': app.model_dump(mode='json'), 'values': values, 'ident': saved})

    def set_values(self, ident: str, values: dict[str, Any]) -> None:
        """Answers of the user to what was missing."""
        draft = self.draft(ident)
        if draft is None:
            raise ValueError('There is nothing to fill in.')
        app, old, saved = draft
        self.keep(ident, app, apps.clean_values(app, old | values), saved)

    def recall(self, user: str, request: str) -> str:
        """The request with the folders that the user gave a name, as in “back up my work folder”."""
        for entry in self.services.memories.all(user):
            name = re.compile(rf'(?<!\w){re.escape(entry["name"])}(?!\w)(?!\s*["“]?(?:[A-Za-z]:|~)[\\/])', re.IGNORECASE)
            place = f' "{entry["value"].strip(QUOTES)}"'
            if paths(place) and (found := name.search(request)):
                request = request[: found.end()] + place + request[found.end() :]
        return request

    def _remember(self, user: str, request: str) -> str:
        """What to answer to “remember that …”, or ''."""
        asked = _REMEMBER.fullmatch(request.strip().rstrip('.'))
        if not asked:
            return ''
        if not self.uses_memory(user):
            return 'The memory is switched off. Switch it on in Settings, then tell me again.'
        self.services.memories.keep(user, asked[1], asked[2].strip(QUOTES))
        return f'I will remember that **{asked[1]}** means {asked[2]}. You can see, change and delete this in Settings, under Privacy.'

    def uses_memory(self, user: str) -> bool:
        stored = self.services.settings.get('preferences')
        return bool(preferences.resolve(stored, user, '')['chat.memory']['value'])

    def about(self, workspace: str, app: str, user: str) -> str:
        """A conversation to change an application that exists."""
        saved = self.studio.store.get(workspace, app)
        ident = self.services.conversations.create(f'Change {saved.app.name}'[:80], user)
        self.keep(ident, saved.app, saved.values, app)
        self.services.conversations.add(ident, 'assistant', f'What would you like to change in **{saved.app.name}**?', {'by': 'AutoPilot Studio'})
        return ident

    # Answers.

    def answer(self, ident: str, tell: Tell, stop: Stop) -> None:
        store = self.services.conversations
        messages = [m for m in store.messages(ident) if m.role in ('user', 'assistant')]
        if not messages or messages[-1].role != 'user':
            raise ValueError('Write a message first.')
        request, draft, user = messages[-1].text, self.draft(ident), store.owner(ident)
        provider = self.services.assistant.provider
        extra: dict[str, Any] = {'by': provider.title}
        if learned := self._remember(user, request):
            store.add(ident, 'assistant', learned, {'by': 'AutoPilot Studio'})
            return
        if self.uses_memory(user):
            request = self.recall(user, request)
        # A folder that was attached is meant when the words name none.
        if not paths(request):
            names = [f['name'] for f in messages[-1].extra.get('files', [])]
            request += ''.join(f' "{n[:-1]}"' for n in names if n.endswith('\\') and Path(n).is_absolute())
        made: Composed | None = None
        text = ''
        # A change that is clear without AI costs nothing and gives the same result each time.
        if draft and draft[0].steps and not draft[0].data:
            made = composer.change(draft[0], draft[1], request)
            # Part of the request that the rules do not understand is not dropped: the chosen assistant answers it.
            # Nothing that the rules change is a claim that the request was understood, so the assistant answers then as well.
            if made and provider.name != 'guide' and (made.unclear or not apps.differences((draft[0], draft[1]), (made.app, made.values))):
                made = None
            if made:
                extra['by'] = 'AutoPilot Studio'  # Written by the built-in rules, not by the assistant that is chosen.
        if made is None and provider.name == 'guide':
            made = composer.compose(request)
            text = '' if made else self._lost(request)
        elif made is None:
            text, made = self._ask(provider, messages, draft, tell, stop, user)
            if stop.used:
                extra['used'] = stop.used
            if stop.is_set():
                extra['stopped'] = True
        if made:
            new = draft is None or not self._same(draft[0], made.app)
            changes = apps.differences((draft[0], draft[1]), (made.app, made.values)) if draft and not new else []
            saved = draft[2] if draft and not new else ''
            self.keep(ident, made.app, made.values, saved)
            text = text or (self._changed(changes) if draft and not new else self._made(made))
            extra |= {'app': made.app.model_dump(mode='json'), 'changes': changes, 'questions': questions(made.app, made.values)}
            if made.unclear:
                offered = composer.suggested(made.unclear, self.services.registry.offered())
                extra['unclear'] = made.unclear
                extra['extensions'] = list(dict.fromkeys(c.extension for c in offered))
        elif provider.name == 'guide':
            offered = composer.suggested(composer.parts_of(request), self.services.registry.offered())
            extra['extensions'] = list(dict.fromkeys(c.extension for c in offered))
        tell(text)
        store.add(ident, 'assistant', text, extra)

    @staticmethod
    def _same(old: App, new: App) -> bool:
        """Whether the new application continues the old one."""
        if old.data and new.data:
            names = {e.name for e in old.data.entities}
            return any(e.name in names or e.was in names for e in new.data.entities)
        return bool({s.capability for s in old.steps} & {s.capability for s in new.steps})

    def _ask(self, provider: Any, messages: list, draft: tuple[App, dict, str] | None, tell: Tell, stop: Stop, user: str
    ) -> tuple[str, Composed | None]:  # fmt: skip
        settings = self.services.settings
        if provider.billing is Billing.PAID and provider.name not in settings.get('paid_agreed'):
            raise ConsentNeeded(f'{provider.title} charges your account for each message.')
        if self._planner is None:
            from autopilot_next.ai.planner import Planner

            self._planner = Planner()
        flow = None
        if draft and draft[0].steps:
            try:
                flow = apps.build(draft[0], draft[1])
            except (BadApp, ValueError):
                flow = None  # Too little is filled in. The conversation itself still tells the story.
        so_far = ''

        def heard(text: str) -> None:
            nonlocal so_far
            so_far = text
            tell(text)

        turns = [Turn(m.role, with_files(m)) for m in messages]
        known = self.services.memories.all(user) if self.uses_memory(user) else []
        memory = '\n'.join(f'{m["name"]}: {m["value"]}' for m in known)
        answer = self._planner.answer(provider, settings.get('model'), turns, flow, heard, stop, memory, draft[0] if draft else None)
        if stop.is_set():
            return f'{so_far}\n\n*Stopped.*'.strip(), None
        if answer.app:
            return answer.text, Composed(answer.app, draft[1] if draft else {}, [])
        if answer.workflow is None:
            return answer.text, None
        try:
            app, values = apps.design(apps.plan_from(answer.workflow))
        except (BadApp, ValueError) as error:
            return f'{answer.text}\n\nI could not make an app from this: {error}', None
        return answer.text, Composed(_keep_view(draft[0], app) if draft else app, values, [])

    def _lost(self, request: str) -> str:
        offered = composer.suggested(composer.parts_of(request), self.services.registry.offered())
        if offered:
            return f'Nothing that is installed can do this yet. An extension can: **{offered[0].title}**. Install it, then send your request again.'
        examples = '\n'.join(f'- {c.title}' for c in list(CATALOGUE.values())[:12] if c.runs_on == 'desktop')
        return (
            'I did not find anything installed that does this, so I made nothing. I work without AI at the moment and understand simple sentences.\n\n'
            'An app that keeps information, with its own fields, approvals and reports, needs a connected AI to be designed.\n\n'
            f'I can, for example:\n{examples}\n\nYou can connect an AI in Settings, or add an extension.'
        )

    def _made(self, made: Composed) -> str:
        lines = [f'I made an app called **{made.app.name}**.', '']
        if made.app.data:
            lines += [
                *(f'- {line}' for line in data.summary(made.app.data)),
                '',
                'Look at it on the right, then save it. You can change it in words afterwards.',
            ]
            return '\n'.join(lines)
        for step in made.app.steps:
            c = CATALOGUE[step.capability]
            each = f' for each of the {(c.many or "items").lower()}' if step.each else ''
            late = {'failure': ', only if something did not work', 'always': ', in any case'}.get(step.when, '')
            lines.append(f'- **{c.title}**{each}{late}. {c.summary}')
        with contextlib.suppress(BadApp, ValueError):
            lines += ['', f'It runs: {when(apps.build(made.app, _filled(made)))}.']
        if made.unclear:
            lines += ['', 'I could not do this part: ' + '; '.join(f'“{u}”' for u in made.unclear) + '.']
        lines += ['', *made.notes] if made.notes else []
        missing = apps.gaps(made.app, made.values)
        lines += [
            '',
            'I still need a few details from you. Nothing runs before you approve it.'
            if missing
            else 'Look at it, then save it. Nothing runs before you approve it.',
        ]
        return '\n'.join(lines)

    @staticmethod
    def _changed(changes: list[str]) -> str:
        if not changes:
            return 'The app is like that already, so I changed nothing.'
        # The interface shows the list itself, worked out from both definitions and not from what a model says.
        return 'I prepared this change. Look at it on the right, then apply it to keep it.'


def _filled(made: Composed) -> dict[str, Any]:
    """Values with a stand-in row, only to say when an application runs."""
    return made.values | {i.name: [{c.name: 'x' if c.kind != 'number' else 1 for c in i.columns}] for i in made.app.inputs if i.kind == 'table'}


def _keep_view(old: App, new: App) -> App:
    """Charts and orders that the user asked for earlier stay after a model changed the steps."""
    charts = [b for t in old.view for b in t.blocks if isinstance(b, ChartBlock)]
    results = next((b for t in old.view for b in t.blocks if isinstance(b, ResultsBlock)), None)
    first, *others = new.view
    blocks: list[Any] = []
    for block in first.blocks:
        blocks.append(
            block.model_copy(update={'order': results.order, 'filter': results.filter or block.filter})
            if results and isinstance(block, ResultsBlock)
            else block
        )
    there = {b.value for b in blocks if isinstance(b, ChartBlock)}
    made = new.model_copy(update={'view': (first.model_copy(update={'blocks': (*blocks, *(c for c in charts if c.value not in there))}), *others)})
    try:
        apps.check(made)
    except BadApp:
        return new
    return made


def questions(app: App, values: dict[str, Any]) -> dict[str, Any] | None:
    """What is still missing as an A2UI message. Tables and folders are filled in the form of the application instead."""
    asked = []
    for gap in apps.gaps(app, values):
        item = app.input(gap.input)
        if item and item.kind in ('text', 'long_text', 'url', 'number', 'choice', 'branch', 'pattern'):
            asked.append(item)
    if not asked:
        return None
    components: list[dict[str, Any]] = []
    model: dict[str, Any] = {}
    for item in asked[:6]:
        value = {'@path': f'/{item.name}'}
        name = re.sub(r'\W', '_', item.name)
        if item.kind == 'choice':
            model[item.name] = [str(item.default or item.options[0])]
            options = [{'label': o, 'value': o} for o in item.options]
            components.append(
                {'id': name, 'component': 'ChoicePicker', 'label': item.label, 'variant': 'mutuallyExclusive', 'options': options, 'value': value}
            )
        else:
            model[item.name] = str(item.default or '')
            components.append({'id': name, 'component': 'TextField', 'label': item.label, 'value': value})
    event = {'name': 'answer', 'context': {i.name: {'@path': f'/{i.name}'} for i in asked[:6]}}
    components += [
        {'id': 'send_text', 'component': 'Text', 'text': 'Use these answers'},
        {'id': 'send', 'component': 'Button', 'variant': 'primary', 'child': 'send_text', 'action': {'event': event}},
    ]
    root = {'id': 'root', 'component': 'Column', 'children': [c['id'] for c in components if c['id'] != 'send_text']}
    return {'version': '1.0', 'createSurface': {'surfaceId': 'questions', 'catalogId': CATALOG, 'components': [root, *components], 'dataModel': model}}
