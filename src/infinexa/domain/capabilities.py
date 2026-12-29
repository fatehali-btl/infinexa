"""The versioned catalogue of everything a workflow may do.

Validation, the approval text, the assistant, the forms and the n8n translation read the same entries. A capability
that is not listed here cannot be used, whoever asks for it.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal

from infinexa import brand


class Risk(StrEnum):
    READ = 'Read only'
    FILES = 'Changes files'
    # What that means is said by the steps of the other app, which the approval shows as well.
    OTHER_APP = 'Runs another app'
    DESTRUCTIVE = 'Can delete'
    REPOSITORY = 'Changes a repository'
    EXTERNAL = 'Sends to other services'
    SCRIPT = 'Runs a script'


# The most serious first. An approval is described by the first that applies.
SEVERITY = (Risk.SCRIPT, Risk.DESTRUCTIVE, Risk.EXTERNAL, Risk.REPOSITORY, Risk.FILES, Risk.OTHER_APP, Risk.READ)

type Kind = Literal['text', 'long_text', 'code', 'folder', 'app', 'program', 'files', 'pattern', 'branch', 'number', 'flag', 'choice', 'url', 'automation']


@dataclass(frozen=True)
class Param:
    name: str
    label: str
    kind: Kind
    default: Any = ''
    required: bool = False
    options: tuple[str, ...] = ()
    low: int = 0
    high: int = 1_000_000
    # Whether the assistant may set it. Programs, scripts and pushes are left to the user.
    assistant: bool = True
    # Usually fine as it is, so a generated form keeps it under More options.
    advanced: bool = False
    # How a request names it: a number before this unit, or the word that follows one of these.
    unit: str = ''
    follows: tuple[str, ...] = ()


@dataclass(frozen=True)
class Output:
    """A value that a step hands on, for later steps, tables and charts."""

    name: str
    label: str
    kind: Literal['text', 'number', 'flag'] = 'text'
    unit: str = ''


@dataclass(frozen=True)
class N8nNode:
    """How a capability looks in n8n. Checked against the node descriptions of the installed version."""

    type: str
    version: float
    credential: str = ''


@dataclass(frozen=True)
class Capability:
    id: str
    title: str
    icon: str
    category: str
    summary: str
    # What the user agrees to. Shown before approval.
    access: str
    risk: Risk
    params: tuple[Param, ...]
    version: int = 1
    runs_on: Literal['desktop', 'n8n'] = 'desktop'
    node: N8nNode | None = None
    gives_files: bool = False
    needs_files: bool = False
    # Safe to repeat, so it may be tried again by itself.
    repeatable: bool = False
    # A dry run is possible without any effect.
    dry_run: bool = True
    words: str = ''
    # What a request calls the action and its object. Both must appear for the built-in composer to choose it.
    verbs: str = ''
    objects: str = ''
    # The plural of what it works on, when it is often done for several at once.
    many: str = ''
    outputs: tuple[Output, ...] = ()
    # The extension that brought it, and its declared action. Empty for what is built in.
    extension: str = ''
    # Hands on rows with named values, for a step that runs for each of them.
    gives_rows: bool = False
    action: dict[str, Any] | None = None
    # What an approval is tied to besides the settings, so that a changed action asks again.
    fingerprint: str = ''

    def param(self, name: str) -> Param | None:
        return next((p for p in self.params if p.name == name), None)

    def defaults(self) -> dict[str, Any]:
        return {p.name: p.default for p in self.params}


FOLDER = Param('folder', 'Folder', 'folder', required=True)
REPOSITORY = Param('folder', 'Repository', 'folder', required=True)
SCOPE = Param('scope', 'Where to look', 'choice', 'This folder', options=('This folder', 'Include subfolders'))

# Runs an approved app as a step of another one.
OTHER_APP = 'app.run'
# Steps that may wait for a person get as long as the longest limit allows.
WAITING = frozenset({'person.approve', OTHER_APP})

DESKTOP = (
    Capability(
        'files.backup', 'Back up a folder', 'copy', 'Files',
        'Copy a folder into a new dated folder and keep the newest copies.',
        'Reads the folder and writes a new copy. Removes the oldest copies it made itself when there are more than you keep.',
        Risk.DESTRUCTIVE,
        (
            FOLDER,
            Param('destination', 'Where to keep copies', 'folder', required=True),
            Param('keep', 'Copies to keep (0 keeps all)', 'number', 7, high=1000, follows=('newest', 'latest', 'last', 'keep')),
        ),
        words='backup copy documents archive save safe retention bachao बैकअप कॉपी सुरक्षित',
        verbs='back backup archive', objects='folder folders documents files backup up pictures work', many='Folders',
    ),
    Capability(
        'files.organise', 'Sort files by type', 'grid', 'Files', 'Move files into subfolders named after their type.',
        'Moves files inside this folder. Never replaces a file.', Risk.FILES, (FOLDER,),
        gives_files=True, verbs='organise organize sort tidy clean', objects='files folder downloads desktop',
        words='organise organize sort tidy clean downloads arrange saaf jamao साफ व्यवस्थित',
    ),
    Capability(
        'files.find', 'Find files', 'search', 'Files', 'Find files by name and size, largest first.',
        'Reads names and sizes.', Risk.READ,
        (FOLDER, SCOPE, Param('pattern', 'File name', 'pattern', '*', required=True), Param('minimumMB', 'At least (MB)', 'number', 0, unit='MB')),
        gives_files=True, verbs='find search list show', objects='file files documents pictures',
        outputs=(Output('files', 'Files', 'number'),), repeatable=True, words='find search list large files show dhundo khojo खोजो ढूंढो',
    ),
    Capability(
        'files.copy', 'Copy files', 'files', 'Files', 'Copy the files of an earlier step or the trigger into a folder.',
        'Writes copies. Never replaces a file.', Risk.FILES, (Param('folder', 'Copy into', 'folder', required=True),),
        gives_files=True, needs_files=True, verbs='copy', objects='file files it them', words='copy duplicate',
    ),
    Capability(
        'files.move', 'Move files', 'export', 'Files', 'Move the files of an earlier step or the trigger into a folder.',
        'Moves files. Never replaces a file.', Risk.FILES, (Param('folder', 'Move into', 'folder', required=True),),
        gives_files=True, needs_files=True, verbs='move put', objects='file files it them', words='move arrive relocate put shift bhejo हटाओ',
    ),
    Capability(
        'files.check_table', 'Check spreadsheets', 'list', 'Files',
        'Check that Excel or CSV files open and have the columns you expect.',
        'Reads the files. Passes on only those that are valid.', Risk.READ,
        (Param('columns', 'Columns that must exist, separated by commas', 'text', ''),),
        gives_files=True, needs_files=True, repeatable=True, verbs='check validate', objects='excel csv spreadsheet spreadsheets columns',
        words='validate excel csv spreadsheet columns check xlsx',
    ),
    Capability(
        'files.read_rows', 'Read rows of a spreadsheet', 'list', 'Files', 'Hand on the rows of Excel or CSV files, so that later steps run for each row.',
        'Reads the files. The columns you name are kept in the history of this computer.', Risk.READ,
        (Param('columns', 'Columns to hand on, separated by commas', 'text', required=True),),
        needs_files=True, gives_rows=True, repeatable=True, verbs='read', objects='rows lines entries',
        outputs=(Output('count', 'Rows', 'number'),), words='excel csv spreadsheet rows lines each entry read xlsx',
    ),
    Capability(
        'files.folder_sizes', 'Measure subfolders', 'chart', 'Files', 'Show how much space each subfolder uses.',
        'Reads names and sizes.', Risk.READ, (FOLDER, Param('minimumGB', 'Show from (GB)', 'number', 1)),
        repeatable=True, verbs='measure show list', objects='folder folders subfolders sizes', words='disk usage size space large folders',
    ),
    Capability(
        'system.disk_space', 'Check free space', 'drive', 'Computer', 'Fail when a drive has too little room left.',
        'Reads disk usage.', Risk.READ, (FOLDER, Param('minimumGB', 'At least free (GB)', 'number', 5, unit='GB')),
        repeatable=True, verbs='check warn monitor watch', objects='disk drive space free', many='Drives',
        outputs=(Output('free', 'Free space', 'number', 'GB'),), words='disk space free drive full',
    ),
    Capability(
        'git.status', 'Check a repository', 'branch', 'Development', 'Show uncommitted changes.',
        'Reads the local repository.', Risk.READ, (REPOSITORY,), repeatable=True, verbs='check show', objects='status uncommitted',
        many='Repositories', outputs=(Output('changes', 'Changed files', 'number'),), words='git status uncommitted dirty changes repository',
    ),
    Capability(
        'git.reverse_merge', 'Reverse merge', 'merge', 'Development',
        'Bring a remote branch into your own branch. A repository with local changes is skipped.',
        'Fetches from the remote and updates one local branch. Git hooks of the repository can run.', Risk.REPOSITORY,
        (
            REPOSITORY,
            Param('remote', 'Remote', 'branch', 'origin', required=True, advanced=True),
            Param('source', 'Bring changes from', 'branch', 'main', required=True, follows=('from',)),
            Param('target', 'Into my branch', 'branch', '', required=True, follows=('into',)),
            Param('push', 'Push the result', 'flag', False, assistant=False, advanced=True),
        ),
        verbs='merge reverse-merge', objects='repository repositories repo repos branch branches projects reverse', many='Repositories',
        words='git reverse merge branch projects repositories repos qa develop update मर्ज',
    ),
    Capability(
        'apps.open', 'Open an application', 'computer', 'Computer', 'Open an application unless it is already open.',
        'Starts the application with your account and leaves it open.', Risk.FILES,
        (Param('app', 'Application', 'app', required=True, assistant=False),
        Param('waitSeconds', 'Then wait (seconds)', 'number', 0, high=3600, advanced=True)),
        verbs='open start launch', objects='application applications app apps program programs', many='Applications',
        words='open start launch application app program work kholo खोलो',
    ),
    Capability(
        'script.run', 'Run a script', 'code', 'Advanced', 'Run a PowerShell, Python or Bash script that you reviewed.',
        'Full access with your account. It can delete data or send it elsewhere. Read every line.', Risk.SCRIPT,
        (
            Param('folder', 'Working folder', 'folder', required=True),
            Param('language', 'Language', 'choice', 'PowerShell', options=('PowerShell', 'Python', 'Bash')),
            Param('program', 'Interpreter', 'program', required=True, assistant=False),
            Param('script', 'Script', 'code', required=True),
        ),
        dry_run=False, gives_files=True, verbs='run', objects='script', words='script powershell python bash code run',
    ),
    Capability(
        'web.check', 'Check a web address', 'globe', 'Monitoring', 'Call an address and measure how long it takes to answer.',
        'Sends a GET request without a password to that address.', Risk.READ,
        (
            Param('name', 'Name', 'text'), Param('url', 'Address', 'url', required=True),
            Param('maxMs', 'Slowest acceptable answer (ms)', 'number', 2000, low=1, high=60_000, unit='ms'),
            Param('status', 'Expected status', 'number', 200, low=100, high=599, advanced=True),
        ),
        repeatable=True, dry_run=True, verbs='monitor check watch ping measure', objects='api apis url urls website websites service services server servers',
        many='Addresses', outputs=(Output('ms', 'Response time', 'number', 'ms'), Output('status', 'Status', 'number')),
        words='api monitor website response time server health uptime check endpoint',
    ),
    Capability(
        'notify.show', 'Notify me', 'bell', 'Computer', f'Show a notification in {brand.NAME}.', 'Shows a message on this computer.', Risk.READ,
        (Param('text', 'Message', 'long_text', required=True),),
        verbs='notify alert warn tell remind', objects='me if when', words='notify notification alert tell warn remind',
    ),
    Capability(
        'mail.read', 'Read an email file', 'send', 'Email', 'Read sender, subject and text of an email file (.eml) and recognise what it reports.',
        'Reads the files. The text stays on this computer.', Risk.READ, (Param('words', 'Words that mark an exception', 'text', 'exception, error, failed'),),
        needs_files=True, gives_files=True, repeatable=True, verbs='analyse analyze read', objects='email mail emails it exception',
        outputs=(
            Output('subject', 'Subject'), Output('sender', 'From'), Output('text', 'Text'), Output('kind', 'What it reports'),
        Output('key', 'Same problem has same key'),
        ),
        words='email mail exception analyse read eml',
    ),
    Capability(
        'history.first_time', 'Go on only for something new', 'filter', 'Control', 'Stop here when the same text was handled before.',
        'Remembers a fingerprint of the text on this computer.', Risk.FILES,
        (Param('text', 'What must be new', 'text', required=True), Param('days', 'Forget after (days)', 'number', 30, low=1, high=3650, unit='days')),
        verbs='check find detect', objects='duplicates duplicate', words='duplicate duplicates already known new once',
        outputs=(Output('new', 'New', 'flag'),),
    ),
    Capability(
        'control.check', 'Go on only if', 'filter', 'Control', 'Compare a result with a value and go on only when it fits.',
        'Compares. Changes nothing.', Risk.READ,
        (
            Param('value', 'What to look at', 'text', required=True),
            Param('how', 'Condition', 'choice', 'contains',
                  options=('contains', 'does not contain', 'is', 'is not', 'is more than', 'is less than', 'is empty', 'is not empty')),
            Param('expected', 'Compare with', 'text'),
        ),
        outputs=(Output('fits', 'Fits', 'flag'),), repeatable=True, words='condition if only when compare branch',
    ),
    Capability(
        'person.approve', 'Ask me first', 'shield', 'Control', 'Show a text and wait until somebody agrees.',
        'Waits. Nothing after it happens without a yes.', Risk.READ,
        (Param('text', 'What to decide', 'long_text', required=True),),
        verbs='prepare ask approve confirm', objects='approval me ticket first', words='approve approval ask confirm review prepare',
    ),
    Capability(
        OTHER_APP, 'Run another app', 'grid', 'Control', 'Run one of your apps as a step and wait for its result.',
        'Does everything that the other app does. When that changes, this app has to be approved again.', Risk.OTHER_APP,
        (Param('app', 'App to run', 'automation', required=True, assistant=False),),
        words='app apps another run call reuse step',
    ),
)  # fmt: skip

_JSON = Param('body', 'What to send (JSON)', 'long_text', '{}')
N8N = (
    Capability(
        'http.request', 'Call a web address', 'globe', 'Business', 'Send a request to an HTTPS address.',
        'Sends the text shown to that address.', Risk.EXTERNAL,
        (Param('url', 'Address', 'url', required=True), Param('method', 'Method', 'choice', 'POST', options=('GET', 'POST', 'PUT')), _JSON),
        runs_on='n8n', node=N8nNode('n8n-nodes-base.httpRequest', 4.2), dry_run=False, verbs='send post', objects='webhook',
        words='http api webhook url call request post',
    ),
    Capability(
        'jira.create_issue', 'Create a Jira issue', 'template', 'Business', 'Create one issue in a Jira project.',
        'Creates an issue with the connected account.', Risk.EXTERNAL,
        (
            Param('project', 'Project ID', 'text', required=True), Param('issue_type', 'Issue type ID', 'text', required=True),
            Param('summary', 'Summary', 'text', required=True), Param('description', 'Description', 'long_text'),
        ),
        runs_on='n8n', node=N8nNode('n8n-nodes-base.jira', 1, 'jiraSoftwareCloudApi'), dry_run=False, verbs='create prepare open raise draft',
        objects='jira ticket issue', words='jira ticket issue bug create exception',
    ),
    Capability(
        'github.create_issue', 'Create a GitHub issue', 'template', 'Business', 'Create one issue in a GitHub repository.',
        'Creates an issue with the connected account.', Risk.EXTERNAL,
        (
            Param('owner', 'Owner or organisation', 'text', required=True), Param('repository', 'Repository', 'text', required=True),
            Param('title', 'Title', 'text', required=True), Param('description', 'Description', 'long_text'),
        ),
        runs_on='n8n', node=N8nNode('n8n-nodes-base.github', 1.1, 'githubApi'), dry_run=False, verbs='create prepare open raise draft',
        objects='github', words='github issue ticket bug create',
    ),
    Capability(
        'gitlab.create_issue', 'Create a GitLab issue', 'template', 'Business', 'Create one issue in a GitLab repository.',
        'Creates an issue with the connected account.', Risk.EXTERNAL,
        (
            Param('owner', 'User or group', 'text', required=True), Param('repository', 'Repository', 'text', required=True),
            Param('title', 'Title', 'text', required=True), Param('description', 'Description', 'long_text'),
        ),
        runs_on='n8n', node=N8nNode('n8n-nodes-base.gitlab', 1.1, 'gitlabApi'), dry_run=False, verbs='create prepare open raise draft',
        objects='gitlab', words='gitlab issue ticket bug create',
    ),
    Capability(
        'slack.send', 'Send a Slack message', 'chat', 'Business', 'Post a message to a Slack channel.',
        'Posts with the connected account.', Risk.EXTERNAL,
        (Param('channel', 'Channel ID', 'text', required=True), Param('text', 'Message', 'long_text', required=True)),
        runs_on='n8n', node=N8nNode('n8n-nodes-base.slack', 2.3, 'slackApi'), dry_run=False, verbs='send post notify share', objects='slack',
        words='slack message notify post channel',
    ),
    Capability(
        'teams.send', 'Send a Teams message', 'chat', 'Business', 'Post a message to a Microsoft Teams channel.',
        'Posts with the connected account.', Risk.EXTERNAL,
        (
            Param('team', 'Team ID', 'text', required=True), Param('channel', 'Channel ID', 'text', required=True),
            Param('text', 'Message', 'long_text', required=True),
        ),
        runs_on='n8n', node=N8nNode('n8n-nodes-base.microsoftTeams', 2, 'microsoftTeamsOAuth2Api'), dry_run=False,
        verbs='send post notify share', objects='teams', words='teams message notify microsoft channel',
    ),
    Capability(
        'gmail.send', 'Send with Gmail', 'send', 'Business', 'Send an email from your Gmail account.',
        'Sends an email with the connected account.', Risk.EXTERNAL,
        (Param('to', 'To', 'text', required=True), Param('subject', 'Subject', 'text', required=True), Param('text', 'Message', 'long_text', required=True)),
        runs_on='n8n', node=N8nNode('n8n-nodes-base.gmail', 2.1, 'gmailOAuth2'), dry_run=False, verbs='send', objects='gmail', words='gmail email mail send',
    ),
    Capability(
        'outlook.send', 'Send with Outlook', 'send', 'Business', 'Send an email from your Outlook account.',
        'Sends an email with the connected account.', Risk.EXTERNAL,
        (Param('to', 'To', 'text', required=True), Param('subject', 'Subject', 'text', required=True), Param('text', 'Message', 'long_text', required=True)),
        runs_on='n8n', node=N8nNode('n8n-nodes-base.microsoftOutlook', 2, 'microsoftOutlookOAuth2Api'), dry_run=False,
        verbs='send', objects='outlook', words='outlook email mail send microsoft',
    ),
)  # fmt: skip


class _Catalogue(dict[str, Capability]):
    """Extensions come and go while other threads read, so reading always works on a copy."""

    def values(self) -> list[Capability]:  # type: ignore[override]
        return list(super().values())


BUILT_IN: dict[str, Capability] = {c.id: c for c in (*DESKTOP, *N8N)}
# Built-in capabilities and those of extensions that are switched on. extensions/registry.py keeps it up to date.
CATALOGUE = _Catalogue(BUILT_IN)
# Why a capability of an extension cannot be used now, by its id.
UNAVAILABLE: dict[str, str] = {}


# Letters of English and Hindi.
_WORD = re.compile(r'[a-z\u0900-\u097f]{3,}')
_PIECE = re.compile(r'[.;,!?\n]+|\s(?:and|then|aur|phir|और|फिर)\s', re.IGNORECASE)
_COMMON = re.compile(
    r'the|and|for|with|from|into|this|that|then|when|every|each|all|them|they|are|was|its|you|your|our|show|please|want|need|apps?|one',
)


def _stem(word: str) -> str:
    """“monitoring”, “monitors” and “monitor” are one word here."""
    for end in ('ing', 'ies', 'es', 'ed', 's'):
        if word.endswith(end) and len(word) - len(end) >= 4:
            return word[: -len(end)] + ('y' if end == 'ies' else '')
    return word


def terms(text: str) -> set[str]:
    return {_stem(w) for w in _WORD.findall(text.casefold()) if not _COMMON.fullmatch(w)}


def ranked(asked: str, texts: list[tuple[str, str]]) -> list[tuple[float, int]]:
    """How well each text fits the words, the best first, as points and place in the list. A text is what names it and what else describes it.

    A word that many of them share says little, so it counts less. Nothing is sent anywhere, and the same words give the same order each time.
    """
    wanted = terms(asked)
    entries = [(terms(names), terms(more)) for names, more in texts]
    spread = {w: sum(w in a or w in b for a, b in entries) for w in wanted}
    found = []
    for n, (names, more) in enumerate(entries):
        points = sum((3 if w in names else 1) / (1 + spread[w] / 4) for w in wanted if w in names or w in more)
        if points:
            found.append((points, n))
    return sorted(found, key=lambda f: (-f[0], f[1]))


def relevant(request: str, limit: int = 10) -> list[Capability]:
    """The capabilities that fit a request, so that the assistant never receives the whole catalogue.

    A request may ask for several things. Each part names its own best ones first, so that a long part does not push out what a short one needs.
    """
    usable = list(CATALOGUE.values())
    texts = [(f'{c.title} {c.words} {c.id} {c.verbs} {c.objects}', c.summary) for c in usable]
    whole = [n for _, n in ranked(request, texts)]
    parts = [p for p in _PIECE.split(request) if p and terms(p)]
    each = [[n for _, n in ranked(p, texts)[:2]] for p in parts[-12:]] if len(parts) > 1 else []
    order = [n for place in range(2) for found in each for n in found[place : place + 1]]
    # The best fit for the whole request stands first.
    return [usable[n] for n in dict.fromkeys([*whole[:1], *order, *whole])][:limit]
