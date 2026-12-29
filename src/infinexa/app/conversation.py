"""The assistant of the web interface: a request becomes an application, and a wish changes it.

Without AI the built-in composer answers. With a provider the planner writes a workflow, which becomes an application in
the same way. Either result is a draft. Only the user saves, approves and runs it.
"""

import contextlib
import re
import threading
import time
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from infinexa import brand
from infinexa.ai import composer
from infinexa.ai.composer import Composed
from infinexa.ai.guide import paths
from infinexa.ai.providers import Billing, ConsentNeeded, Turn, certificates
from infinexa.app import corrections, discovery
from infinexa.app.answers import Answers, Live
from infinexa.app.assistant import with_files
from infinexa.app.context import Contexts, Known, branches
from infinexa.app.services import when
from infinexa.app.studio import Studio
from infinexa.domain import apps, data
from infinexa.domain.apps import App, AppStep, BadApp, ChartBlock, ResultsBlock
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.workflow import FROM_TRIGGER
from infinexa.kernel.redaction import clean
from infinexa.persistence.memories import Scope

if TYPE_CHECKING:
    # LangGraph takes long to load, so the planner is loaded with the first question.
    from infinexa.ai.planner import Answer

QUOTES = '"“” '
_RUN = re.compile(r'\b(?:runs?|ran|fail\w*|error|wrong)\b', re.IGNORECASE)
AGAIN = 'It needs your approval again. A changed app starts at its first step, so what had worked in the earlier run is done again.'
_REMEMBER = re.compile(
    r'(?:please\s+)?(?:remember|note|yaad rakh\w*|याद रख\w*)(?:\s+that|\s+ki)?[\s:,]+(?:my\s+|the\s+|meri\s+|mera\s+|mere\s+)?'
    r'(.{2,60}?)\s+(?:is|are|means|=|hai)\s+(.+)', re.IGNORECASE | re.DOTALL)  # fmt: skip
_QUESTION = re.compile(
    r'\b(why|what happened|went wrong|explain|status|how did|did it|problem|fail\w*|error|kyu\w*|kyon|kya hua)\b|क्यों|क्या हुआ', re.IGNORECASE)  # fmt: skip
# Only a message that asks for this and nothing else, so that no wish for an app is taken for it.
_IT = r'(?:(?:this|that|the|my)\s+)?(?:(?:last|latest|previous|earlier)\s+)?(?:app|automation|workflow|version|run|time|it|this|that)'
_CHANGED = re.compile(
    r'(?:(?:please|can you|could you)\s+)?(?:(?:show|tell)\s+(?:me|us)\s+)?'
    r"(?:(?:what(?:['’]?s|\s+(?:has|have|was|is|did))?(?:\s+(?:i|we|you|they|somebody|someone))?(?:\s+(?:been|just))?\s+(?:changed?|different|modified))"
    r'|what\s+changes\s+(?:did\s+you\s+make|were\s+made)|(?:the\s+)?(?:(?:last|latest|recent)\s+changes?|changes))'
    rf'(?:\s+(?:here|lately|recently|last\s+time|(?:in|to|about|with|since|of|on)\s+{_IT}(?:\s+(?:failed|ended|started))?)){{0,2}}(?:\s+please)?[\s.?!]*'
    r'|(?:(?:mujhe|is\s+app\s+mei?n?|ismei?n?)\s+)?kya(?:\s+kya)?\s+(?:badla|badal\s+gaya|change\s+hua|changes\s+hue)(?:\s+(?:hai|hain|dikhao|batao))?(?:\s+(?:ismei?n?|is\s+app\s+mei?n?))?[\s.?!]*'
    r'|(?:इस(?:में|\s+ऐप\s+में)\s+)?क्या(?:\s+क्या)?\s+(?:बदला|बदल\s+गया)(?:\s+है)?[\s.?!।]*', re.IGNORECASE)  # fmt: skip
CATALOG = 'https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json'
# The basic parts and one of ours: the editor that belongs to an input of the proposed app.
OWN = f'urn:{brand.IDENTIFIER}:catalog:questions:1'


class Conversation:
    def __init__(self, studio: Studio):
        self.studio, self.services = studio, studio.services
        self.contexts = Contexts(studio)
        self.answers = Answers(self.services.conversations, self.services.root / 'unfinished')
        self._planner: Any = None
        self._making = threading.Lock()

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

    def _remember(self, user: str, request: str, known: Known, may: bool) -> str:
        """What to answer to “remember that …”, or ''."""
        asked = _REMEMBER.fullmatch(request.strip().rstrip('.'))
        if not asked:
            return ''
        if not self.contexts.uses_memory(user):
            return 'The memory is switched off. Switch it on in Settings, then tell me again.'
        value, project = asked[2].strip(QUOTES), known.project
        if project is None:
            self.services.memories.keep(user, asked[1], value)
            return f'I will remember that **{asked[1]}** means {asked[2]}. You can see, change and delete this in Settings, under Privacy.'
        # What is said in a project is about the project, so it must not turn up in another one.
        if not may:
            return f'You may not change what is remembered for **{project.name}**. Say it in a chat without a project to remember it for yourself.'
        self.services.memories.keep(user, asked[1], value, scope=Scope.PROJECT, place=project.id)
        return f'I will remember for the project **{project.name}** that **{asked[1]}** means {asked[2]}. You can see, change and delete this in the project.'

    def about(self, workspace: str, app: str, user: str) -> str:
        """A conversation to change an application that exists."""
        saved = self.studio.store.get(workspace, app)
        ident = self.services.conversations.create(f'Change {saved.app.name}'[:80], user, saved.project)
        self.keep(ident, saved.app, saved.values, app)
        self.services.conversations.add(ident, 'assistant', f'What would you like to change in **{saved.app.name}**?', {'by': brand.ASSISTANT})
        return ident

    def correct(self, workspace: str, run: str, user: str) -> str:
        """A conversation that begins with the wish to correct what went wrong in a run."""
        found = self.studio.run(workspace, run)
        if not found['correct']:
            raise ValueError('There is nothing in this run that a change of the app could correct.')
        saved = self.studio.store.get(workspace, found['app'])
        ident = self.services.conversations.create(f'Correct {saved.app.name}'[:80], user, saved.project)
        self.keep(ident, saved.app, saved.values, saved.id)
        screen = {'page': 'Activity', 'app': saved.id, 'run': run}
        text = f'Something did not work in this run of {saved.app.name}. Propose a correction of the app.'
        self.services.conversations.add(ident, 'user', text, {'screen': screen, 'correct': True})
        return ident

    def _limits(self, workspace: str, run: str, draft: tuple[App, dict[str, Any], str]) -> tuple[str, Composed | None]:
        """What the run itself says about its cause. This needs no AI and no guess."""
        found = self.studio.run(workspace, run)
        bad = [(s['id'], s['data']) for s in found['steps'] if s['state'] == 'Failed']
        bad += [(s['id'], r['data']) for s in found['steps'] for r in s['rows'] if r['state'] == 'Failed']
        app, why, not_possible = corrections.limits(draft[0], bad)
        if not why:
            return '\n\n'.join(not_possible), None
        lines = [*why, *not_possible, 'Look at the change, then apply it to keep it. ' + AGAIN]
        return '\n\n'.join(lines), Composed(app, draft[1], [])

    def _no_correction(self, workspace: str, run: str) -> str:
        found = self.studio.run(workspace, run)
        return (
            f'{found["explanation"]}\n\nThe run does not say which change of the app would help, and I work without AI at the moment, so I changed nothing. '
            'Open the app to change it yourself, or connect an AI in Settings and ask again. If the cause is outside the app, for example a missing file, '
            'correct it there and start the app again.'
        )

    # Answers.

    def _ready_planner(self) -> Any:
        with self._making:
            if self._planner is None:
                from infinexa.ai.planner import Planner

                self._planner = Planner()
            return self._planner

    def warm(self) -> None:
        """Load what an answer needs while the person still writes. Called when a chat opens, and only useful with an AI."""
        if self._planner is None and self.services.assistant.provider.name != 'guide':
            threading.Thread(target=lambda: (certificates(), self._ready_planner()), name='warm', daemon=True).start()

    def begin(self, ident: str, user: str) -> Live:
        provider = self.services.assistant.provider
        return self.answers.begin(ident, user, provider.title, provider.streams)

    def _say(self, live: Live, text: str, extra: dict[str, Any], keep: tuple[App, dict[str, Any], str] | None = None) -> None:
        """Keep a finished answer and the draft that came with it. After a stop nothing of either is kept."""
        if not live.stop.finish():
            return
        if keep:
            self.keep(live.chat, *keep)
        self.services.conversations.add(live.chat, 'assistant', text, extra | {'activity': live.activity()})

    def answer(self, live: Live, workspace: str = '', may_edit: bool = True) -> None:
        """workspace as the person sees it, and may_edit for the project of the chat."""
        ident, store = live.chat, self.services.conversations
        self.answers.step(live, 'Understanding your request')
        messages = [m for m in store.messages(ident) if m.role in ('user', 'assistant')]
        if not messages or messages[-1].role != 'user':
            raise ValueError('Write a message first.')
        request, draft, user = messages[-1].text, self.draft(ident), store.owner(ident)
        correcting = bool(messages[-1].extra.get('correct'))
        provider = self.services.assistant.provider
        extra: dict[str, Any] = {'by': provider.title}
        screen = messages[-1].extra.get('screen')
        known = self.contexts.known(workspace, user, ident, request, screen)
        if learned := self._remember(user, request, known, may_edit):
            self._say(live, learned, {'by': brand.ASSISTANT})
            return
        if not correcting and (said := self._what_changed(workspace, screen or {}, draft, messages)):
            # The same for every provider: read from the stored versions, so no model can get it wrong.
            self._say(live, said, {'by': brand.ASSISTANT})
            return
        if screen and provider.name == 'guide' and not correcting and (said := self._about_screen(workspace, screen, request, known)):
            self._say(live, said, {'by': brand.ASSISTANT})
            return
        request = self.contexts.with_places(known, request)
        if shared := known.shared():
            extra['known'] = shared
        # A folder that was attached is meant when the words name none.
        if not paths(request):
            names = [f['name'] for f in messages[-1].extra.get('files', [])]
            request += ''.join(f' "{n[:-1]}"' for n in names if n.endswith('\\') and Path(n).is_absolute())
        if not paths(request):
            # Before the end of the sentence, so that they belong to it.
            said = request.rstrip(' .!?')
            request = said + ''.join(f' "{p}"' for p in self.contexts.together(known, request)) + request[len(said) :]
        made: Composed | None = None
        keep: tuple[App, dict[str, Any], str] | None = None
        text = ''
        if correcting and draft and screen:
            self.answers.step(live, 'Looking at what the run recorded')
            text, made = self._limits(workspace, screen['run'], draft)
            if made or text or provider.name == 'guide':
                self._say_correction(live, text or self._no_correction(workspace, screen['run']), made, draft)
                return
        # A change that is clear without AI costs nothing and gives the same result each time.
        elif draft and draft[0].steps and not draft[0].data:
            made = composer.change(draft[0], draft[1], request)
            # Part of the request that the rules do not understand is not dropped: the chosen assistant answers it.
            # Nothing that the rules change is a claim that the request was understood, so the assistant answers then as well.
            if made and provider.name != 'guide' and (made.unclear or not apps.differences((draft[0], draft[1]), (made.app, made.values))):
                made = None
            if made:
                extra['by'] = brand.ASSISTANT  # Written by the built-in rules, not by the assistant that is chosen.
        if made is None and provider.name == 'guide':
            self.answers.step(live, 'Looking for actions that fit')
            made = composer.compose(request)
            if made:
                # The words of the person, without the folders that were added to them.
                made.app = made.app.model_copy(update={'description': messages[-1].text.strip()[:2000]})
            text = '' if made else self._lost(request)
        elif made is None:
            text, made, answer = self._ask(provider, messages, draft, live, known)
            extra |= {k: v for k, v in (('used', live.stop.used), ('whole', live.stop.whole), ('next', answer.next)) if v}
            if answer.earlier:
                extra['known'] = [*extra.get('known', []), {'source': 'This chat', 'name': 'your earlier messages, shortened'}]
        if made:
            self.answers.step(live, 'Preparing the draft')
            new = draft is None or not (correcting or self._same(draft[0], made.app))
            saved = draft[2] if draft and not new else ''
            made.values, seen = branches(known, made.values, messages[-1].text, lambda f: self.services.branches(f, live.stop.is_set),
                                         draft[1] if draft and not new else None)  # fmt: skip
            changes = apps.differences((draft[0], draft[1]), (made.app, made.values)) if draft and not new else []
            seen += self._not_held(made, known)
            if not text and (new or draft is None):
                # Before the last sentence, which says what to do now.
                made.notes += seen
                seen = []
            if new and not saved and (there := discovery.similar(self.studio, workspace, made.app, known.project.id if known.project else '')):
                extra['existing'] = there
            keep = (made.app, made.values, saved)
            text = text or (self._changed(changes) if draft and not new else self._made(made))
            if seen:
                text = f'{text}\n\n' + '\n'.join(f'- {n}' for n in seen)
            if correcting and changes:
                text = f'{text}\n\n{AGAIN}'
            extra |= {'app': made.app.model_dump(mode='json'), 'changes': changes, 'questions': questions(made.app, made.values)}
            if made.unclear:
                offered = composer.suggested(made.unclear, self.services.registry.offered())
                extra['unclear'] = made.unclear
                extra['extensions'] = list(dict.fromkeys(c.extension for c in offered))
        elif provider.name == 'guide':
            offered = composer.suggested(composer.parts_of(request), self.services.registry.offered())
            extra['extensions'] = list(dict.fromkeys(c.extension for c in offered))
        self._say(live, text, extra, keep)

    def _say_correction(self, live: Live, text: str, made: Composed | None, draft: tuple[App, dict[str, Any], str]) -> None:
        extra: dict[str, Any] = {'by': brand.ASSISTANT}
        if made:
            changes = apps.differences((draft[0], draft[1]), (made.app, made.values))
            extra |= {'app': made.app.model_dump(mode='json'), 'changes': changes, 'questions': None}
        self._say(live, text, extra, (made.app, made.values, draft[2]) if made else None)

    def _about_screen(self, workspace: str, screen: dict[str, str], request: str, known: Known) -> str:
        """What the program itself can say about the page: how a run went and what an app waits for. No AI is needed to read what was recorded."""
        if not _QUESTION.search(request) or not (screen.get('run') or screen.get('app')):
            return ''
        # A chosen record is what the question is about, unless its words are about a run.
        if (record := next((p for p in known.parts if p.kind == 'record'), None)) and not _RUN.search(request):
            return '\n\n'.join(_plain(line.strip()) for line in record.text.splitlines())
        app = self.studio.store.get(workspace, screen['app']) if screen.get('app') else None
        run = screen.get('run', '')
        if not run and app:
            last = self.services.runs.recent(1, app.workflow) if app.workflow else []
            run = last[0].id if last else ''
        lines = []
        if app:
            lines.append(f'**{app.app.name}**: {self.studio.status(app)[1]}')
        if run:
            found = self.studio.run(workspace, run)
            when = time.strftime('%d %b %H:%M', time.localtime(found['started']))
            lines.append(f'The run of {when} ended with: {found["state"]}.' if found['finished'] else f'The run of {when} is still going on.')
            if found['explanation']:
                lines.append(found['explanation'])
            lines += [f'- **{s["title"]}**: {s["state"]}. {_last_line(s["detail"])}' for s in found['steps'] if s['group'] in ('bad', 'warning')]
            if found['retry']:
                lines.append('“Try again” on the page of the run repeats only what did not work.')
        return '\n\n'.join(lines)

    def _what_changed(self, workspace: str, screen: dict[str, str], draft: tuple[App, dict[str, Any], str] | None, messages: list) -> str:
        """The answer to “Show me what changed”, or ''. Worked out from the versions that are stored."""
        request = messages[-1].text
        if len(request) > 200 or not _CHANGED.fullmatch(request.strip()):
            return ''
        run = screen.get('run', '')
        ident, ran = self.studio.ran(workspace, run) if run else (screen.get('app') or (draft[2] if draft else ''), None)
        made = [m for m in messages if m.role == 'assistant' and m.extra.get('app')]
        if not ident:
            if not draft:
                return ''
            last = made[-1].extra.get('changes') if made else None
            told = f' My last change of it was:\n\n{_list(last)}' if last else ''
            return f'**{_plain(draft[0].name)}** is a draft of this chat. It was never saved, so there is no earlier version to compare it with.{told}'
        saved = self.studio.store.get(workspace, ident)
        name, parts = _plain(saved.app.name), []
        versions = self.studio.store.versions(workspace, ident)
        now = versions[0]
        # An older draft is only a copy of what the app was, and nothing that waits to be saved.
        waits = draft and draft[2] == ident and made and made[-1].at > now.created
        if draft and waits and (waiting := self.studio.differences(workspace, (saved.app, saved.values), draft[:2])):
            parts.append(f'Prepared in this chat for **{name}** and not saved yet:\n\n{_list(waiting)}')
        if ran is not None and ran != now.version:
            lines = self.studio.compare(workspace, ident, ran, now.version)
            parts.append(f'This run was made with version {ran} of **{name}**. Until version {now.version}, which counts now, this changed:\n\n{_list(lines)}')
        else:
            if ran is not None:
                parts.append(f'**{name}** was not changed since this run.')
            by = f'{time.strftime("%d %b %H:%M", time.localtime(now.created))} by {_plain(now.author)}'
            if len(versions) == 1:
                parts.append(f'**{name}** has only its first version, of {by}. Nothing was changed since.')
            else:
                note = f' ({_plain(now.note)})' if now.note else ''
                lines = self.studio.compare(workspace, ident, versions[1].version, now.version)
                parts.append(f'The last change of **{name}** is version {now.version}, of {by}{note}:\n\n{_list(lines)}')
        if len(versions) > 1:
            parts.append('All versions are in the technical view of the app, under Versions. An earlier one can be restored there.')
        return '\n\n'.join(parts)

    @staticmethod
    def _same(old: App, new: App) -> bool:
        """Whether the new application continues the old one."""
        if old.data and new.data:
            names = {e.name for e in old.data.entities}
            return any(e.name in names or e.was in names for e in new.data.entities)
        return bool({s.capability for s in old.steps} & {s.capability for s in new.steps})

    def _ask(self, provider: Any, messages: list, draft: tuple[App, dict, str] | None, live: Live, known: Known
    ) -> 'tuple[str, Composed | None, Answer]':  # fmt: skip
        settings = self.services.settings
        if provider.billing is Billing.PAID and provider.name not in settings.get('paid_agreed'):
            raise ConsentNeeded(f'{provider.title} charges your account for each message.')
        planner = self._ready_planner()
        flow = None
        if draft and draft[0].steps:
            try:
                flow = apps.build(draft[0], draft[1])
            except (BadApp, ValueError):
                flow = None  # Too little is filled in. The conversation itself still tells the story.
        # An answer that was stopped before its first word has no text, and providers refuse an empty turn.
        turns = [Turn(m.role, with_files(m) or '(This answer was stopped before its first word.)', bool(m.extra.get('pinned'))) for m in messages]
        tell, step = partial(self.answers.tell, live), partial(self.answers.step, live)
        answer = planner.answer(provider, settings.get('model'), turns, flow, tell, live.stop, known.text(), draft[0] if draft else None, step)
        if answer.app:
            return answer.text, Composed(answer.app, draft[1] if draft else {}, []), answer
        if answer.workflow is None:
            return answer.text, None, answer
        try:
            if draft and flow and (same := apps.patched(draft[0], draft[1], flow, answer.workflow)):
                return answer.text, Composed(*same, []), answer
            app, values = apps.design(apps.plan_from(answer.workflow))
        except (BadApp, ValueError) as error:
            answer.next = []
            return f'{answer.text}\n\nI could not make an app from this: {error}', None, answer
        if draft:
            app = _keep_limits(draft[0], app)
        return answer.text, Composed(_keep_view(draft[0], app) if draft else app, values, []), answer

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

    @staticmethod
    def _not_held(made: Composed, known: Known) -> list[str]:
        """What the project could know and does not, so that it has to be asked for."""
        if known.project is None or any(p.kind == 'repository' for p in known.parts):
            return []
        needs = any(s.capability.startswith('git.') for s in made.app.steps) and apps.gaps(made.app, made.values)
        return [f'The project “{known.project.name}” holds no repositories yet. Add them under Resources, and I know them the next time.'] if needs else []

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
            each = f' for each of the {(c.many or "items").lower()}' if step.each else _over(made.app, step)
            late = {'failure': ', only if something did not work', 'always': ', in any case'}.get(step.when, '')
            lines.append(f'- **{c.title}**{each}{late}. {c.summary}')
        with contextlib.suppress(BadApp, ValueError):
            lines += ['', f'It runs: {when(apps.build(made.app, _filled(made)))}.']
        if made.unclear:
            lines += ['', 'I could not do this part: ' + '; '.join(f'“{u}”' for u in made.unclear) + '.']
        lines += ['', *(made.notes if len(made.notes) == 1 else [f'- {n}' for n in made.notes])] if made.notes else []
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


def _over(app: App, step: AppStep) -> str:
    if step.over == FROM_TRIGGER and app.trigger.kind == 'record':
        return ' with the record that starts it'
    return f' for each one found, {step.most} at most' if step.over else ''


def _plain(text: str) -> str:
    """Names and values as they are. Without this, Markdown would take the backslash out of a path such as C:\\_new."""
    # An address becomes a link as it stands, and would keep the signs that are added here.
    return re.sub(r'(https?://[^\s<>\[\]|]+)|([\\`*_\[\]<>#|~])', lambda m: m[1] or f'\\{m[2]}', clean(text))


def _list(lines: list[str]) -> str:
    return '\n'.join(f'- {_plain(line)}' for line in lines) or '- No step, setting or kept record. A description, a label or another detail is different.'


def _last_line(text: str) -> str:
    return text.strip().splitlines()[-1][:300] if text.strip() else ''


def _filled(made: Composed) -> dict[str, Any]:
    """Values with a stand-in row, only to say when an application runs."""
    return made.values | {i.name: [{c.name: 'x' if c.kind != 'number' else 1 for c in i.columns}] for i in made.app.inputs if i.kind == 'table'}


def _keep_limits(old: App, new: App) -> App:
    """The longest time and the repeats of steps that stay. A plan does not hold them."""
    there = {(s.id, s.capability): s for s in old.steps}
    steps = (s.model_copy(update={'timeout': o.timeout, 'retries': o.retries}) if (o := there.get((s.id, s.capability))) else s for s in new.steps)
    return new.model_copy(update={'steps': tuple(steps)})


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
        if item and item.kind != 'schedule' and item not in asked:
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
        elif item.kind not in ('text', 'long_text', 'url', 'number', 'pattern'):
            # Folders, branches, tables and the like have an editor of their own in the interface, which knows this computer.
            model[item.name] = values.get(item.name, item.default)
            components.append({'id': name, 'component': 'InputField', 'input': item.name, 'label': item.label, 'value': value})
        else:
            model[item.name] = str(item.default or '')
            components.append({'id': name, 'component': 'TextField', 'label': item.label, 'value': value})
    event = {'name': 'answer', 'context': {i.name: {'@path': f'/{i.name}'} for i in asked[:6]}}
    components += [
        {'id': 'send_text', 'component': 'Text', 'text': 'Use these answers'},
        {'id': 'send', 'component': 'Button', 'variant': 'primary', 'child': 'send_text', 'action': {'event': event}},
    ]
    root = {'id': 'root', 'component': 'Column', 'children': [c['id'] for c in components if c['id'] != 'send_text']}
    return {
        'version': '1.0',
        'createSurface': {
            'surfaceId': 'questions',
            'catalogId': OWN if any(c['component'] == 'InputField' for c in components) else CATALOG,
            'components': [root, *components],
            'dataModel': model,
        },
    }
