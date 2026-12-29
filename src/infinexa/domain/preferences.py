"""Every preference of the web interface in one place: its type, default, scope and where it has an effect.

A value is looked up in a fixed order: what the user chose, then what the workspace chose, then the default. A
preference that nothing reads does not belong here; tests/test_server.py checks that the interface uses each one.
"""

import re
from dataclasses import dataclass
from typing import Any, Literal

_TIME = re.compile(r'([01]\d|2[0-3]):[0-5]\d')

type Scope = Literal['user', 'workspace', 'device', 'project']


@dataclass(frozen=True)
class Preference:
    key: str
    group: str
    label: str
    help: str
    kind: Literal['choice', 'flag', 'number', 'list', 'time']
    default: Any
    options: tuple[tuple[str, str], ...] = ()
    low: int = 0
    high: int = 0
    scopes: tuple[Scope, ...] = ('user', 'workspace')
    words: str = ''
    # The heading under which the page shows it within its group.
    section: str = ''
    # Shown by its own control elsewhere, for example by dragging in the navigation.
    hidden: bool = False
    # Another preference and the value that it must have before this one means anything.
    needs: tuple[str, Any] | None = None
    # Operating systems of the server. Empty is all.
    platforms: tuple[str, ...] = ()
    # What a role must allow, besides looking. A device setting always needs the permission to manage.
    permission: str = ''
    # What has to start again before it has an effect. Nothing at present.
    restart: Literal['', 'page', 'server'] = ''


PREFERENCES = (
    Preference('appearance.theme', 'Appearance', 'Theme', 'Colours of the whole interface.', 'choice', 'system',
        (('system', 'Same as the system'), ('light', 'Light'), ('dark', 'Dark'), ('contrast', 'High contrast')), words='dark mode colour color night',
        section='Colours'),
    Preference('appearance.accent', 'Appearance', 'Accent colour', 'Colour of buttons, links and marks.', 'choice', 'violet',
        (('violet', 'Violet'), ('blue', 'Blue'), ('teal', 'Teal'), ('green', 'Green'), ('rose', 'Rose')), words='color brand highlight', section='Colours'),
    Preference('appearance.density', 'Appearance', 'Density', 'How much fits on the screen.', 'choice', 'comfortable',
        (('comfortable', 'Comfortable'), ('compact', 'Compact')), words='spacing compact rows', section='Layout'),
    Preference('navigation.labels', 'Appearance', 'Names in the navigation', 'Show the name under each symbol.', 'flag', True, words='rail icons sidebar',
        section='Layout'),
    Preference('appearance.zoom', 'Appearance', 'Text and control size', 'In percent.', 'number', 100, low=80, high=200, words='font zoom bigger smaller',
        section='Text and movement'),
    Preference('appearance.code_size', 'Appearance', 'Size of code', 'Text of scripts, definitions and logs, in pixels.', 'number', 13, low=10, high=22,
        words='font monospace editor', section='Text and movement'),
    Preference('appearance.motion', 'Appearance', 'Movement', 'Animations of the interface.', 'choice', 'system',
        (('system', 'Same as the system'), ('reduced', 'Reduced')), words='animation accessibility', section='Text and movement'),
    Preference('start.page', 'General', 'Start page', 'What you see first.', 'choice', 'home',
        (('home', 'Home'), ('chat', 'Chat'), ('apps', 'My Apps'), ('activity', 'Activity')), words='open first landing', section='Start'),
    Preference('general.dates', 'General', 'Show times as', 'How the lists say when something happened.', 'choice', 'relative',
        (('relative', 'How long ago'), ('exact', 'Date and time')), words='date time ago format', section='Date and time'),
    Preference('general.clock', 'General', 'Clock', '', 'choice', 'system', (('system', 'Same as the system'), ('24', '24 hours'), ('12', 'AM and PM')),
        words='time format 12 24 hour', section='Date and time'),
    Preference('navigation.order', 'General', 'Order of the navigation', '', 'list', [], hidden=True, scopes=('user',)),
    Preference('navigation.hidden', 'General', 'Hidden in the navigation', '', 'list', [], hidden=True, scopes=('user',)),
    Preference('chat.send', 'Chat', 'Send a message with', 'The other combination makes a new line.', 'choice', 'enter',
        (('enter', 'Enter'), ('ctrl_enter', 'Ctrl+Enter')), words='keyboard return', section='Writing'),
    Preference('chat.suggestions', 'Chat', 'Examples in a new chat', 'Show a few requests to start with.', 'flag', True, words='ideas prompts',
        section='Writing'),
    Preference('chat.width', 'Chat', 'Width of the messages', '', 'choice', 'normal', (('normal', 'Easy to read'), ('wide', 'Wide'), ('full', 'Whole window')),
        words='chat layout column', section='Reading'),
    Preference('chat.follow', 'Chat', 'Follow the answer', 'Scroll along while an answer is being written. Scrolling up always stops it.', 'flag', True,
        words='scroll streaming', section='Reading'),
    Preference('chat.memory', 'Chat', 'Use my memory', 'The names that you taught the assistant are filled in, and an AI that you connected may read them.',
        'flag', True, scopes=('user',), words='remember personal context', section='Memory'),
    Preference('chat.list', 'Chat', 'Show the list of chats', '', 'flag', True, hidden=True, scopes=('user',)),
    Preference('chat.list_width', 'Chat', 'Width of the list of chats', '', 'number', 260, low=180, high=480, hidden=True, scopes=('user',)),
    Preference('chat.details', 'Chat', 'Show the draft beside the chat', '', 'flag', True, hidden=True, scopes=('user',)),
    Preference('chat.details_width', 'Chat', 'Width of the draft', '', 'number', 440, low=300, high=900, hidden=True, scopes=('user',)),
    Preference('apps.view', 'Apps', 'Open an app in', 'The technical view shows the steps, the versions and how the app is built.', 'choice', 'normal',
        (('normal', 'Normal view'), ('technical', 'Technical view')), scopes=('user', 'workspace', 'project'),
        words='developer advanced nodes', section='My apps'),
    Preference('apps.sort', 'Apps', 'Order of my apps', 'Pinned apps always come first.', 'choice', 'recent',
        (('recent', 'Last changed'), ('name', 'Name')), words='sort list alphabetical', section='My apps'),
    Preference('apps.confirm', 'Apps', 'Ask before an app runs', 'One more question after a click on Run. Approval is always needed, whatever you choose here.',
        'flag', False, scopes=('user', 'workspace', 'project'), words='confirm start safety', section='Running'),
    Preference('automation.minutes', 'Automation', 'Time limit of a new step', 'For steps that are added in the technical view, in minutes.', 'number', 10,
        low=1, high=240, scopes=('user', 'workspace', 'project'), words='timeout duration limit', section='New steps'),
    Preference('automation.suggestions', 'Automation', 'Suggest automations',
        'Looks only at the runs of your own apps, for example to offer a schedule for what you start each morning. Nothing is switched on by itself.',
        'flag', False, scopes=('user',), words='ideas proactive recommend', section='Suggestions'),
    Preference('notifications.results', 'Notifications', 'Tell me about results', 'Messages in the corner of the interface.', 'choice', 'problems',
        (('all', 'Every finished run'), ('problems', 'Only problems'), ('none', 'Nothing')), words='alerts toast failed', section='Messages'),
    Preference('notifications.browser', 'Notifications', 'Also use notifications of the system',
        'Your browser asks for permission once. Works while the page is open.', 'flag', False, scopes=('user',), words='desktop alerts', section='Messages'),
    Preference('notifications.sound', 'Notifications', 'Play a sound', 'A short tone with a message.', 'flag', False, scopes=('user',),
        words='audio beep tone', section='Messages'),
    Preference('notifications.dnd', 'Notifications', 'Do not disturb', 'No messages, sounds or notifications of the system. The list keeps everything.',
        'flag', False, scopes=('user',), words='silent mute quiet pause', section='Quiet times'),
    Preference('notifications.quiet', 'Notifications', 'Quiet hours', 'The same as Do not disturb, each day at the same time.', 'flag', False, scopes=('user',),
        words='night silent schedule', section='Quiet times'),
    Preference('notifications.quiet_from', 'Notifications', 'Quiet from', '', 'time', '20:00', scopes=('user',), needs=('notifications.quiet', True),
        section='Quiet times'),
    Preference('notifications.quiet_to', 'Notifications', 'Quiet until', '', 'time', '08:00', scopes=('user',), needs=('notifications.quiet', True),
        section='Quiet times'),
    Preference('privacy.drafts', 'Privacy', 'Keep messages that I have not sent', 'In this browser, until you send or delete them.',
        'flag', True, scopes=('user',), words='draft unsent', section='What is kept'),
    Preference('privacy.keep_runs', 'Privacy', 'Keep the history of runs', 'Older runs are deleted once a day. Runs with an unknown result stay.',
        'choice', 'always',
        (('always', 'For ever'), ('365', 'One year'), ('90', '90 days'), ('30', '30 days')), scopes=('device',), words='retention delete history',
        section='What is kept'),
    Preference('privacy.keep_chats', 'Privacy', 'Keep chats', 'Older chats are deleted once a day. Pinned ones stay.', 'choice', 'always',
        (('always', 'For ever'), ('365', 'One year'), ('90', '90 days'), ('30', '30 days')), scopes=('device',), words='retention delete conversations',
        section='What is kept'),
    Preference('privacy.keep_backups', 'Privacy', 'Keep backups on this computer',
        'Older ones that this program made here are deleted after a new one was checked. Files of your own stay.', 'choice', 'always',
        (('always', 'All'), ('10', 'The newest 10'), ('5', 'The newest 5'), ('3', 'The newest 3')), scopes=('device',), words='retention delete copies',
        section='What is kept'),
    Preference('security.hours', 'Privacy', 'Sign out after', 'Hours without any use of the interface.', 'number', 12, low=1, high=168, scopes=('device',),
        words='session timeout expire', section='Signing in'),
    Preference('developer.on', 'Developer', 'Developer mode', 'Shows the tools for making extensions on the Extensions page.', 'flag', False, scopes=('user',),
        words='sdk extension manifest package', section='Extensions'),
)  # fmt: skip
BY_KEY = {p.key: p for p in PREFERENCES}


def check(key: str, value: Any) -> Any:
    """The value when it fits, or an error in plain words."""
    p = BY_KEY.get(key)
    if p is None:
        raise ValueError('There is no such setting.')
    good = {
        'choice': isinstance(value, str) and value in {o[0] for o in p.options},
        'flag': type(value) is bool,
        'number': type(value) is int and p.low <= value <= p.high,
        'time': isinstance(value, str) and bool(_TIME.fullmatch(value)),
        'list': isinstance(value, list) and len(value) <= 50 and all(isinstance(v, str) and len(v) <= 40 for v in value),
    }[p.kind]
    if not good:
        raise ValueError(f'{p.label}: this value is not possible.')
    return value


def resolve(stored: dict[str, dict[str, Any]], user: str, workspace: str) -> dict[str, dict[str, Any]]:
    """The value of each preference and where it comes from."""
    mine, ours, here = stored.get(f'user:{user}', {}), stored.get(f'workspace:{workspace}', {}), stored.get('device', {})
    found = {}
    for p in PREFERENCES:
        scope, value = next(
            ((s, d[p.key]) for s, d in (('user', mine), ('workspace', ours), ('device', here)) if p.key in d and s in p.scopes), ('default', p.default)
        )
        found[p.key] = {'value': value, 'from': scope, 'workspace': ours.get(p.key, p.default)}
    return found


def chosen(everything: dict[str, Any], place: str, key: str, value: Any) -> dict[str, Any]:
    """All preferences with one of them changed at one place. None takes the choice back."""
    here = {k: v for k, v in everything.get(place, {}).items() if k != key}
    return everything | {place: here if value is None else here | {key: value}}


def fitting(everything: Any) -> dict[str, dict[str, Any]]:
    """Preferences from a file that anybody may have written, without what no person could have chosen here."""
    good: dict[str, dict[str, Any]] = {}
    for place, values in everything.items() if isinstance(everything, dict) else ():
        for key, value in values.items() if isinstance(values, dict) else ():
            try:
                good.setdefault(place, {})[key] = check(key, value)
            except (ValueError, TypeError):
                continue
    return good


def of_project(stored: dict[str, dict[str, Any]], project: str) -> dict[str, Any]:
    """What a project decided for the work in it. It counts there before what a person chose for everything."""
    chosen = stored.get(f'project:{project}', {}) if project else {}
    return {k: v for k, v in chosen.items() if k in BY_KEY and 'project' in BY_KEY[k].scopes}


def device(stored: dict[str, dict[str, Any]], key: str) -> Any:
    """A setting of the whole computer, for code that serves nobody in particular."""
    return stored.get('device', {}).get(key, BY_KEY[key].default)
